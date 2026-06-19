"""Settings screen — API key, model, defaults."""

from __future__ import annotations

import contextlib

from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Label, Switch

from interview_bot.service.settings_service import SettingsService

class SettingsScreen(Screen):
    """Form for editing application settings."""

    BINDINGS = [
        ("escape", "back", "Back"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Vertical(
                Label("Settings", classes="screen-title"),
                Label(""),
                Label("API Key:"),
                Input(
                    id="input-api-key",
                    password=True,
                ),
                Label("API Base URL:"),
                Input(
                    id="input-base-url",
                    value="https://api.deepseek.com",
                ),
                Label("Model:"),
                Input(
                    id="input-model",
                    value="deepseek-chat",
                ),
                Label("Provider:"),
                Input(
                    id="input-provider",
                    value="deepseek",
                ),
                Label("Questions per Session:"),
                Input(
                    id="input-questions-count",
                    value="10",
                ),
                Label("Auto-generate questions:"),
                Switch(id="switch-auto-generate", value=True),
                Label(""),
                Horizontal(
                    Button("Save", variant="primary", id="btn-save"),
                    Button("Test Connection", id="btn-test"),
                    Button("Back", id="btn-back"),
                ),
                id="settings-form",
            ),
            id="settings-container",
        )
        yield Footer()

    async def on_mount(self) -> None:
        """Pre-fill form with current settings."""
        app = self.app  # type: ignore[attr-defined]
        s = app.settings
        self.query_one("#input-api-key", Input).value = s.api_key
        self.query_one("#input-base-url", Input).value = s.api_base_url
        self.query_one("#input-model", Input).value = s.model
        self.query_one("#input-provider", Input).value = s.provider
        self.query_one("#input-questions-count", Input).value = str(s.questions_per_session)
        self.query_one("#switch-auto-generate", Switch).value = s.enable_auto_generate

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-save":
            await self._save()
        elif event.button.id == "btn-test":
            await self._test_connection()
        elif event.button.id == "btn-back":
            await self.action_back()

    async def _save(self) -> None:
        app = self.app  # type: ignore[attr-defined]
        s = app.settings
        s.api_key = self.query_one("#input-api-key", Input).value
        s.api_base_url = self.query_one("#input-base-url", Input).value
        s.model = self.query_one("#input-model", Input).value
        s.provider = self.query_one("#input-provider", Input).value
        with contextlib.suppress(ValueError):
            s.questions_per_session = int(self.query_one("#input-questions-count", Input).value)
        s.enable_auto_generate = self.query_one("#switch-auto-generate", Switch).value

        SettingsService.save(s)
        self.notify("Settings saved.", severity="information")

    async def _test_connection(self) -> None:
        s = SettingsService.load()
        s.api_key = self.query_one("#input-api-key", Input).value
        s.api_base_url = self.query_one("#input-base-url", Input).value
        s.model = self.query_one("#input-model", Input).value
        s.provider = self.query_one("#input-provider", Input).value

        self.notify("Testing connection...", severity="information")
        ok = await SettingsService.test_connection(s)
        if ok:
            self.notify("Connection successful!", severity="information")
        else:
            self.notify("Connection failed. Check your API key and URL.", severity="error")

    async def action_back(self) -> None:
        self.dismiss()
