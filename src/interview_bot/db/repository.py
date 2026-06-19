"""Async CRUD repository for all entities.

All methods accept an aiosqlite connection so callers control transaction boundaries.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, TypeVar, cast
from uuid import UUID

import aiosqlite

from interview_bot.models.profile import Profile, Question, QuestionCategory, QuestionDifficulty
from interview_bot.models.session import Answer, Session, SessionStatus

_T = TypeVar("_T")

# ── helpers ──────────────────────────────────────────────────────────────────


def _iso(dt: datetime | None = None) -> str:
    return (dt or datetime.now()).isoformat()


def _json_dump(obj: object) -> str:
    return json.dumps(obj, default=str)


def _json_load(text: str | None, default: _T) -> Any | _T:
    if text is None:
        return default
    return json.loads(text)


# ── profiles ─────────────────────────────────────────────────────────────────


async def create_profile(
    db: aiosqlite.Connection,
    company_name: str,
    position: str,
    job_description: str = "",
    custom_notes: str = "",
) -> Profile:
    profile = Profile(
        company_name=company_name,
        position=position,
        job_description=job_description,
        custom_notes=custom_notes,
    )
    await db.execute(
        """INSERT INTO profiles (id, company_name, position, job_description,
           custom_notes, question_count, session_count, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            str(profile.id),
            profile.company_name,
            profile.position,
            profile.job_description,
            profile.custom_notes,
            profile.question_count,
            profile.session_count,
            _iso(profile.created_at),
            _iso(profile.updated_at),
        ),
    )
    await db.commit()
    return profile


async def get_profile(db: aiosqlite.Connection, profile_id: UUID) -> Profile | None:
    cursor = await db.execute("SELECT * FROM profiles WHERE id = ?", (str(profile_id),))
    row = await cursor.fetchone()
    if row is None:
        return None
    return _row_to_profile(row)


async def list_profiles(db: aiosqlite.Connection) -> list[Profile]:
    cursor = await db.execute("SELECT * FROM profiles ORDER BY updated_at DESC")
    return [_row_to_profile(row) for row in await cursor.fetchall()]


async def update_profile(db: aiosqlite.Connection, profile: Profile) -> None:
    profile.updated_at = datetime.now()
    await db.execute(
        """UPDATE profiles SET company_name=?, position=?, job_description=?,
           custom_notes=?, question_count=?, session_count=?, updated_at=?
           WHERE id=?""",
        (
            profile.company_name,
            profile.position,
            profile.job_description,
            profile.custom_notes,
            profile.question_count,
            profile.session_count,
            _iso(profile.updated_at),
            str(profile.id),
        ),
    )
    await db.commit()


async def delete_profile(db: aiosqlite.Connection, profile_id: UUID) -> None:
    await db.execute("DELETE FROM profiles WHERE id = ?", (str(profile_id),))
    await db.commit()


async def increment_question_count(db: aiosqlite.Connection, profile_id: UUID, delta: int) -> None:
    await db.execute(
        "UPDATE profiles SET question_count = question_count + ?, updated_at = ? WHERE id = ?",
        (delta, _iso(), str(profile_id)),
    )
    await db.commit()


async def increment_session_count(db: aiosqlite.Connection, profile_id: UUID, delta: int) -> None:
    await db.execute(
        "UPDATE profiles SET session_count = session_count + ?, updated_at = ? WHERE id = ?",
        (delta, _iso(), str(profile_id)),
    )
    await db.commit()


