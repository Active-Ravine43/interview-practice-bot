"""Question bank generation — orchestrates research agent → structured question bank."""

from __future__ import annotations

import logging
from uuid import UUID

from interview_bot.ai.instructor_layer import InstructorLayer
from interview_bot.ai.prompts import (
    QUESTION_GENERATION_FALLBACK_USER,
    QUESTION_GENERATION_SYSTEM,
    QUESTION_GENERATION_USER,
)
from interview_bot.ai.provider import get_client, is_configured
from interview_bot.models.profile import Question, QuestionBank
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)


class QuestionGenerator:
    """Generates interview question banks using LLM research + structured extraction."""

    def __init__(self, settings: AppSettings) -> None:
        self._settings = settings

    async def generate(
        self,
        profile_id: UUID,
        company_name: str,
        position: str,
        job_description: str,
        custom_notes: str,
    ) -> list[Question]:
        """Research the company and generate a full question bank.

        Returns a list of Question objects ready to store.
        Returns an empty list on any failure (offline-first).
        """
        if not is_configured(self._settings):
            logger.warning("No API key configured — skipping question generation")
            return []

        client = get_client(self._settings)
        instructor = InstructorLayer(client)

        # Phase 1: Research
        from interview_bot.ai.research.agent import ResearchAgent

        research = ResearchAgent(self._settings)
        research_result = await research.run(company_name, position, job_description, custom_notes)
        research_notes = research_result["research_notes"]
        degraded = research_result["degraded"]

        # Phase 2: Generate question bank from research
        if degraded or not research_notes.strip():
            user_prompt = QUESTION_GENERATION_FALLBACK_USER.format(
                company_name=company_name,
                position=position,
                job_description=job_description,
                custom_notes=custom_notes,
            )
        else:
            user_prompt = QUESTION_GENERATION_USER.format(
                research_notes=research_notes,
                company_name=company_name,
                position=position,
                job_description=job_description,
                custom_notes=custom_notes,
            )

        messages = [
            {"role": "system", "content": QUESTION_GENERATION_SYSTEM},
            {"role": "user", "content": user_prompt},
        ]

        result = await instructor.extract(QuestionBank, messages, self._settings.model)
        if result is None:
            logger.warning("Question bank generation failed")
            return []

        # Convert QuestionData to full Question objects
        bank: QuestionBank = result  # type: ignore[assignment]
        questions = self._to_questions(profile_id, bank)
        logger.info(
            "Generated %d questions for profile %s (degraded=%s)",
            len(questions),
            profile_id,
            degraded,
        )
        return questions

    def _to_questions(self, profile_id: UUID, bank: QuestionBank) -> list[Question]:
        """Flatten a QuestionBank into a list of Question models."""
        questions: list[Question] = []
        for qd in bank.behavioral:
            questions.append(Question(profile_id=profile_id, **qd.model_dump()))
        for qd in bank.technical:
            questions.append(Question(profile_id=profile_id, **qd.model_dump()))
        for qd in bank.company_specific:
            questions.append(Question(profile_id=profile_id, **qd.model_dump()))
        for qd in bank.system_design:
            questions.append(Question(profile_id=profile_id, **qd.model_dump()))
        for qd in bank.case_study:
            questions.append(Question(profile_id=profile_id, **qd.model_dump()))
        return questions
