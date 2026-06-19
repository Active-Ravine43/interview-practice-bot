"""Main Textual application — screen stack, keybindings, global state.

Pattern: mirrors Linux-Audio-Management-App's peq_app/ui_tui/app.py.
"""

from __future__ import annotations

import logging

import aiosqlite
from textual.app import App, ComposeResult

from interview_bot.config import load_settings
from interview_bot.db.database import get_db
from interview_bot.models.settings import AppSettings

logger = logging.getLogger(__name__)


class InterviewApp(App[None]):
    """Interview Practice Bot — Textual TUI application."""

    CSS_PATH = "styles/app.tcss"
    TITLE = "Interview Practice Bot"
    SUB_TITLE = "LLM-powered interview preparation"

    def __init__(self) -> None:
        super().__init__()
        self.settings: AppSettings = load_settings()
        self.db: aiosqlite.Connection | None = None

    async def on_mount(self) -> None:
        """Initialize DB connection and push the first screen."""
        self.db = await get_db()

        from interview_bot.ui_tui.screens.profile_list import ProfileListScreen

        await self.push_screen(ProfileListScreen())

    async def on_unmount(self) -> None:
        """Close the DB connection on exit."""
        if self.db:
            await self.db.close()

    @property
    def db_conn(self) -> aiosqlite.Connection:
        """Convenience accessor — raises if DB isn't initialized."""
        if self.db is None:
            raise RuntimeError("Database not initialized")
        return self.db

    def compose(self) -> ComposeResult:
        # Header and Footer are yielded by each screen, not here.
        # Duplicating them at the App level breaks Textual's focus system.
        yield from ()
