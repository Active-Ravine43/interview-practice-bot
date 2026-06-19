"""Research tools — web search and page fetch for company research.

- web_search: uses duckduckgo-search (free, no API key)
- web_fetch: uses httpx to GET a page, strips HTML with html2text
"""

from __future__ import annotations

import logging
import re

import html2text
import httpx
from duckduckgo_search import DDGS

logger = logging.getLogger(__name__)

# ── web_search ────────────────────────────────────────────────────────────────

WEB_SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "Search the web for current information about a company, role, or topic. Returns a list of results with titles, URLs, and snippets.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query. Be specific — include the company name and what you want to know.",
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return (default 8, max 15).",
                },
            },
            "required": ["query"],
        },
    },
}


async def web_search(query: str, num_results: int = 8) -> list[dict[str, str]]:
    """Execute a DuckDuckGo web search.

    Returns a list of dicts with keys: title, url, snippet.
    Returns an empty list on any error — callers degrade gracefully.
    """
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=min(num_results, 15)))
            return [
                {
                    "title": r["title"],
                    "url": r["href"],
                    "snippet": r["body"],
                }
                for r in results
            ]
    except Exception as exc:
        logger.warning("web_search failed for query '%s': %s", query, exc)
        return []


# ── web_fetch ─────────────────────────────────────────────────────────────────

WEB_FETCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_fetch",
        "description": "Fetch and extract text content from a web page. Use this to read relevant pages found by web_search in more detail.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "The full URL of the page to fetch.",
                },
            },
            "required": ["url"],
        },
    },
}


async def web_fetch(url: str, timeout: float = 10.0) -> str:
    """Fetch a URL and extract its text content.

    Strips HTML tags, scripts, and styles via html2text.
    Returns the first ~8000 characters of meaningful text.
    Returns an error string on failure.
    """
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                url,
                headers={"User-Agent": "InterviewPracticeBot/1.0"},
                follow_redirects=True,
            )
            response.raise_for_status()
            html = response.text

        # Convert HTML to plain text
        converter = html2text.HTML2Text()
        converter.ignore_links = False
        converter.ignore_images = True
        converter.body_width = 0
        text = converter.handle(html)

        # Collapse whitespace and truncate
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if len(text) > 8000:
            text = text[:8000] + "\n\n[truncated]"

        return text
    except httpx.TimeoutException:
        logger.warning("web_fetch timed out for '%s'", url)
        return f"Error: request to {url} timed out after {timeout}s."
    except Exception as exc:
        logger.warning("web_fetch failed for '%s': %s", url, exc)
        return f"Error: could not fetch {url} — {exc}"


ALL_RESEARCH_TOOLS = [WEB_SEARCH_TOOL, WEB_FETCH_TOOL]
