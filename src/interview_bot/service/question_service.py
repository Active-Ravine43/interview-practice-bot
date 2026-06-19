"""Question bank management — generation, selection, manual CRUD."""

from __future__ import annotations

import logging
from uuid import UUID

import aiosqlite

from interview_bot.ai.question_generator import QuestionGenerator
from interview_bot.db import repository as repo
from interview_bot.models.profile import Question, QuestionData
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)


class QuestionService:
    """Manages question banks — generation, retrieval, and session selection."""

    def __init__(self, db: aiosqlite.Connection, settings: AppSettings) -> None:
        self._db = db
        self._settings = settings

    async def generate_questions(
        self,
        profile_id: UUID,
        company_name: str,
        position: str,
        job_description: str,
        custom_notes: str,
    ) -> list[Question]:
        """Generate a fresh question bank for a profile.

        Generates new questions FIRST, then replaces the old bank atomically.
        If generation fails, existing questions are preserved.
        """
        generator = QuestionGenerator(self._settings)
        questions = await generator.generate(
            profile_id, company_name, position, job_description, custom_notes
        )

        if not questions:
            logger.warning("Question generation returned 0 questions for profile %s", profile_id)
            return []

        # Delete old questions only after new ones are ready
        existing = await repo.get_questions_by_profile(self._db, profile_id)
        for q in existing:
            await repo.delete_question(self._db, q.id)

        await repo.bulk_insert_questions(self._db, profile_id, questions)
        await repo.increment_question_count(self._db, profile_id, len(questions))
        logger.info("Stored %d questions for profile %s", len(questions), profile_id)

        return questions

    async def select_session_questions(
        self,
        profile_id: UUID,
        count: int,
        exclude_ids: list[UUID] | None = None,
    ) -> list[Question]:
        """Get the question pool for a practice session.

        Returns all available questions (up to *count*) so the LLM can choose
        dynamically during the interview. The LLM decides which questions to ask
        and in what order — this method just provides the pool.
        """
        available = await repo.get_questions_by_profile(self._db, profile_id)
        if not available:
            return []

        # Filter out excluded IDs if any
        exclude = set(exclude_ids or [])
        eligible = [q for q in available if q.id not in exclude]

        # Return up to *count* questions as the pool for the LLM to select from
        return eligible[:count]

    async def add_manual_question(
        self,
        profile_id: UUID,
        question_data: QuestionData,
    ) -> Question:
        """Add a single manually-created question."""
        question = Question(profile_id=profile_id, **question_data.model_dump())
        await repo.bulk_insert_questions(self._db, profile_id, [question])
        await repo.increment_question_count(self._db, profile_id, 1)
        return question

    async def get_question_bank(self, profile_id: UUID) -> dict[str, list[Question]]:
        """Get all questions for a profile, grouped by category."""
        questions = await repo.get_questions_by_profile(self._db, profile_id)
        grouped: dict[str, list[Question]] = {}
        for q in questions:
            grouped.setdefault(q.category.value, []).append(q)
        return grouped

    async def get_question(self, question_id: UUID) -> Question | None:
        return await repo.get_question(self._db, question_id)

    async def delete_question(self, question_id: UUID) -> None:
        await repo.delete_question(self._db, question_id)
