"""Settings persistence service."""

from __future__ import annotations

from interview_bot.ai.provider import health_check, is_configured
from interview_bot.config import load_settings, save_settings
from interview_bot.models.settings import AppSettings

class SettingsService:
    """Manages application settings."""

    @staticmethod
    def load() -> AppSettings:
        return load_settings()

    @staticmethod
    def save(settings: AppSettings) -> None:
        save_settings(settings)

    @staticmethod
    async def test_connection(settings: AppSettings) -> bool:
        """Test LLM provider connectivity."""
        return await health_check(settings)

    @staticmethod
    def is_llm_configured(settings: AppSettings) -> bool:
        return is_configured(settings)
