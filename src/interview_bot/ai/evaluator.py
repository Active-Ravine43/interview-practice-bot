"""Post-session answer evaluation using LLM structured output."""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field

from interview_bot.ai.instructor_layer import InstructorLayer
from interview_bot.ai.prompts import EVALUATION_SYSTEM, EVALUATION_USER
from interview_bot.ai.provider import get_client, is_configured
from interview_bot.models.session import Answer, AnswerEvaluation, SessionEvaluation
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)


class QuestionEvaluationResult(BaseModel):
    """LLM evaluation of a single answer."""

    question_id: str
    score: float = Field(ge=0.0, le=10.0)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    suggested_improvement: str = ""


class FullEvaluation(BaseModel):
    """Structured output from the evaluation LLM call."""

    overall_score: float = Field(ge=0.0, le=10.0)
    category_breakdown: dict[str, float] = Field(default_factory=dict)
    question_evaluations: list[QuestionEvaluationResult] = Field(default_factory=list)
    key_strengths: list[str] = Field(default_factory=list)
    areas_for_improvement: list[str] = Field(default_factory=list)
    summary: str = ""


class Evaluator:
    """Evaluates a completed interview session using the LLM."""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    async def evaluate(
        self,
        company_name: str,
        position: str,
        answers: list[Answer],
    ) -> SessionEvaluation | None:
        """Evaluate all answers from a session.

        Returns a SessionEvaluation or None if the LLM is unavailable or fails.
        """
        if not is_configured(self._settings):
            logger.warning("No API key configured — skipping evaluation")
            return self._default_evaluation()

        # Build Q&A pairs for the prompt
        qa_pairs = []
        for i, answer in enumerate(answers, 1):
            qa_pairs.append(
                f"### Question {i}\n**Q**: {answer.question_text}\n**A**: {answer.user_answer}\n"
            )

        qa_text = "\n".join(qa_pairs)
        user_prompt = EVALUATION_USER.format(
            company_name=company_name,
            position=position,
            qa_pairs=qa_text,
        )

        client = get_client(self._settings)
        instructor = InstructorLayer(client)

        result = await instructor.extract(
            FullEvaluation,
            [
                {"role": "system", "content": EVALUATION_SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            self._settings.model,
        )
        if result is None:
            logger.warning("Evaluation LLM call failed")
            return self._default_evaluation()

        evaluation: FullEvaluation = result  # type: ignore[assignment]

        return SessionEvaluation(
            overall_score=evaluation.overall_score,
            category_breakdown=evaluation.category_breakdown,
            key_strengths=evaluation.key_strengths,
            areas_for_improvement=evaluation.areas_for_improvement,
            summary=evaluation.summary,
        )

    async def evaluate_single(
        self,
        company_name: str,
        position: str,
        question_text: str,
        user_answer: str,
    ) -> AnswerEvaluation | None:
        """Evaluate a single answer (used for per-question scoring)."""
        if not is_configured(self._settings):
            return None

        prompt = (
            f"Evaluate this interview answer:\n\n"
            f"**Company**: {company_name}\n**Position**: {position}\n"
            f"**Question**: {question_text}\n"
            f"**Answer**: {user_answer}\n\n"
            f"Provide a score (0-10), strengths, weaknesses, and suggested improvement."
        )

        client = get_client(self._settings)
        instructor = InstructorLayer(client)

        result = await instructor.extract(
            AnswerEvaluation,
            [
                {"role": "system", "content": EVALUATION_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            self._settings.model,
        )
        if result is None:
            return None
        return result  # type: ignore[return-value]

    @staticmethod
    def _default_evaluation() -> SessionEvaluation:
        """Return a placeholder evaluation when LLM is unavailable."""
        return SessionEvaluation(
            overall_score=0.0,
            summary="LLM evaluation unavailable. Review your answers manually.",
        )