def _row_to_profile(row: aiosqlite.Row) -> Profile:
    return Profile(
        id=UUID(row["id"]),
        company_name=row["company_name"],
        position=row["position"],
        job_description=row["job_description"] or "",
        custom_notes=row["custom_notes"] or "",
        question_count=row["question_count"] or 0,
        session_count=row["session_count"] or 0,
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


# ── questions ────────────────────────────────────────────────────────────────


async def bulk_insert_questions(
    db: aiosqlite.Connection, profile_id: UUID, questions: list[Question]
) -> list[Question]:
    now = _iso()
    rows = [
        (
            str(q.id),
            str(q.profile_id),
            q.category.value,
            q.difficulty.value,
            q.text,
            _json_dump(q.tags),
            _json_dump(q.ideal_answer_points),
            q.times_asked,
            now,
        )
        for q in questions
    ]
    await db.executemany(
        """INSERT INTO questions (id, profile_id, category, difficulty, text,
           tags, ideal_answer_points, times_asked, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
    await db.commit()
    return questions


async def get_questions_by_profile(
    db: aiosqlite.Connection,
    profile_id: UUID,
    category: QuestionCategory | None = None,
) -> list[Question]:
    if category:
        cursor = await db.execute(
            "SELECT * FROM questions WHERE profile_id = ? AND category = ? ORDER BY created_at",
            (str(profile_id), category.value),
        )
    else:
        cursor = await db.execute(
            "SELECT * FROM questions WHERE profile_id = ? ORDER BY category, created_at",
            (str(profile_id),),
        )
    return [_row_to_question(row) for row in await cursor.fetchall()]


async def get_random_questions(
    db: aiosqlite.Connection,
    profile_id: UUID,
    count: int,
    exclude_ids: list[UUID] | None = None,
) -> list[Question]:
    """Select *count* random questions, optionally excluding some IDs.

    Uses ORDER BY RANDOM() for simple randomness. For large banks this is fine;
    SQLite handles it well up to thousands of rows.
    """
    exclude = [str(eid) for eid in (exclude_ids or [])]
    if exclude:
        placeholders = ",".join("?" for _ in exclude)
        cursor = await db.execute(
            f"""SELECT * FROM questions
                WHERE profile_id = ? AND id NOT IN ({placeholders})
                ORDER BY RANDOM() LIMIT ?""",
            [str(profile_id), *exclude, count],
        )
    else:
        cursor = await db.execute(
            "SELECT * FROM questions WHERE profile_id = ? ORDER BY RANDOM() LIMIT ?",
            (str(profile_id), count),
        )
    return [_row_to_question(row) for row in await cursor.fetchall()]


async def get_question(db: aiosqlite.Connection, question_id: UUID) -> Question | None:
    cursor = await db.execute("SELECT * FROM questions WHERE id = ?", (str(question_id),))
    row = await cursor.fetchone()
    if row is None:
        return None
    return _row_to_question(row)


async def delete_question(db: aiosqlite.Connection, question_id: UUID) -> None:
    row = await db.execute("SELECT profile_id FROM questions WHERE id = ?", (str(question_id),))
    result = await row.fetchone()
    await db.execute("DELETE FROM questions WHERE id = ?", (str(question_id),))
    if result:
        await increment_question_count(db, UUID(result["profile_id"]), -1)


async def increment_times_asked(db: aiosqlite.Connection, question_id: UUID) -> None:
    await db.execute(
        "UPDATE questions SET times_asked = times_asked + 1 WHERE id = ?",
        (str(question_id),),
    )
    await db.commit()


def _row_to_question(row: aiosqlite.Row) -> Question:
    return Question(
        id=UUID(row["id"]),
        profile_id=UUID(row["profile_id"]),
        category=QuestionCategory(row["category"]),
        difficulty=QuestionDifficulty(row["difficulty"]),
        text=row["text"],
        tags=cast(list[str], _json_load(row["tags"], [])),
        ideal_answer_points=cast(list[str], _json_load(row["ideal_answer_points"], [])),
        times_asked=row["times_asked"] or 0,
        created_at=datetime.fromisoformat(row["created_at"]),
    )


# ── sessions ─────────────────────────────────────────────────────────────────


async def create_session(
    db: aiosqlite.Connection,
    profile_id: UUID,
    question_ids: list[UUID],
) -> Session:
    session = Session(profile_id=profile_id, question_ids=question_ids)
    await db.execute(
        """INSERT INTO sessions (id, profile_id, status, question_ids,
           current_question_index, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            str(session.id),
            str(session.profile_id),
            session.status.value,
            _json_dump([str(qid) for qid in question_ids]),
            session.current_question_index,
            _iso(session.created_at),
        ),
    )
    await db.commit()
    return session


async def get_session(db: aiosqlite.Connection, session_id: UUID) -> Session | None:
    cursor = await db.execute("SELECT * FROM sessions WHERE id = ?", (str(session_id),))
    row = await cursor.fetchone()
    if row is None:
        return None
    return _row_to_session(row)


async def list_sessions(
    db: aiosqlite.Connection,
    profile_id: UUID,
    limit: int = 20,
) -> list[Session]:
    cursor = await db.execute(
        "SELECT * FROM sessions WHERE profile_id = ? ORDER BY created_at DESC LIMIT ?",
        (str(profile_id), limit),
    )
    return [_row_to_session(row) for row in await cursor.fetchall()]


async def update_session(db: aiosqlite.Connection, session: Session) -> None:
    await db.execute(
        """UPDATE sessions SET status=?, current_question_index=?, evaluation=?,
           completed_at=?, duration_seconds=? WHERE id=?""",
        (
            session.status.value,
            session.current_question_index,
            _json_dump(session.evaluation.model_dump()) if session.evaluation else None,
            _iso(session.completed_at) if session.completed_at else None,
            session.duration_seconds,
            str(session.id),
        ),
    )
    await db.commit()


async def delete_session(db: aiosqlite.Connection, session_id: UUID) -> None:
    await db.execute("DELETE FROM sessions WHERE id = ?", (str(session_id),))
    await db.commit()


def _row_to_session(row: aiosqlite.Row) -> Session:
    from interview_bot.models.session import SessionEvaluation  # noqa: F811

    question_ids_raw = cast(list[str], _json_load(row["question_ids"], []))
    question_ids = [UUID(qid) for qid in question_ids_raw]

    evaluation_raw = cast(dict[str, Any] | None, _json_load(row["evaluation"], None))
    evaluation = SessionEvaluation(**evaluation_raw) if evaluation_raw else None

    return Session(
        id=UUID(row["id"]),
        profile_id=UUID(row["profile_id"]),
        status=SessionStatus(row["status"]),
        question_ids=question_ids,
        current_question_index=row["current_question_index"] or 0,
        evaluation=evaluation,
        created_at=datetime.fromisoformat(row["created_at"]),
        completed_at=(datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None),
        duration_seconds=row["duration_seconds"],
    )


# ── answers ──────────────────────────────────────────────────────────────────


async def create_answer(
    db: aiosqlite.Connection,
    session_id: UUID,
    question_id: UUID,
    question_text: str,
    user_answer: str,
    llm_follow_up: str = "",
) -> Answer:
    answer = Answer(
        session_id=session_id,
        question_id=question_id,
        question_text=question_text,
        user_answer=user_answer,
        llm_follow_up=llm_follow_up,
    )
    await db.execute(
        """INSERT INTO answers (id, session_id, question_id, question_text,
           user_answer, llm_follow_up, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            str(answer.id),
            str(answer.session_id),
            str(answer.question_id),
            answer.question_text,
            answer.user_answer,
            answer.llm_follow_up,
            _iso(answer.created_at),
        ),
    )
    await db.commit()
    return answer


async def get_answers_by_session(db: aiosqlite.Connection, session_id: UUID) -> list[Answer]:
    cursor = await db.execute(
        "SELECT * FROM answers WHERE session_id = ? ORDER BY created_at",
        (str(session_id),),
    )
    return [_row_to_answer(row) for row in await cursor.fetchall()]


async def update_answer_evaluation(
    db: aiosqlite.Connection,
    answer_id: UUID,
    evaluation: dict[str, Any],
) -> None:
    await db.execute(
        "UPDATE answers SET evaluation = ? WHERE id = ?",
        (_json_dump(evaluation), str(answer_id)),
    )
    await db.commit()


def _row_to_answer(row: aiosqlite.Row) -> Answer:
    from interview_bot.models.session import AnswerEvaluation  # noqa: F811

    eval_raw = cast(dict[str, Any] | None, _json_load(row["evaluation"], None))
    evaluation = AnswerEvaluation(**eval_raw) if eval_raw else None

    return Answer(
        id=UUID(row["id"]),
        session_id=UUID(row["session_id"]),
        question_id=UUID(row["question_id"]),
        question_text=row["question_text"],
        user_answer=row["user_answer"],
        llm_follow_up=row["llm_follow_up"] or "",
        evaluation=evaluation,
        created_at=datetime.fromisoformat(row["created_at"]),
    )
