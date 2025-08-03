#!/usr/bin/env python3
"""Interactive Cherry Pick - Main entry point."""

import os
import sys
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parent))

from src.tui import main as run_tui


@click.command()
@click.option(
    "--token",
    envvar="GITHUB_TOKEN",
    help="GitHub token for PR creation (or set GITHUB_TOKEN env var)",
)
@click.option(
    "--repo",
    default=".",
    help="Path to git repository (default: current directory)",
)
def main(token: str, repo: str) -> None:
    """Interactive TUI for managing cherry-pick workflows."""
    if token:
        os.environ["GITHUB_TOKEN"] = token

    if repo != ".":
        os.chdir(repo)

    try:
        run_tui()
    except KeyboardInterrupt:
        click.echo("\nExiting...")
        sys.exit(0)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
