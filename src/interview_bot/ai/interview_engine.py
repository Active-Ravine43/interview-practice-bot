"""Interview engine — conversational interview orchestration.

The LLM acts as an interviewer: chooses which questions to ask from a pool,
provides follow-ups, and signals transitions. Does NOT evaluate during the interview.
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, Field

from interview_bot.ai.instructor_layer import InstructorLayer
from interview_bot.ai.prompts import INTERVIEW_FOLLOW_UP, INTERVIEW_SYSTEM
from interview_bot.ai.provider import get_client, is_configured
from interview_bot.models.profile import Question
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)


class InterviewStart(BaseModel):
    """Structured output for the opening interview turn."""

    message: str = Field(
        description="Greet the candidate and ask the first interview question "
        "in a natural, conversational style."
    )
    next_question_index: int = Field(
        ge=1,
        description="1-based index of the question you chose from the pool.",
    )


class InterviewTurn(BaseModel):
    """Structured output for each subsequent interview turn."""

    message: str = Field(
        description="Your follow-up to the candidate's answer (1-2 sentences), "
        "then the next question in natural interview style. "
        "If the interview is complete, thank the candidate."
    )
    next_question_index: int | None = Field(
        default=None,
        description="1-based index of the next question from the original pool. "
        "Set to null only if the interview is complete.",
    )


def _build_pool_section(questions: list[Question], offset: int = 0) -> str:
    """Render a numbered question pool for the LLM prompt.

    Args:
        questions: Questions to include in the pool.
        offset: Starting index (0 for full pool, non-zero for remaining subset).

    Returns a string like:
        1. Tell me about a time...
        2. Design a rate limiter...
    """
    if not questions:
        return "(no questions remaining)"
    return "\n".join(
        f"{i + 1 + offset}. {q.text}" for i, q in enumerate(questions)
    )


class InterviewEngine:
    """Manages the conversational interview flow with the LLM as interviewer."""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    async def start_interview(
        self,
        company_name: str,
        position: str,
        job_description: str,
        all_questions: list[Question],
    ) -> tuple[str, int]:
        """Start a new interview session. Returns (opening_message, chosen_question_index).

        The 1-based index identifies which question the LLM chose to ask first.
        Returns index 0 in offline mode (caller should iterate linearly).
        """
        if not is_configured(self._settings) or not all_questions:
            return self._offline_start(all_questions)

        question_pool = _build_pool_section(all_questions)

        system_prompt = INTERVIEW_SYSTEM.format(
            company_name=company_name,
            position=position,
            job_description=job_description,
            question_pool=question_pool,
        )

        client = get_client(self._settings)
        instructor = InstructorLayer(client)

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": "The interview is ready to begin. Greet the candidate and ask the first question.",
            },
        ]

        try:
            result = await instructor.extract(
                InterviewStart, messages, self._settings.model
            )
            if result is not None:
                start: InterviewStart = result  # type: ignore[assignment]
                idx = start.next_question_index
                if 1 <= idx <= len(all_questions):
                    return start.message, idx
                logger.warning(
                    "InterviewStart index %d out of range [1, %d]",
                    idx,
                    len(all_questions),
                )
                return start.message, 1
        except Exception as exc:
            logger.warning("Interview start failed: %s", exc)

        return self._offline_start(all_questions)

    async def process_answer(
        self,
        conversation_history: list[dict[str, str]],
        user_answer: str,
        remaining_questions: list[Question],
        full_pool: list[Question],
    ) -> InterviewTurn | None:
        """Process the user's answer and get the LLM's follow-up + next question.

        Args:
            conversation_history: Previous turns (interviewer/candidate messages).
            user_answer: The candidate's last answer.
            remaining_questions: Questions not yet asked (subset of full_pool).
            full_pool: The complete question bank (used for consistent 1-based indices).

        Returns an InterviewTurn with the LLM's message and chosen next question index.
        Returns None on failure — caller should fall back to offline/linear mode.
        """
        if not is_configured(self._settings):
            return self._offline_response(remaining_questions)

        # Build remaining pool section using original indices from full_pool
        full_ids = [q.id for q in full_pool]
        remaining_section_parts: list[str] = []
        for q in remaining_questions:
            try:
                orig_idx = full_ids.index(q.id) + 1  # 1-based
                remaining_section_parts.append(f"{orig_idx}. {q.text}")
            except ValueError:
                remaining_section_parts.append(f"?. {q.text}")

        remaining_pool_section = (
            "\n".join(remaining_section_parts)
            if remaining_section_parts
            else "(no questions remaining)"
        )

        prompt = INTERVIEW_FOLLOW_UP.format(
            answer=user_answer,
            remaining_pool_section=remaining_pool_section,
        )

        client = get_client(self._settings)
        instructor = InstructorLayer(client)

        try:
            # Build messages from conversation history
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": prompt},
            ]
            for turn in conversation_history[-4:]:  # last 4 turns for context
                if turn.get("role") == "interviewer":
                    messages.append({"role": "assistant", "content": turn["content"]})
                elif turn.get("role") == "candidate":
                    messages.append({"role": "user", "content": turn["content"]})

            messages.append(
                {
                    "role": "user",
                    "content": f"My answer was: {user_answer}. Give a brief follow-up, then choose and ask the next question from the pool.",
                }
            )

            result = await instructor.extract(
                InterviewTurn, messages, self._settings.model
            )
            if result is not None:
                turn: InterviewTurn = result  # type: ignore[assignment]
                # Validate index if provided
                if turn.next_question_index is not None:
                    idx = turn.next_question_index
                    if not (1 <= idx <= len(full_pool)):
                        logger.warning(
                            "InterviewTurn index %d out of range [1, %d]",
                            idx,
                            len(full_pool),
                        )
                        turn.next_question_index = None
                return turn
        except Exception as exc:
            logger.warning("Interview process_answer failed: %s", exc)

        return self._offline_response(remaining_questions)

    # ── offline / manual mode ──────────────────────────────────────────────────

    @staticmethod
    def _offline_start(questions: list[Question]) -> tuple[str, int]:
        """Manual-mode interview start. Returns index 0 to signal linear mode."""
        if not questions:
            return (
                "No questions available. Please generate a question bank first.",
                0,
            )
        return (
            "Interview Practice Session (Manual Mode)\n\n"
            "The LLM is not configured, so you'll guide yourself through these questions. "
            "Type your answer for each, then press Enter to see the next question.\n\n"
            f"Question 1 of {len(questions)}:\n{questions[0].text}",
            1,
        )

    @staticmethod
    def _offline_response(
        remaining_questions: list[Question],
    ) -> InterviewTurn | None:
        """Manual-mode response — return the next question linearly."""
        if not remaining_questions:
            return InterviewTurn(
                message="That was the final question. The interview is complete.",
                next_question_index=None,
            )
        next_q = remaining_questions[0]
        return InterviewTurn(
            message=f"Next question:\n{next_q.text}",
            next_question_index=1,  # relative to remaining list — caller handles
        )
