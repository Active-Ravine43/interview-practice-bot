"""Application settings model."""

from __future__ import annotations

from pydantic import BaseModel, Field

class AppSettings(BaseModel):
    """Persisted application settings."""

    api_key: str = ""
    api_base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    questions_per_session: int = Field(default=10, ge=5, le=25)
    enable_auto_generate: bool = True
    provider: str = "deepseek"
