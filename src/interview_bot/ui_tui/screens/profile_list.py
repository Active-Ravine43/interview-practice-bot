"""Profile list screen — browse, create, delete profiles."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Container, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, ListItem, ListView, Static

from interview_bot.service.profile_service import ProfileService

class ProfileListScreen(Screen):
    """Main screen showing all interview profiles."""

    BINDINGS = [
        ("n", "new_profile", "New Profile"),
        ("q", "quit", "Quit"),
        ("s", "settings", "Settings"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(id="profile-list")
        yield Footer()

    async def on_mount(self) -> None:
        await self._refresh_list()

    async def _refresh_list(self) -> None:
        """Reload profiles from the database."""
        container = self.query_one("#profile-list", Container)
        await container.remove_children()

        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        profiles = await service.list_all()

        if not profiles:
            await container.mount(
                Vertical(
                    Static(
                        "\nNo interview profiles yet.\n\n"
                        "Create a profile for a company you're targeting. "
                        "We'll research the role, generate tailored practice questions, "
                        "and run realistic AI-powered interview sessions.\n",
                        id="empty-state",
                    ),
                    Button("Create Profile", variant="primary", id="btn-create-first"),
                    id="empty-container",
                )
            )
            return

        list_view = ListView(id="profiles-listview")
        await container.mount(list_view)
        for p in profiles:
            desc_preview = (
                p.job_description[:80] + "..."
                if len(p.job_description) > 80
                else p.job_description
            )
            await list_view.append(
                ListItem(
                    Static(
                        f"[bold]{p.position}[/] @ {p.company_name}\n"
                        f"{desc_preview}\n"
                        f"Questions: {p.question_count} | Sessions: {p.session_count}"
                    )
                )
            )
        # Focus the list so arrow keys work immediately
        list_view.focus()

    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Open a profile when selected from the list."""
        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        profiles = await service.list_all()

        if event.index is not None and event.index < len(profiles):
            profile = profiles[event.index]
            from interview_bot.ui_tui.screens.profile_detail import (
                ProfileDetailScreen,
            )

            await self.app.push_screen(  # type: ignore[attr-defined]
                ProfileDetailScreen(profile_id=profile.id)
            )

    async def on_screen_resume(self) -> None:
        """Refresh the list when returning from another screen."""
        await self._refresh_list()

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id in ("btn-create-first", "btn-create"):
            await self.action_new_profile()

    async def action_new_profile(self) -> None:
        """Push the new profile creation screen."""
        from interview_bot.ui_tui.screens.profile_detail import ProfileDetailScreen

        await self.app.push_screen(ProfileDetailScreen(new=True))  # type: ignore[attr-defined]

    async def action_settings(self) -> None:
        from interview_bot.ui_tui.screens.settings_screen import SettingsScreen

        await self.app.push_screen(SettingsScreen())  # type: ignore[attr-defined]

    async def action_quit(self) -> None:
        self.app.exit()  # type: ignore[attr-defined]
