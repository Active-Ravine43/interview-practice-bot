"""Session review screen — post-session evaluation and scores."""

from __future__ import annotations

from uuid import UUID

from textual.app import ComposeResult
from textual.containers import Container, ScrollableContainer
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Static

from interview_bot.service.session_service import SessionService
from interview_bot.ui_tui.widgets.evaluation_panel import EvaluationPanel

class SessionReviewScreen(Screen):
    """Displays a completed session's evaluation and answer breakdown."""

    def __init__(self, session_id: UUID) -> None:
        super().__init__()
        self.session_id = session_id

    BINDINGS = [
        ("escape", "back", "Back"),
        ("s", "start_new", "New Session"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield ScrollableContainer(
            Static(id="review-header"),
            Container(id="review-evaluation"),
            Container(id="review-answers"),
            Container(id="review-actions"),
            id="review-container",
        )
        yield Footer()

    async def on_mount(self) -> None:
        """Load the session and its evaluation."""
        app = self.app  # type: ignore[attr-defined]
        session_service = SessionService(app.db_conn, app.settings)

        session = await session_service.get_session(self.session_id)
        if not session:
            self.notify("Session not found.", severity="error")
            self.dismiss()
            return

        answers = await session_service.get_answers(session.id)

        header = self.query_one("#review-header", Static)
        eval_container = self.query_one("#review-evaluation", Container)
        answers_container = self.query_one("#review-answers", Container)
        actions = self.query_one("#review-actions", Container)

        # Header
        date_str = (
            session.created_at.strftime("%Y-%m-%d %H:%M") if session.created_at else "unknown"
        )
        duration = f"{session.duration_seconds // 60}m" if session.duration_seconds else "?"
        header.update(
            f"# Session Review\n"
            f"Date: {date_str}  |  Duration: {duration}  |  "
            f"Questions asked: {len(answers)}"
        )

        # Evaluation
        if session.evaluation and session.evaluation.overall_score > 0:
            await eval_container.mount(EvaluationPanel(session.evaluation))
        else:
            await eval_container.mount(
                Static("\nLLM evaluation unavailable. Review your answers below.\n")
            )

        # Per-question breakdown
        for i, answer in enumerate(answers, 1):
            score_text = ""
            if answer.evaluation and answer.evaluation.score > 0:
                score_text = f"Score: {answer.evaluation.score:.1f}/10"

            await answers_container.mount(
                Static(
                    f"\n--- Question {i} {score_text} ---\n"
                    f"Q: {answer.question_text}\n\n"
                    f"Your Answer:\n{answer.user_answer[:500]}\n",
                    markup=False,
                )
            )

            if answer.llm_follow_up:
                follow_up_text = f"Interviewer Follow-up:\n{answer.llm_follow_up}"
                await answers_container.mount(Static(follow_up_text, markup=False))

            if answer.evaluation and answer.evaluation.score > 0:
                strengths = "\n".join(f"  + {s}" for s in answer.evaluation.strengths)
                weaknesses = "\n".join(f"  - {w}" for w in answer.evaluation.weaknesses)
                await answers_container.mount(
                    Static(
                        f"Strengths:\n{strengths}\n"
                        f"Weaknesses:\n{weaknesses}\n"
                        f"Suggestion: {answer.evaluation.suggested_improvement}",
                        markup=False,
                    )
                )

        # Actions
        await actions.mount(
            Button("Start New Session", variant="primary", id="btn-new-session"),
        )
        await actions.mount(Button("Back", id="btn-back"))

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.dismiss()
        elif event.button.id == "btn-new-session":
            await self.action_start_new()

    async def action_start_new(self) -> None:
        """Pop back to profile detail to start a new session."""
        self.dismiss()

    async def action_back(self) -> None:
        self.dismiss()
