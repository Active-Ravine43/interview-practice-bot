"""Evaluation panel widget — score breakdown display."""

from __future__ import annotations

from textual.widget import Widget
from textual.widgets import Label

from interview_bot.models.session import SessionEvaluation

class EvaluationPanel(Widget):
    """Displays an overall session evaluation with category breakdown."""

    def __init__(self, evaluation: SessionEvaluation) -> None:
        super().__init__()
        self.evaluation = evaluation

    def compose(self):
        e = self.evaluation

        if e.overall_score >= 8.0:
            score_class = "score-high"
        elif e.overall_score >= 6.0:
            score_class = "score-mid"
        else:
            score_class = "score-low"

        yield Label(
            f"Overall Score: [{score_class}]{e.overall_score:.1f} / 10[/]",
            classes="overall-score",
        )

        if e.category_breakdown:
            yield Label("")
            yield Label("[bold]Category Breakdown:[/]")
            for cat, score in e.category_breakdown.items():
                yield Label(f"  {cat}: {score:.1f}")

        if e.key_strengths:
            yield Label("")
            yield Label("[bold]Key Strengths:[/]")
            for s in e.key_strengths:
                yield Label(f"  [green]+ {s}[/]")

        if e.areas_for_improvement:
            yield Label("")
            yield Label("[bold]Areas for Improvement:[/]")
            for a in e.areas_for_improvement:
                yield Label(f"  [yellow]- {a}[/]")

        if e.summary:
            yield Label("")
            yield Label(e.summary)
