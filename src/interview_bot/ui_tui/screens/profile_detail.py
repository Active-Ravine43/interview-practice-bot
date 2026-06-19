"""Profile detail screen — view question bank, start session, session history."""

from __future__ import annotations

from contextlib import suppress
from uuid import UUID

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Label, ListItem, ListView, Static

from interview_bot.service.profile_service import ProfileService
from interview_bot.service.question_service import QuestionService
from interview_bot.service.session_service import SessionService

class ProfileDetailScreen(Screen):
    """View and manage a single interview profile."""

    def __init__(self, profile_id: UUID | None = None, new: bool = False) -> None:
        super().__init__()
        self.profile_id = profile_id
        self.is_new = new
        self._editing: bool = False

    BINDINGS = [
        ("escape", "back", "Back"),
        ("s", "start_session", "Start Session"),
        ("r", "regenerate_questions", "Regenerate"),
        ("e", "edit_profile", "Edit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Static(id="profile-header"),
            Static(id="profile-stats"),
            Horizontal(
                Button("Start Session", variant="primary", id="btn-start"),
                Button("Edit Profile", id="btn-edit"),
                Button("View Questions", id="btn-questions"),
                Button("Session History", id="btn-history"),
                Button("Regenerate Questions", id="btn-regenerate"),
                Button("Delete Profile", variant="error", id="btn-delete"),
                id="profile-actions",
            ),
            Container(id="tab-content"),
            id="profile-detail",
        )
        yield Footer()

    async def on_mount(self) -> None:
        if self.is_new:
            await self._show_create_form()
        elif self.profile_id:
            await self._load_profile()
        else:
            self.notify("No profile specified.", severity="error")

    async def _show_create_form(self) -> None:
        """Show the new profile creation form."""
        self._set_chrome_visible(False)
        content = self.query_one("#tab-content", Container)
        await content.remove_children()
        await content.mount(
            Vertical(
                Label("Create New Profile", classes="screen-title"),
                Label("Company Name:"),
                Input(id="input-company", placeholder="e.g., Google"),
                Label("Position:"),
                Input(id="input-position", placeholder="e.g., Senior Backend Engineer"),
                Label("Job Description:"),
                Input(id="input-description", placeholder="Brief description of the role..."),
                Label("Custom Notes:"),
                Input(id="input-notes", placeholder="Focus areas, known interview topics..."),
                Label(""),
                Horizontal(
                    Button("Save Profile", variant="primary", id="btn-create-profile"),
                    Button("Cancel", id="btn-cancel-create"),
                    id="create-actions",
                ),
                Label(id="create-status"),
                id="create-form",
            )
        )

    async def _load_profile(self) -> None:
        """Load existing profile data."""
        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        profile = await service.get(self.profile_id)  # type: ignore[arg-type]
        if not profile:
            self.notify("Profile not found.", severity="error")
            return

        self._profile = profile
        self._editing = False

        # Restore the chrome (hidden during create/edit)
        self._set_chrome_visible(True)

        # Clear any form / list content from the tab area
        content = self.query_one("#tab-content", Container)
        await content.remove_children()

        header = self.query_one("#profile-header", Static)
        header.update(
            f"[bold]{profile.position}[/] @ {profile.company_name}\n{profile.job_description[:200]}"
        )

        stats = self.query_one("#profile-stats", Static)
        stats.update(
            f"Questions: {profile.question_count} | "
            f"Sessions: {profile.session_count} | "
            f"Created: {profile.created_at.strftime('%Y-%m-%d')}"
        )

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id

        if bid == "btn-create-profile":
            await self._create_profile()
        elif bid == "btn-cancel-create":
            self.dismiss()
        elif bid == "btn-save-profile":
            await self._save_profile()
        elif bid == "btn-cancel-edit":
            await self._load_profile()
        elif bid == "btn-start":
            await self.action_start_session()
        elif bid == "btn-edit":
            await self.action_edit_profile()
        elif bid == "btn-questions":
            await self._show_question_bank()
        elif bid == "btn-history":
            await self._show_session_history()
        elif bid == "btn-regenerate":
            await self.action_regenerate_questions()
        elif bid == "btn-delete":
            await self._delete_profile()

    def _set_chrome_visible(self, visible: bool) -> None:
        """Show or hide the header/stats/actions chrome area."""
        display_val = "block" if visible else "none"
        for widget_id in ("profile-header", "profile-stats", "profile-actions"):
            self.query_one(f"#{widget_id}").styles.display = display_val

    async def action_edit_profile(self) -> None:
        """Switch to edit mode for an existing profile."""
        if not self.profile_id or self.is_new:
            return
        await self._show_edit_form()

    async def _show_edit_form(self) -> None:
        """Show the edit form pre-populated with existing profile data."""
        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        profile = await service.get(self.profile_id)  # type: ignore[arg-type]
        if not profile:
            self.notify("Profile not found.", severity="error")
            return

        self._editing = True
        self._set_chrome_visible(False)
        content = self.query_one("#tab-content", Container)
        await content.remove_children()
        await content.mount(
            Vertical(
                Label("Edit Profile", classes="screen-title"),
                Label("Company Name:"),
                Input(id="input-company", value=profile.company_name,
                       placeholder="e.g., Google"),
                Label("Position:"),
                Input(id="input-position", value=profile.position,
                      placeholder="e.g., Senior Backend Engineer"),
                Label("Job Description:"),
                Input(id="input-description", value=profile.job_description,
                      placeholder="Brief description of the role..."),
                Label("Custom Notes:"),
                Input(id="input-notes", value=profile.custom_notes,
                      placeholder="Focus areas, known interview topics..."),
                Label(""),
                Horizontal(
                    Button("Save Changes", variant="primary", id="btn-save-profile"),
                    Button("Cancel", id="btn-cancel-edit"),
                    id="edit-actions",
                ),
                id="edit-form",
            )
        )

    async def _save_profile(self) -> None:
        """Save changes to an existing profile."""
        if not self.profile_id:
            return

        company = self.query_one("#input-company", Input).value.strip()
        position = self.query_one("#input-position", Input).value.strip()
        description = self.query_one("#input-description", Input).value.strip()
        notes = self.query_one("#input-notes", Input).value.strip()

        if not company or not position:
            self.notify("Company and position are required.", severity="error")
            return

        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        profile = await service.get(self.profile_id)  # type: ignore[arg-type]
        if not profile:
            self.notify("Profile not found.", severity="error")
            return

        profile.company_name = company
        profile.position = position
        profile.job_description = description
        profile.custom_notes = notes

        await service.update(profile)
        self._editing = False
        self.notify("Profile saved.", severity="information")
        await self._load_profile()

    def _set_create_status(self, message: str) -> None:
        """Update the status label in the create/edit form."""
        with suppress(Exception):
            self.query_one("#create-status", Label).update(message)

    async def _create_profile(self) -> None:
        """Create a new profile from the form."""
        company = self.query_one("#input-company", Input).value.strip()
        position = self.query_one("#input-position", Input).value.strip()
        description = self.query_one("#input-description", Input).value.strip()
        notes = self.query_one("#input-notes", Input).value.strip()

        if not company or not position:
            self.notify("Company and position are required.", severity="error")
            return

        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        profile = await service.create(company, position, description, notes)

        # Auto-generate questions if configured — run in background so UI stays responsive
        if app.settings.enable_auto_generate:
            self._set_create_status("Generating question bank in background...")
            self.app.run_worker(  # type: ignore[attr-defined]
                self._generate_questions_bg(profile.id, company, position, description, notes),
                exclusive=False,
            )
        else:
            self.notify(f"Profile saved: {position} @ {company}", severity="information")

        self.profile_id = profile.id
        self.is_new = False
        # Transition to view mode immediately — questions arrive later
        await self._load_profile()

    async def _generate_questions_bg(
        self,
        profile_id: UUID,
        company: str,
        position: str,
        description: str,
        notes: str,
    ) -> None:
        """Generate questions in the background after profile creation."""
        app = self.app  # type: ignore[attr-defined]
        q_service = QuestionService(app.db_conn, app.settings)
        questions = await q_service.generate_questions(
            profile_id, company, position, description, notes
        )
        if questions:
            self.notify(
                f"Generated {len(questions)} questions!", severity="information"
            )
        else:
            self.notify(
                "No questions generated. Check your API key in Settings.",
                severity="warning",
            )
        # Refresh the view to show updated question count
        if self.profile_id == profile_id:
            await self._load_profile()

    async def _show_question_bank(self) -> None:
        """Push the question bank screen."""
        if not self.profile_id:
            return
        from interview_bot.ui_tui.screens.question_bank import QuestionBankScreen

        await self.app.push_screen(QuestionBankScreen(self.profile_id))  # type: ignore[attr-defined]

    async def _show_session_history(self) -> None:
        """Show session history in the tab content."""
        if not self.profile_id:
            return
        app = self.app  # type: ignore[attr-defined]
        svc = SessionService(app.db_conn, app.settings)
        sessions = await svc.list_sessions(self.profile_id)  # type: ignore[arg-type]

        content = self.query_one("#tab-content", Container)
        await content.remove_children()

        if not sessions:
            await content.mount(Static("No sessions yet. Start your first practice session!"))
            return

        items: list[ListItem] = []
        for s in sessions:
            score_str = f"Score: {s.evaluation.overall_score:.1f}" if s.evaluation else "No score"
            status_str = "✓" if s.status.value == "completed" else "✗"
            items.append(
                ListItem(
                    Static(
                        f"{status_str} {s.created_at.strftime('%Y-%m-%d %H:%M')} — "
                        f"{s.status.value} — {score_str}"
                    )
                )
            )
        list_view = ListView(*items)
        await content.mount(list_view)

    async def _delete_profile(self) -> None:
        """Delete profile with confirmation."""
        if not self.profile_id:
            return
        app = self.app  # type: ignore[attr-defined]
        service = ProfileService(app.db_conn)
        await service.delete(self.profile_id)  # type: ignore[arg-type]
        self.notify("Profile deleted.", severity="information")
        self.dismiss()

    async def action_start_session(self) -> None:
        """Start a new practice session."""
        if not self.profile_id:
            self.notify("No profile loaded. Create or select a profile first.", severity="error")
            return
        from interview_bot.ui_tui.screens.interview_session import InterviewSessionScreen

        await self.app.push_screen(InterviewSessionScreen(self.profile_id))  # type: ignore[attr-defined]

    async def action_regenerate_questions(self) -> None:
        """Regenerate the question bank in the background."""
        if not self.profile_id:
            return
        app = self.app  # type: ignore[attr-defined]
        profile = await ProfileService(app.db_conn).get(self.profile_id)  # type: ignore[arg-type]
        if not profile:
            return

        self.notify("Regenerating questions in background...", severity="information")
        self.app.run_worker(  # type: ignore[attr-defined]
            self._generate_questions_bg(
                self.profile_id,  # type: ignore[arg-type]
                profile.company_name,
                profile.position,
                profile.job_description,
                profile.custom_notes,
            ),
            exclusive=False,
        )

    async def action_back(self) -> None:
        self.dismiss()
