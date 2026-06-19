"""Session lifecycle — create, answer, complete, evaluate."""

from __future__ import annotations

import logging
from datetime import datetime
from uuid import UUID

import aiosqlite

from interview_bot.ai.evaluator import Evaluator
from interview_bot.ai.interview_engine import InterviewEngine, InterviewTurn
from interview_bot.db import repository as repo
from interview_bot.models.profile import Profile, Question
from interview_bot.models.session import Answer, Session, SessionStatus
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)


class SessionService:
    """Manages interview session lifecycle."""

    def __init__(self, db: aiosqlite.Connection, settings: AppSettings) -> None:
        self._db = db
        self._settings = settings

    async def create_session(
        self,
        profile: Profile,
        questions: list[Question],
    ) -> Session:
        """Create a new practice session.

        Question IDs are populated dynamically as the LLM selects them —
        we start with an empty list. Times-asked is incremented when the
        LLM actually asks a question, not at session creation.
        """
        session = await repo.create_session(self._db, profile.id, [])
        await repo.increment_session_count(self._db, profile.id, 1)
        return session

    async def get_session(self, session_id: UUID) -> Session | None:
        return await repo.get_session(self._db, session_id)

    async def list_sessions(self, profile_id: UUID, limit: int = 20) -> list[Session]:
        return await repo.list_sessions(self._db, profile_id, limit)

    async def submit_answer(
        self,
        session_id: UUID,
        question_id: UUID,
        question_text: str,
        user_answer: str,
        llm_follow_up: str = "",
    ) -> Answer:
        """Record a user's answer to a question."""
        answer = await repo.create_answer(
            self._db,
            session_id,
            question_id,
            question_text,
            user_answer,
            llm_follow_up,
        )
        return answer

    async def record_question_asked(self, session: Session, question_id: UUID) -> None:
        """Record that a question was selected by the LLM and asked."""
        session.question_ids.append(question_id)
        await repo.update_session(self._db, session)
        await repo.increment_times_asked(self._db, question_id)

    async def complete_session(
        self,
        session: Session,
        profile: Profile,
        answers: list[Answer],
    ) -> Session:
        """Complete a session: run evaluation and mark as completed."""
        session.status = SessionStatus.COMPLETED
        session.completed_at = datetime.now()
        if session.created_at:
            session.duration_seconds = int(
                (session.completed_at - session.created_at).total_seconds()
            )

        # Run evaluation
        evaluator = Evaluator(self._settings)
        eval_result = await evaluator.evaluate(
            profile.company_name,
            profile.position,
            answers,
        )
        session.evaluation = eval_result

        await repo.update_session(self._db, session)
        return session

    async def abandon_session(self, session: Session) -> None:
        """Mark a session as abandoned."""
        session.status = SessionStatus.ABANDONED
        await repo.update_session(self._db, session)

    async def get_answers(self, session_id: UUID) -> list[Answer]:
        return await repo.get_answers_by_session(self._db, session_id)

    async def start_interview_message(
        self,
        profile: Profile,
        questions: list[Question],
    ) -> tuple[str, int]:
        """Get the LLM's opening message and chosen first question index.

        Returns (message, question_index) where question_index is 1-based
        into the questions list. Index 0 means offline/manual mode.
        """
        engine = InterviewEngine(self._settings)
        return await engine.start_interview(
            profile.company_name,
            profile.position,
            profile.job_description,
            questions,
        )

    async def process_answer(
        self,
        conversation_history: list[dict[str, str]],
        user_answer: str,
        remaining_questions: list[Question],
        full_pool: list[Question],
    ) -> InterviewTurn | None:
        """Get the LLM's response to a user's answer.

        The LLM chooses the next question from the remaining pool.
        Returns None on failure (caller should fall back to offline mode).
        """
        engine = InterviewEngine(self._settings)
        return await engine.process_answer(
            conversation_history, user_answer, remaining_questions, full_pool,
        )
