#!/usr/bin/env python3
"""Display selected commits from session file in various formats."""

import sys
import yaml
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()

def load_session():
    """Load session file."""
    session_file = Path.home() / '.cherry_pick_session.yml'
    if not session_file.exists():
        console.print("[red]No session file found at ~/.cherry_pick_session.yml[/red]")
        return None
    
    with open(session_file, 'r') as f:
        return yaml.safe_load(f)

def show_selected_commits(session_data, format_type='table'):
    """Show selected commits in specified format."""
    commits = session_data['commits']
    selected_commits = [c for c in commits if c.get('selected', False)]
    
    if not selected_commits:
        console.print("[yellow]No commits selected in session[/yellow]")
        return
    
    console.print(f"\n[bold green]Found {len(selected_commits)} selected commits[/bold green]")
    console.print(f"Base branch: {session_data.get('base_branch', 'unknown')}")
    console.print(f"Target branch: {session_data.get('target_branch', 'unknown')}")
    
    if format_type == 'table':
        show_table(selected_commits)
    elif format_type == 'hashes':
        show_hashes(selected_commits)
    elif format_type == 'commands':
        show_commands(selected_commits)
    elif format_type == 'list':
        show_list(selected_commits)

def show_table(commits):
    """Show commits in a table format."""
    table = Table(title="Selected Commits", box=box.ROUNDED)
    table.add_column("#", width=3)
    table.add_column("Hash", width=10)
    table.add_column("Author", width=20)
    table.add_column("Message", width=60)
    
    for i, commit in enumerate(commits, 1):
        table.add_row(
            str(i),
            commit['short_hash'],
            commit['author'][:20],
            commit['message'].split('\n')[0][:60]
        )
    
    console.print(table)

def show_hashes(commits):
    """Show just the commit hashes."""
    console.print("\n[bold]Commit Hashes:[/bold]")
    for commit in commits:
        console.print(commit['hash'])

def show_commands(commits):
    """Show as git cherry-pick commands."""
    console.print("\n[bold]Git Commands:[/bold]")
    console.print("# Cherry-pick all selected commits:")
    hash_list = ' '.join(commit['hash'] for commit in commits)
    console.print(f"git cherry-pick {hash_list}")
    
    console.print("\n# Or one by one:")
    for i, commit in enumerate(commits, 1):
        msg = commit['message'].split('\n')[0][:50]
        console.print(f"git cherry-pick {commit['hash']}  # {i}. {msg}")

def show_list(commits):
    """Show as a detailed list."""
    console.print("\n[bold]Selected Commits:[/bold]")
    for i, commit in enumerate(commits, 1):
        console.print(f"\n[cyan]{i:2}. {commit['short_hash']}[/cyan] - {commit['author']}")
        console.print(f"    {commit['message'].split(chr(10))[0]}")
        console.print(f"    [dim]{commit['date']}[/dim]")

def main():
    """Main function."""
    format_type = 'table'
    if len(sys.argv) > 1:
        format_type = sys.argv[1].lower()
    
    valid_formats = ['table', 'hashes', 'commands', 'list']
    if format_type not in valid_formats:
        console.print(f"[red]Invalid format. Use one of: {', '.join(valid_formats)}[/red]")
        console.print("\nUsage examples:")
        console.print("  python show_selected.py table     # Show in table format")
        console.print("  python show_selected.py hashes    # Show just commit hashes")
        console.print("  python show_selected.py commands  # Show as git commands")
        console.print("  python show_selected.py list      # Show detailed list")
        sys.exit(1)
    
    session_data = load_session()
    if session_data:
        show_selected_commits(session_data, format_type)

if __name__ == "__main__":
    main()