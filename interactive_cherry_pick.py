#!/usr/bin/env python3
"""Interactive Cherry Pick - Main entry point."""

import os
import sys
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).parent))

from src.interactive_cli import main as run_cli
from src.logger import logger, setup_logging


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
@click.option(
    "--debug",
    is_flag=True,
    help="Enable debug logging",
)
def main(token: str, repo: str, debug: bool) -> None:
    """Interactive TUI for managing cherry-pick workflows."""
    # Set up logging (enable TUI handler)
    log_level = "DEBUG" if debug else "INFO"
    setup_logging(log_level, enable_tui=True)

    if token:
        os.environ["GITHUB_TOKEN"] = token

    if repo != ".":
        # Convert to absolute path before changing directory
        repo_path = Path(repo).resolve()
        os.chdir(repo_path)
        logger.info(f"Changed to repository directory: {repo_path}")

    try:
        run_cli()
    except KeyboardInterrupt:
        click.echo("\nExiting...")
        sys.exit(0)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
