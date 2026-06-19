"""Entry point for the interview practice bot.

Usage:
    iview run              Launch the TUI
    iview list-profiles    List all profiles (headless)
    iview settings         Show current settings
"""

from __future__ import annotations

import asyncio

import click

@click.group()
def main() -> None:
    """Interview Practice Bot — LLM-powered interview preparation."""


@main.command()
def run() -> None:
    """Launch the Textual TUI."""

    asyncio.run(_run_app())


async def _run_app() -> None:
    """Bootstrap the database then launch the TUI."""
    from interview_bot.db.database import init_db
    from interview_bot.ui_tui.app import InterviewApp

    await init_db()
    app = InterviewApp()
    await app.run_async()


@main.command()
def list_profiles() -> None:
    """List all interview profiles (headless)."""
    asyncio.run(_list_profiles())


async def _list_profiles() -> None:
    from interview_bot.db.database import get_db, init_db
    from interview_bot.db.repository import list_profiles

    await init_db()
    db = await get_db()
    try:
        profiles = await list_profiles(db)
        if not profiles:
            click.echo("No profiles found. Run 'iview run' to create one.")
            return
        for p in profiles:
            click.echo(f"  [{p.id}] {p.position} @ {p.company_name}")
            click.echo(f"    Questions: {p.question_count}  Sessions: {p.session_count}")
    finally:
        await db.close()


@main.command()
def settings() -> None:
    """Show current settings."""
    from interview_bot.config import load_settings

    s = load_settings()
    api_display = f"{s.api_key[:8]}..." if s.api_key else "(not set)"
    click.echo(f"  Provider:    {s.provider}")
    click.echo(f"  API Key:     {api_display}")
    click.echo(f"  Base URL:    {s.api_base_url}")
    click.echo(f"  Model:       {s.model}")
    click.echo(f"  Questions/session: {s.questions_per_session}")
    click.echo(f"  Auto-generate:     {s.enable_auto_generate}")


if __name__ == "__main__":
    main()
