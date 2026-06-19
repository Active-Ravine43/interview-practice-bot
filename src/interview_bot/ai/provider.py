"""LLM client factory — supports any OpenAI-compatible API.

Pattern: ported from Everything-jae's provider.py.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from openai import AsyncOpenAI

from interview_bot.models.settings import AppSettings

Provider = Literal["deepseek", "openai", "ollama", "custom"]

_ProviderConfigFn = Callable[[AppSettings], tuple[str, str]]

_PROVIDER_CONFIGS: dict[Provider, _ProviderConfigFn] = {
    "deepseek": lambda s: (
        s.api_base_url or "https://api.deepseek.com",
        s.api_key,
    ),
    "openai": lambda s: (
        s.api_base_url or "https://api.openai.com/v1",
        s.api_key,
    ),
    "ollama": lambda s: (
        s.api_base_url or "http://localhost:11434/v1",
        s.api_key or "ollama",
    ),
    "custom": lambda s: (
        s.api_base_url,
        s.api_key,
    ),
}


def determine_provider(settings: AppSettings) -> Provider:
    """Infer the provider from settings, defaulting to custom if unrecognised."""
    if settings.provider in _PROVIDER_CONFIGS:
        return settings.provider  # type: ignore[return-value]
    return "custom"


def get_client(settings: AppSettings) -> AsyncOpenAI:
    """Build an AsyncOpenAI client from application settings."""
    provider = determine_provider(settings)
    base_url, api_key = _PROVIDER_CONFIGS[provider](settings)
    return AsyncOpenAI(base_url=base_url, api_key=api_key)


def is_configured(settings: AppSettings) -> bool:
    """Return True if an API key has been set."""
    return bool(settings.api_key)


async def health_check(settings: AppSettings) -> bool:
    """Ping the configured provider to verify connectivity.

    Returns True if the provider responds without error.
    """
    if not is_configured(settings):
        return False
    try:
        client = get_client(settings)
        await client.models.list()
        return True
    except Exception:
        return False
