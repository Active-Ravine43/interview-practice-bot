"""Question bank screen — browse, edit, delete questions per profile."""

from __future__ import annotations

from uuid import UUID

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, Static

from interview_bot.service.question_service import QuestionService

class QuestionBankScreen(Screen):
    """Browse and manage questions for a profile."""

    def __init__(self, profile_id: UUID) -> None:
        super().__init__()
        self.profile_id = profile_id

    BINDINGS = [
        ("escape", "back", "Back"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Label("Question Bank", classes="screen-title"),
            Horizontal(
                Button("All", id="cat-all", variant="primary"),
                Button("Behavioral", id="cat-behavioral"),
                Button("Technical", id="cat-technical"),
                Button("Company", id="cat-company_specific"),
                Button("Design", id="cat-system_design"),
                Button("Cases", id="cat-case_study"),
                id="category-tabs",
            ),
            Vertical(id="question-list"),
            Horizontal(
                Button("Add Manual Question", id="btn-add-question"),
                Button("Regenerate All", id="btn-regenerate-all"),
                id="question-actions",
            ),
            id="question-bank",
        )
        yield Footer()

    async def on_mount(self) -> None:
        self._current_category: str | None = None
        await self._load_questions()

    async def _load_questions(self, category: str | None = None) -> None:
        """Load and display questions, optionally filtered by category."""
        app = self.app  # type: ignore[attr-defined]
        svc = QuestionService(app.db_conn, app.settings)
        grouped = await svc.get_question_bank(self.profile_id)

        qlist = self.query_one("#question-list", Vertical)
        await qlist.remove_children()

        total = 0
        for cat, questions in grouped.items():
            if category and cat != category:
                continue
            if questions:
                await qlist.mount(Label(f"\n[bold underline]{cat.upper()}[/] ({len(questions)})"))
                for _i, q in enumerate(questions, 1):
                    tags = ", ".join(q.tags) if q.tags else "none"
                    await qlist.mount(
                        Static(
                            f"  [{q.difficulty.value.upper()}] {q.text}\n"
                            f"     Tags: {tags}  |  Asked: {q.times_asked}×",
                            markup=False,
                        )
                    )
                    total += 1

        if total == 0:
            await qlist.mount(Label("\nNo questions found. Generate or add some!"))

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id

        if bid.startswith("cat-"):
            category = bid[4:] if bid != "cat-all" else None
            self._current_category = category
            await self._load_questions(category)
        elif bid == "btn-add-question":
            self.notify("Manual question adding coming soon.", severity="information")
        elif bid == "btn-regenerate-all":
            self.notify(
                "Use the Regenerate button on the Profile Detail screen.",
                severity="information",
            )

    async def action_back(self) -> None:
        self.dismiss()
