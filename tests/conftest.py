"""Shared pytest fixtures — in-memory SQLite + mock LLM."""

from __future__ import annotations

import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import aiosqlite
import pytest
from openai import AsyncOpenAI

from interview_bot.db.database import SCHEMA_SQL
from interview_bot.models.profile import Profile, Question, QuestionCategory, QuestionDifficulty
from interview_bot.models.session import (
    Answer,
    AnswerEvaluation,
    Session,
    SessionEvaluation,
    SessionStatus,
)
from interview_bot.models.settings import AppSettings


@pytest.fixture
async def db() -> aiosqlite.Connection:
    """In-memory SQLite database with schema."""
    conn = await aiosqlite.connect(":memory:")
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys=ON")
    await conn.executescript(SCHEMA_SQL)
    await conn.commit()
    yield conn
    await conn.close()


@pytest.fixture
def settings() -> AppSettings:
    """Default app settings for testing (no API key — offline mode)."""
    return AppSettings()


@pytest.fixture
def mock_openai() -> AsyncMock:
    """Mock AsyncOpenAI client."""
    return AsyncMock(spec=AsyncOpenAI)


@pytest.fixture
def sample_profile() -> Profile:
    """A sample profile for testing."""
    return Profile(
        company_name="TestCorp",
        position="Senior Backend Engineer",
        job_description="Build APIs and distributed systems.",
        custom_notes="Focus on system design.",
    )


@pytest.fixture
def sample_questions(sample_profile: Profile) -> list[Question]:
    """A small set of sample questions."""
    pid = sample_profile.id
    return [
        Question(
            profile_id=pid,
            category=QuestionCategory.BEHAVIORAL,
            difficulty=QuestionDifficulty.MEDIUM,
            text="Tell me about a time you resolved a conflict on your team.",
            tags=["teamwork", "conflict"],
            ideal_answer_points=["Used STAR method", "Showed empathy", "Drove resolution"],
        ),
        Question(
            profile_id=pid,
            category=QuestionCategory.TECHNICAL,
            difficulty=QuestionDifficulty.HARD,
            text="Design a rate limiter for a distributed API.",
            tags=["system-design", "distributed-systems"],
            ideal_answer_points=[
                "Discussed token bucket algorithm",
                "Considered consistency",
                "Mentioned Redis",
            ],
        ),
        Question(
            profile_id=pid,
            category=QuestionCategory.COMPANY_SPECIFIC,
            difficulty=QuestionDifficulty.EASY,
            text="Why do you want to work at TestCorp?",
            tags=["culture-fit"],
            ideal_answer_points=["Knows our products", "Aligns with values"],
        ),
    ]


@pytest.fixture
def sample_session(sample_profile: Profile, sample_questions: list[Question]) -> Session:
    return Session(
        profile_id=sample_profile.id,
        question_ids=[q.id for q in sample_questions],
    )
