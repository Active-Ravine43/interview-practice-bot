"""Profile management — CRUD with cascading deletes."""

from __future__ import annotations

import logging
from uuid import UUID

import aiosqlite

from interview_bot.db import repository as repo
from interview_bot.models.profile import Profile

logger = logging.getLogger(__name__)


class ProfileService:
    """Manages interview profiles."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def create(
        self,
        company_name: str,
        position: str,
        job_description: str = "",
        custom_notes: str = "",
    ) -> Profile:
        """Create a new profile."""
        return await repo.create_profile(
            self._db, company_name, position, job_description, custom_notes
        )

    async def get(self, profile_id: UUID) -> Profile | None:
        return await repo.get_profile(self._db, profile_id)

    async def list_all(self) -> list[Profile]:
        return await repo.list_profiles(self._db)

    async def update(self, profile: Profile) -> None:
        await repo.update_profile(self._db, profile)

    async def delete(self, profile_id: UUID) -> None:
        """Delete a profile and all associated questions, sessions, and answers (CASCADE)."""
        await repo.delete_profile(self._db, profile_id)
        logger.info("Deleted profile %s", profile_id)

    async def get_question_count(self, profile_id: UUID) -> int:
        profile = await repo.get_profile(self._db, profile_id)
        return profile.question_count if profile else 0
