"""Profile and Question models for interview practice profiles."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

class QuestionCategory(StrEnum):
    BEHAVIORAL = "behavioral"
    TECHNICAL = "technical"
    COMPANY_SPECIFIC = "company_specific"
    SYSTEM_DESIGN = "system_design"
    CASE_STUDY = "case_study"


class QuestionDifficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuestionData(BaseModel):
    """A single question produced by the LLM during generation — before storage."""

    category: QuestionCategory
    difficulty: QuestionDifficulty = QuestionDifficulty.MEDIUM
    text: str
    tags: list[str] = Field(default_factory=list)
    ideal_answer_points: list[str] = Field(default_factory=list)


class Question(QuestionData):
    """A stored interview question with metadata."""

    id: UUID = Field(default_factory=uuid4)
    profile_id: UUID
    times_asked: int = 0
    created_at: datetime = Field(default_factory=datetime.now)


class QuestionBank(BaseModel):
    """Structured output from the LLM — a full question bank."""

    behavioral: list[QuestionData] = Field(default_factory=list, min_length=2)
    technical: list[QuestionData] = Field(default_factory=list)
    company_specific: list[QuestionData] = Field(default_factory=list)
    system_design: list[QuestionData] = Field(default_factory=list)
    case_study: list[QuestionData] = Field(default_factory=list)


class Profile(BaseModel):
    """An interview profile for a specific position at a company."""

    id: UUID = Field(default_factory=uuid4)
    company_name: str
    position: str
    job_description: str = ""
    custom_notes: str = ""
    question_count: int = 0
    session_count: int = 0
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
