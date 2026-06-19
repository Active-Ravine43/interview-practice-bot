"""SQLite connection manager and schema initialization.

Uses aiosqlite with WAL mode for concurrent read access.
"""

from __future__ import annotations

import aiosqlite

from interview_bot.config import DB_PATH, ensure_dirs

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    company_name TEXT NOT NULL,
    position TEXT NOT NULL,
    job_description TEXT DEFAULT '',
    custom_notes TEXT DEFAULT '',
    question_count INTEGER DEFAULT 0,
    session_count INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    text TEXT NOT NULL,
    tags TEXT DEFAULT '[]',
    ideal_answer_points TEXT DEFAULT '[]',
    times_asked INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_questions_profile ON questions(profile_id);
CREATE INDEX IF NOT EXISTS idx_questions_category ON questions(profile_id, category);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'in_progress',
    question_ids TEXT NOT NULL,
    current_question_index INTEGER DEFAULT 0,
    evaluation TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    duration_seconds INTEGER,
    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_sessions_profile ON sessions(profile_id);

CREATE TABLE IF NOT EXISTS answers (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    question_text TEXT NOT NULL,
    user_answer TEXT NOT NULL,
    llm_follow_up TEXT DEFAULT '',
    evaluation TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(id)
);
CREATE INDEX IF NOT EXISTS idx_answers_session ON answers(session_id);
"""


async def init_db() -> None:
    """Ensure the database file and all tables exist.

    Idempotent — safe to call on every app start.
    """
    ensure_dirs()
    async with aiosqlite.connect(str(DB_PATH)) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA foreign_keys=ON")
        await db.executescript(SCHEMA_SQL)
        await db.commit()


async def get_db() -> aiosqlite.Connection:
    """Return a new aiosqlite connection with WAL and foreign keys enabled."""
    ensure_dirs()
    db = await aiosqlite.connect(str(DB_PATH))
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db
