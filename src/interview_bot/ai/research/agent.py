"""Research agent — LLM-driven company research with web search and fetch tools.

Pattern: agent loop with tool calling, inspired by Everything-jae's agent.py.
Max 8 tool-calling turns to keep research bounded.

Flow:
    1. LLM starts with a research system prompt and company/role context
    2. LLM may call web_search or web_fetch
    3. Python executes the tool and returns results
    4. Repeat until LLM produces final content or max turns exhausted
    5. Return accumulated research notes
"""

from __future__ import annotations

import json
import logging
from typing import Any

from interview_bot.ai.prompts import RESEARCH_SYSTEM_PROMPT
from interview_bot.ai.research.tools import ALL_RESEARCH_TOOLS, web_fetch, web_search
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)

MAX_RESEARCH_TURNS = 8


class ResearchAgent:
    """Orchestrates LLM-driven company research using search and fetch tools."""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    async def run(
        self,
        company_name: str,
        position: str,
        job_description: str,
        custom_notes: str,
    ) -> dict[str, Any]:
        """Run the research agent loop.

        Returns a dict with:
            - research_notes: str  (accumulated research for question generation)
            - degraded: bool       (True if research failed, used training data)
        """
        from interview_bot.ai.provider import get_client

        client = get_client(self._settings)

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": RESEARCH_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Research the following company and role, then produce a "
                    f"question bank:\n\n"
                    f"Company: {company_name}\n"
                    f"Position: {position}\n"
                    f"Job Description: {job_description}\n"
                    f"Custom Notes: {custom_notes}\n\n"
                    f"Search for current information about the company, its products, "
                    f"culture, recent news, engineering blog, and interview process. "
                    f"Use web_fetch to read the most relevant pages in depth."
                ),
            },
        ]

        all_tool_results: list[str] = []

        for turn in range(MAX_RESEARCH_TURNS):
            try:
                response = await client.chat.completions.create(
                    model=self._settings.model,
                    messages=messages,
                    tools=ALL_RESEARCH_TOOLS,
                )
            except Exception as exc:
                logger.warning("Research LLM call failed (turn %d): %s", turn, exc)
                return self._fallback(company_name, position, job_description, custom_notes)

            choice = response.choices[0]
            msg = choice.message

            # If the LLM wants to call tools
            if msg.tool_calls:
                # Add the assistant message (with tool calls) to history
                messages.append(
                    {
                        "role": "assistant",
                        "content": msg.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                )

                # Execute each tool call
                for tc in msg.tool_calls:
                    name = tc.function.name
                    try:
                        args = json.loads(tc.function.arguments)
                    except json.JSONDecodeError:
                        result_text = json.dumps({"error": "Invalid tool arguments JSON"})
                        all_tool_results.append(f"[{name}: args_parse_error]\n{result_text}")
                        messages.append(
                            {"role": "tool", "tool_call_id": tc.id, "content": result_text}
                        )
                        continue

                    try:
                        if name == "web_search":
                            result = await web_search(args.get("query", ""), args.get("num_results", 8))
                            result_text = json.dumps(result, indent=2)
                            all_tool_results.append(
                                f"[web_search: {args.get('query', '')}]\n{result_text}"
                            )
                        elif name == "web_fetch":
                            result = await web_fetch(args.get("url", ""))
                            all_tool_results.append(f"[web_fetch: {args.get('url', '')}]\n{result}")
                            result_text = result
                        else:
                            result_text = json.dumps({"error": f"Unknown tool: {name}"})
                    except Exception as exc:
                        logger.warning("Tool %s execution failed: %s", name, exc)
                        result_text = json.dumps({"error": f"Tool execution failed: {exc}"})

                    # Add tool result to messages
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": result_text,
                        }
                    )
            else:
                # LLM is done with tools — we have our research
                research_notes = (
                    "\n\n".join(all_tool_results) if all_tool_results else msg.content or ""
                )
                return {
                    "research_notes": research_notes,
                    "degraded": not bool(all_tool_results),
                }

        # Max turns exhausted — use what we have
        research_notes = "\n\n".join(all_tool_results) if all_tool_results else ""
        return {
            "research_notes": research_notes,
            "degraded": not bool(all_tool_results),
        }

    def _fallback(
        self,
        company_name: str,
        position: str,
        job_description: str,
        custom_notes: str,
    ) -> dict[str, Any]:
        """Return a degraded result when research is unavailable."""
        logger.warning("Research agent degraded — using training data only")
        return {
            "research_notes": (
                f"[training-data-only] Questions generated from LLM training knowledge about "
                f"{company_name}. No live web research was available.\n\n"
                f"Company: {company_name}\nPosition: {position}\n"
                f"Job Description: {job_description}\nCustom Notes: {custom_notes}"
            ),
            "degraded": True,
        }
