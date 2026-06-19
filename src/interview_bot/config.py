"""Application configuration — XDG paths, settings load/save.

Mirrors the pattern from Linux-Audio-Management-App's peq_app/config.py.
"""

from __future__ import annotations

import json
from pathlib import Path

from interview_bot.models.settings import AppSettings

APP_NAME = "interview-practice-bot"

# XDG base directories
XDG_CONFIG_HOME = Path(Path.home() / ".config")  # os.environ.get("XDG_CONFIG_HOME") or
XDG_DATA_HOME = Path(Path.home() / ".local" / "share")  # os.environ.get("XDG_DATA_HOME") or

# App-specific directories
CONFIG_DIR = XDG_CONFIG_HOME / APP_NAME
DATA_DIR = XDG_DATA_HOME / APP_NAME
DB_PATH = DATA_DIR / "interview_bot.db"
SETTINGS_FILE = CONFIG_DIR / "settings.json"

DEFAULT_SETTINGS = AppSettings()


def ensure_dirs() -> None:
    """Create app directories if they don't exist."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_settings() -> AppSettings:
    """Load settings from disk, returning defaults if the file is missing or corrupt."""
    ensure_dirs()
    try:
        if SETTINGS_FILE.exists():
            data = json.loads(SETTINGS_FILE.read_text())
            return AppSettings.model_validate(data)
    except (json.JSONDecodeError, ValueError):
        pass
    return DEFAULT_SETTINGS


def save_settings(settings: AppSettings) -> None:
    """Persist settings to disk."""
    ensure_dirs()
    SETTINGS_FILE.write_text(json.dumps(settings.model_dump(), indent=2))
