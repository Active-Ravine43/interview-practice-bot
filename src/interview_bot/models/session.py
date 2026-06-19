"""Session, Answer, and Evaluation models for interview practice sessions."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

class SessionStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class AnswerEvaluation(BaseModel):
    """Per-question scoring and feedback."""

    score: float = Field(ge=0.0, le=10.0)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    suggested_improvement: str = ""


class Answer(BaseModel):
    """A user's answer to a single question during a session."""

    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    question_id: UUID
    question_text: str
    user_answer: str
    llm_follow_up: str = ""
    evaluation: AnswerEvaluation | None = None
    created_at: datetime = Field(default_factory=datetime.now)


class SessionEvaluation(BaseModel):
    """Overall session evaluation from the LLM."""

    overall_score: float = Field(ge=0.0, le=10.0)
    category_breakdown: dict[str, float] = Field(default_factory=dict)
    key_strengths: list[str] = Field(default_factory=list)
    areas_for_improvement: list[str] = Field(default_factory=list)
    summary: str = ""


class Session(BaseModel):
    """A practice interview session."""

    id: UUID = Field(default_factory=uuid4)
    profile_id: UUID
    status: SessionStatus = SessionStatus.IN_PROGRESS
    question_ids: list[UUID] = Field(default_factory=list)
    current_question_index: int = 0
    evaluation: SessionEvaluation | None = None
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: datetime | None = None
    duration_seconds: int | None = None
