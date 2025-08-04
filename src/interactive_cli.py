"""Interactive CLI for cherry-pick workflow using Rich."""

import sys
import yaml
from datetime import datetime
from pathlib import Path
from typing import Optional

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.syntax import Syntax
from rich.table import Table

from src.git_ops import CommitInfo, GitOperations
from src.github_ops import GitHubOperations
from src.logger import logger
from src.version_manager import VersionManager

console = Console()


class InteractiveCherryPick:
    """Interactive cherry-pick workflow using Rich CLI."""

    def __init__(self) -> None:
        """Initialize the interactive CLI."""
        self.git_ops = GitOperations()
        self.github_ops: Optional[GitHubOperations] = None
        self.version_manager = VersionManager()
        self.commits: list[CommitInfo] = []
        self.selected_indices: set[int] = set()
        self.current_branch = ""
        self.target_branch = ""
        self.base_branch = ""
        self.session_file = Path("~").expanduser() / ".cherry_pick_session.yml"

    def run(self) -> None:
        """Run the interactive cherry-pick workflow."""
        try:
            console.print("\n[bold cyan]Interactive Cherry Pick[/bold cyan]\n")

            # Try to load saved session first
            session_loaded = self._load_session()
            
            if not session_loaded:
                # Initialize repository normally
                self._initialize_repository()
            else:
                # Verify we're in the right state and re-load commits
                console.print("\n[green]Session restored! Re-loading commits...[/green]")
                self._initialize_repository()

            # Show commits and allow selection
            if self.commits:
                self._interactive_commit_selection()
            else:
                console.print("[yellow]No commits found to cherry-pick.[/yellow]")

        except KeyboardInterrupt:
            console.print("\n[red]Aborted by user.[/red]")
            sys.exit(0)
        except Exception as e:
            console.print(f"\n[red]Error: {e}[/red]")
            logger.error(f"Error in interactive cherry-pick: {e}", exc_info=True)
            sys.exit(1)

    def _initialize_repository(self) -> None:
        """Initialize repository and load commits."""
        # Fetch from remote
        with console.status("[cyan]Fetching from remote...[/cyan]"):
            self.git_ops.fetch_remote()

        self.current_branch = self.git_ops.get_current_branch()
        console.print(f"Current branch: [green]{self.current_branch}[/green]")

        # Get base branch
        self.base_branch = Prompt.ask(
            "Enter base branch with new commits", default="main"
        )

        # Get target branch
        self.target_branch = Prompt.ask(
            "Enter core branch to cherry-pick TO", default="core/1.24"
        )

        # Check if target branch exists
        local_exists = self.git_ops.branch_exists(self.target_branch, remote=False)
        remote_exists = self.git_ops.branch_exists(self.target_branch, remote=True)

        if not local_exists and not remote_exists:
            if Confirm.ask(f"Branch '{self.target_branch}' doesn't exist. Create it?"):
                self._create_core_branch()
            else:
                console.print("[red]Cannot proceed without target branch.[/red]")
                sys.exit(1)
        elif remote_exists and not local_exists:
            # Pull the remote branch
            console.print(
                f"Creating local branch from remote: [cyan]origin/{self.target_branch}[/cyan]"
            )
            self.git_ops.repo.create_head(
                self.target_branch, f"origin/{self.target_branch}"
            )

        # Switch to target branch and load commits
        console.print(f"Switching to branch: [cyan]{self.target_branch}[/cyan]")
        self.git_ops.checkout_branch(self.target_branch)

        with console.status(
            f"[cyan]Loading commits from {self.base_branch} not in {self.target_branch}...[/cyan]"
        ):
            self._load_commits()

    def _create_core_branch(self) -> None:
        """Create core branch from version commit."""
        # Extract version from branch name
        version_match = self.target_branch.split("/")[-1]
        console.print(
            f"Looking for commit with version [yellow]{version_match}[/yellow]..."
        )

        # First try to find a version tag
        commit_sha = self.git_ops.find_version_tag(version_match)

        if not commit_sha:
            console.print("No tag found, searching commit history...")
            commit_sha = self._find_version_commit(self.base_branch, version_match)

        if commit_sha:
            self.git_ops.create_branch(self.target_branch, commit_sha)
            self.git_ops.push_branch(self.target_branch)
            console.print(
                f"[green]Created branch {self.target_branch} from commit {commit_sha[:8]}[/green]"
            )
        else:
            console.print(
                f"[red]Could not find commit for version {version_match}[/red]"
            )
            sys.exit(1)

    def _find_version_commit(
        self, base_branch: str, target_version: str
    ) -> Optional[str]:
        """Find the commit where a specific version was set."""
        logger.info(
            f"Searching for commit with version {target_version} in {base_branch}"
        )

        # Switch to base branch to search
        original_branch = self.git_ops.get_current_branch()
        self.git_ops.checkout_branch(base_branch)

        try:
            # Similar logic to what we had in TUI but simplified
            version_patterns = [
                target_version,
                f"{target_version}.0",
                f"v{target_version}",
                f"v{target_version}.0",
            ]

            for commit in self.git_ops.repo.iter_commits(base_branch, max_count=2000):
                # Check commit message
                commit_msg = commit.message.lower()
                for pattern in version_patterns:
                    if pattern.lower() in commit_msg:
                        return commit.hexsha

                # Check changed files
                if commit.parents:
                    diffs = commit.parents[0].diff(commit)
                    for diff in diffs:
                        file_path = diff.a_path or diff.b_path
                        if any(
                            vf in file_path
                            for vf in ["package.json", "Cargo.toml", "pyproject.toml"]
                        ):
                            try:
                                if file_path in commit.tree:
                                    content = (
                                        commit.tree[file_path]
                                        .data_stream.read()
                                        .decode("utf-8")
                                    )
                                    for pattern in version_patterns:
                                        if (
                                            f'"{pattern}"' in content
                                            or f"'{pattern}'" in content
                                        ):
                                            return commit.hexsha
                            except Exception:
                                pass

            return None
        finally:
            self.git_ops.checkout_branch(original_branch)

    def _load_commits(self) -> None:
        """Load commits from base branch not in current branch."""
        commits = self.git_ops.get_commits_between("HEAD", self.base_branch)
        self.commits = []

        for commit in commits:
            commit_info = self.git_ops.get_commit_info(commit)
            self.commits.append(commit_info)

        console.print(f"Found [cyan]{len(self.commits)}[/cyan] commits to cherry-pick")

    def _interactive_commit_selection(self) -> None:
        """Interactive commit selection interface."""
        page = 0
        page_size = 20

        while True:
            console.clear()
            self._display_commit_table(page, page_size)

            # Show options
            console.print("\n[bold]Commands:[/bold]")
            console.print("  [cyan]n[/cyan] - Next page")
            console.print("  [cyan]p[/cyan] - Previous page")
            console.print("  [cyan]s <num>[/cyan] - Select/deselect commit by number")
            console.print("  [cyan]r <start>-<end>[/cyan] - Select range (e.g., r 1-5)")
            console.print("  [cyan]a[/cyan] - Select all")
            console.print("  [cyan]d[/cyan] - Deselect all")
            console.print("  [cyan]v <num>[/cyan] - View commit details")
            console.print("  [cyan]o <num>[/cyan] - Open commit on GitHub")
            console.print("  [cyan]save[/cyan] - Save current session")
            console.print("  [cyan]c[/cyan] - Continue with release workflow")
            console.print("  [cyan]export[/cyan] - Export selected commits (no workflow)")
            console.print("  [cyan]q[/cyan] - Quit")

            command = Prompt.ask("\nCommand").strip().lower()

            if command == "q":
                sys.exit(0)
            elif command == "n":
                if (page + 1) * page_size < len(self.commits):
                    page += 1
            elif command == "p":
                if page > 0:
                    page -= 1
            elif command == "a":
                self.selected_indices = set(range(len(self.commits)))
                self._save_session()  # Auto-save on selection change
            elif command == "d":
                self.selected_indices.clear()
                self._save_session()  # Auto-save on selection change
            elif command.startswith("s "):
                self._toggle_selection(command[2:])
            elif command.startswith("r "):
                self._select_range(command[2:])
            elif command.startswith("v "):
                self._view_commit_details(command[2:])
            elif command.startswith("o "):
                self._open_commit_on_github(command[2:])
            elif command == "save":
                self._save_session()
                console.print("[green]Session saved![/green]")
                Prompt.ask("Press Enter to continue")
            elif command == "export":
                if self.selected_indices:
                    self._export_selected_commits()
                    Prompt.ask("Press Enter to continue")
                else:
                    console.print("[yellow]No commits selected![/yellow]")
                    Prompt.ask("Press Enter to continue")
            elif command == "c":
                if self.selected_indices:
                    # Save session before proceeding
                    self._save_session()
                    self._start_release_workflow()
                    break
                else:
                    console.print("[yellow]No commits selected![/yellow]")
                    Prompt.ask("Press Enter to continue")

    def _display_commit_table(self, page: int, page_size: int) -> None:
        """Display a page of commits in a table."""
        start_idx = page * page_size
        end_idx = min(start_idx + page_size, len(self.commits))

        table = Table(
            title=f"Commits from {self.base_branch} not in {self.target_branch} (Page {page + 1})",
            box=box.ROUNDED,
        )

        table.add_column("#", style="dim", width=4)
        table.add_column("✓", width=3)
        table.add_column("Hash", style="cyan", width=10)
        table.add_column("Date", width=12)
        table.add_column("Author", width=20)
        table.add_column("Message", width=50)
        table.add_column("Files", width=8)
        table.add_column("Changes", width=12)

        for i in range(start_idx, end_idx):
            commit = self.commits[i]
            selected = "✓" if i in self.selected_indices else " "

            # Truncate message
            message = commit.message.split("\n")[0][:50]

            table.add_row(
                str(i + 1),
                selected,
                commit.short_hash,
                commit.date.strftime("%Y-%m-%d"),
                commit.author[:20],
                message,
                str(len(commit.files_changed)),
                f"+{commit.insertions} -{commit.deletions}",
            )

        console.print(table)
        console.print(f"\nSelected: [cyan]{len(self.selected_indices)}[/cyan] commits")

    def _toggle_selection(self, num_str: str) -> None:
        """Toggle selection of a commit."""
        try:
            num = int(num_str) - 1
            if 0 <= num < len(self.commits):
                if num in self.selected_indices:
                    self.selected_indices.remove(num)
                else:
                    self.selected_indices.add(num)
                self._save_session()  # Auto-save on selection change
            else:
                console.print(f"[red]Invalid commit number: {num_str}[/red]")
        except ValueError:
            console.print(f"[red]Invalid number: {num_str}[/red]")

    def _select_range(self, range_str: str) -> None:
        """Select a range of commits."""
        try:
            if "-" in range_str:
                start_str, end_str = range_str.split("-")
                start = int(start_str.strip()) - 1
                end = int(end_str.strip())

                if 0 <= start < len(self.commits) and start < end <= len(self.commits):
                    for i in range(start, end):
                        self.selected_indices.add(i)
                    self._save_session()  # Auto-save on selection change
                else:
                    console.print(f"[red]Invalid range: {range_str}[/red]")
            else:
                console.print("[red]Invalid range format. Use: r <start>-<end>[/red]")
        except ValueError:
            console.print(f"[red]Invalid range: {range_str}[/red]")

    def _view_commit_details(self, num_str: str) -> None:
        """View detailed information about a commit."""
        try:
            num = int(num_str) - 1
            if 0 <= num < len(self.commits):
                commit = self.commits[num]

                console.clear()
                console.print(
                    Panel(
                        f"[bold]Commit Details[/bold]\n\n"
                        f"[cyan]Hash:[/cyan] {commit.hash}\n"
                        f"[cyan]Author:[/cyan] {commit.author} <{commit.author_email}>\n"
                        f"[cyan]Date:[/cyan] {commit.date.strftime('%Y-%m-%d %H:%M:%S')}\n"
                        f"[cyan]Files:[/cyan] {len(commit.files_changed)} | "
                        f"+{commit.insertions} -{commit.deletions}\n\n"
                        f"[bold]Message:[/bold]\n{commit.message}\n\n"
                        f"[bold]Files Changed:[/bold]",
                        title=f"Commit {commit.short_hash}",
                        box=box.ROUNDED,
                    )
                )

                # Show files
                for file in commit.files_changed[:20]:
                    console.print(f"  {file}")
                if len(commit.files_changed) > 20:
                    console.print(
                        f"  ... and {len(commit.files_changed) - 20} more files"
                    )

                # Show diff preview if not too large
                if len(commit.diff) < 5000:
                    console.print("\n[bold]Diff Preview:[/bold]")
                    syntax = Syntax(commit.diff[:2000], "diff", theme="monokai")
                    console.print(syntax)
                    if len(commit.diff) > 2000:
                        console.print("... diff truncated ...")

                # Check if there's a PR reference in the commit message
                pr_number = self._extract_pr_number(commit.message)
                if pr_number:
                    console.print(f"\n[cyan]Associated PR:[/cyan] #{pr_number}")
                    if Confirm.ask("Open PR on GitHub?"):
                        self._open_pr_on_github(pr_number)

                Prompt.ask("\nPress Enter to continue")
            else:
                console.print(f"[red]Invalid commit number: {num_str}[/red]")
        except ValueError:
            console.print(f"[red]Invalid number: {num_str}[/red]")
    
    def _extract_pr_number(self, message: str) -> Optional[str]:
        """Extract PR number from commit message."""
        import re
        # Look for patterns like #123, (#123), or PR #123
        match = re.search(r'(?:#|PR\s*#)(\d+)', message)
        if match:
            return match.group(1)
        return None
    
    def _get_repo_info_from_remote(self) -> tuple[Optional[str], Optional[str]]:
        """Extract repository owner and name from git remote URL."""
        try:
            remote_url = self.git_ops.repo.remotes.origin.url
            
            # Handle different URL formats
            # HTTPS: https://github.com/owner/repo.git
            # SSH: git@github.com:owner/repo.git
            # Git: git://github.com/owner/repo.git
            
            import re
            
            # Try HTTPS format
            match = re.match(r'https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?$', remote_url)
            if match:
                return match.group(1), match.group(2)
            
            # Try SSH format
            match = re.match(r'git@github\.com:([^/]+)/([^/]+?)(?:\.git)?$', remote_url)
            if match:
                return match.group(1), match.group(2)
            
            # Try git:// format
            match = re.match(r'git://github\.com/([^/]+)/([^/]+?)(?:\.git)?$', remote_url)
            if match:
                return match.group(1), match.group(2)
            
            logger.warning(f"Could not parse GitHub repository from remote URL: {remote_url}")
            return None, None
            
        except Exception as e:
            logger.error(f"Error getting repository info from remote: {e}")
            return None, None
    
    def _open_commit_on_github(self, num_str: str) -> None:
        """Open a commit on GitHub in the browser."""
        try:
            num = int(num_str) - 1
            if 0 <= num < len(self.commits):
                commit = self.commits[num]
                
                # Get repository info from git remote
                repo_owner, repo_name = self._get_repo_info_from_remote()
                if repo_owner and repo_name:
                    url = f"https://github.com/{repo_owner}/{repo_name}/commit/{commit.hash}"
                    console.print(f"Opening: [cyan]{url}[/cyan]")
                    
                    import webbrowser
                    webbrowser.open(url)
                else:
                    console.print("[red]Could not determine repository information from git remote[/red]")
            else:
                console.print(f"[red]Invalid commit number: {num_str}[/red]")
        except ValueError:
            console.print(f"[red]Invalid number: {num_str}[/red]")
    
    def _open_pr_on_github(self, pr_number: str) -> None:
        """Open a PR on GitHub in the browser."""
        # Get repository info from git remote
        repo_owner, repo_name = self._get_repo_info_from_remote()
        if repo_owner and repo_name:
            url = f"https://github.com/{repo_owner}/{repo_name}/pull/{pr_number}"
            console.print(f"Opening: [cyan]{url}[/cyan]")
            
            import webbrowser
            webbrowser.open(url)
        else:
            console.print("[red]Could not determine repository information from git remote[/red]")
    
    def _save_session(self) -> None:
        """Save current session state to file."""
        try:
            session_data = {
                'timestamp': datetime.now().isoformat(),
                'repository_path': str(Path.cwd()),
                'current_branch': self.current_branch,
                'target_branch': self.target_branch,
                'base_branch': self.base_branch,
                'selected_indices': list(self.selected_indices),
                'commits': []
            }
            
            # Save commit info
            for i, commit in enumerate(self.commits):
                session_data['commits'].append({
                    'index': i,
                    'hash': commit.hash,
                    'short_hash': commit.short_hash,
                    'message': commit.message,
                    'author': commit.author,
                    'date': commit.date.isoformat(),
                    'selected': i in self.selected_indices
                })
            
            with open(self.session_file, 'w') as f:
                yaml.dump(session_data, f, default_flow_style=False)
            
            logger.info(f"Session saved to {self.session_file}")
            
        except Exception as e:
            logger.error(f"Failed to save session: {e}")
    
    def _load_session(self) -> bool:
        """Load session state from file. Returns True if session was loaded."""
        try:
            if not self.session_file.exists():
                return False
            
            with open(self.session_file, 'r') as f:
                session_data = yaml.safe_load(f)
            
            # Check if this is the same repository
            current_repo = str(Path.cwd())
            if session_data.get('repository_path') != current_repo:
                logger.info(f"Session is for different repository: {session_data.get('repository_path')} vs {current_repo}")
                return False
            
            # Restore state
            self.current_branch = session_data.get('current_branch', '')
            self.target_branch = session_data.get('target_branch', '')
            self.base_branch = session_data.get('base_branch', '')
            self.selected_indices = set(session_data.get('selected_indices', []))
            
            # Show session info
            timestamp = session_data.get('timestamp', 'unknown')
            selected_count = len(self.selected_indices)
            
            console.print(f"\n[yellow]Found saved session from {timestamp}[/yellow]")
            console.print(f"Repository: {session_data.get('repository_path')}")
            console.print(f"Target branch: {self.target_branch}")
            console.print(f"Base branch: {self.base_branch}")
            console.print(f"Selected commits: {selected_count}")
            
            if selected_count > 0:
                console.print("\n[cyan]Selected commits:[/cyan]")
                commits_data = session_data.get('commits', [])
                for commit_data in commits_data:
                    if commit_data.get('selected', False):
                        console.print(f"  • {commit_data['short_hash']} - {commit_data['message'][:60]}...")
            
            return Confirm.ask("\nRestore this session?")
            
        except Exception as e:
            logger.error(f"Failed to load session: {e}")
            return False
    
    def _clear_session(self) -> None:
        """Clear saved session file."""
        try:
            if self.session_file.exists():
                self.session_file.unlink()
                logger.info("Session file cleared")
        except Exception as e:
            logger.error(f"Failed to clear session: {e}")
    
    def _export_selected_commits(self) -> None:
        """Export selected commits in various formats."""
        # Get selected commits and sort by date (oldest first) for proper cherry-pick order
        selected_commits = [self.commits[i] for i in sorted(self.selected_indices)]
        selected_commits.sort(key=lambda c: c.date)
        
        console.print(f"\n[bold green]📋 Selected {len(selected_commits)} commits[/bold green]")
        
        # Show table
        table = Table(title="Selected Commits", box=box.ROUNDED)
        table.add_column("#", width=3)
        table.add_column("Hash", width=10)
        table.add_column("Author", width=20)
        table.add_column("Message", width=50)
        
        for i, commit in enumerate(selected_commits, 1):
            table.add_row(
                str(i),
                commit.short_hash,
                commit.author[:20],
                commit.message.split('\n')[0][:50]
            )
        
        console.print(table)
        
        # Show git commands
        console.print(f"\n[bold cyan]🔧 Git Commands:[/bold cyan]")
        console.print(f"[bold red]⚠️  IMPORTANT: Cherry-pick in chronological order (oldest → newest)![/bold red]")
        console.print()
        console.print("# Cherry-pick all selected commits:")
        hash_list = ' '.join(commit.hash for commit in selected_commits)
        console.print(f"git cherry-pick {hash_list}")
        
        console.print("\n# Or one by one (IN ORDER):")
        for i, commit in enumerate(selected_commits, 1):
            msg = commit.message.split('\n')[0][:40]
            console.print(f"git cherry-pick {commit.hash}  # {i}. {msg}")
        
        # Show hashes only
        console.print(f"\n[bold cyan]📝 Commit Hashes (for scripts):[/bold cyan]")
        for commit in selected_commits:
            console.print(commit.hash)

    def _start_release_workflow(self) -> None:
        """Start the complete release workflow with manual conflict resolution."""
        # Get selected commits and sort by date (oldest first) for proper cherry-pick order
        selected_commits = [self.commits[i] for i in sorted(self.selected_indices)]
        selected_commits.sort(key=lambda c: c.date)
        
        console.print(f"\n[bold green]🚀 Starting Release Workflow[/bold green]")
        console.print(f"Selected {len(selected_commits)} commits for cherry-pick")
        console.print(f"Base branch: {self.base_branch}")
        console.print(f"Target branch: {self.target_branch}")
        
        # Step 1: Create cherry-pick branch
        timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        cherry_pick_branch = f"cherry-pick-{self.target_branch.replace('/', '-')}-{timestamp}"
        
        console.print(f"\n[bold cyan]📋 Step 1: Creating cherry-pick branch[/bold cyan]")
        console.print(f"Branch: {cherry_pick_branch}")
        
        try:
            self.git_ops.checkout_branch(self.target_branch)
            self.git_ops.create_branch(cherry_pick_branch)
            self.git_ops.checkout_branch(cherry_pick_branch)
            console.print("[green]✓ Cherry-pick branch created and checked out[/green]")
        except Exception as e:
            console.print(f"[red]❌ Failed to create branch: {e}[/red]")
            return
        
        # Step 2: Manual cherry-pick with conflict resolution
        self._manual_cherry_pick_workflow(selected_commits, cherry_pick_branch)

    def _manual_cherry_pick_workflow(self, selected_commits, branch_name):
        """Guide user through manual cherry-pick with conflict resolution."""
        console.print(f"\n[bold cyan]🍒 Step 2: Cherry-picking commits (with manual conflict resolution)[/bold cyan]")
        
        # Show the commands they need to run
        console.print("\n[yellow]Please run these commands in your terminal:[/yellow]")
        console.print(f"[dim]# Make sure you're on the right branch[/dim]")
        console.print(f"git checkout {branch_name}")
        console.print()
        
        console.print("[dim]# Cherry-pick commits one by one IN ORDER (oldest to newest):[/dim]")
        console.print(f"[bold red]⚠️  IMPORTANT: Cherry-pick in the order shown below (oldest → newest)[/bold red]")
        console.print(f"[red]   Cherry-picking out of order can cause unnecessary conflicts![/red]")
        console.print()
        
        for i, commit in enumerate(selected_commits, 1):
            msg = commit.message.split('\n')[0][:50]
            console.print(f"git cherry-pick {commit.hash}  # {i}. {msg}")
        
        console.print(f"\n[bold yellow]⚠️  If you encounter conflicts:[/bold yellow]")
        console.print("1. Resolve conflicts in your editor")
        console.print("2. Run: git add <resolved-files>")
        console.print("3. Run: git cherry-pick --continue")
        console.print("4. Repeat for any remaining conflicts")
        
        console.print(f"\n[bold yellow]⚠️  If you want to skip a problematic commit:[/bold yellow]")
        console.print("git cherry-pick --skip")
        
        console.print(f"\n[bold yellow]⚠️  If you want to abort completely:[/bold yellow]")
        console.print("git cherry-pick --abort")
        
        # Wait for user to complete cherry-pick
        if Confirm.ask(f"\n✅ Have you completed the cherry-pick process on branch '{branch_name}'?"):
            self._continue_after_cherry_pick(selected_commits, branch_name)
        else:
            console.print("[yellow]Workflow paused. Run this tool again when ready to continue.[/yellow]")

    def _continue_after_cherry_pick(self, selected_commits, branch_name):
        """Continue workflow after manual cherry-pick is complete."""
        console.print(f"\n[bold cyan]✅ Step 3: Running tests[/bold cyan]")
        
        console.print("\n[yellow]Please run these test commands:[/yellow]")
        console.print("npm run test:unit")
        console.print("npm run test:component")
        console.print("# Also run any linting/formatting:")
        console.print("npm run lint")
        console.print("npm run format")
        
        if not Confirm.ask("\n✅ Did all tests pass?"):
            console.print("[red]❌ Please fix test failures before continuing[/red]")
            return
        
        # Step 4: Create PR
        console.print(f"\n[bold cyan]📝 Step 4: Creating Pull Request[/bold cyan]")
        
        if Confirm.ask("Create PR automatically?"):
            self._create_cherry_pick_pr(selected_commits, branch_name)
        else:
            self._show_manual_pr_commands(selected_commits, branch_name)

    def _show_manual_pr_commands(self, selected_commits, branch_name):
        """Show manual PR creation commands."""
        console.print(f"\n[yellow]Manual PR creation commands:[/yellow]")
        console.print(f"git push origin {branch_name}")
        
        # Generate PR description
        pr_title = f"Cherry-pick {len(selected_commits)} commits to {self.target_branch}"
        pr_body = self._generate_pr_body(selected_commits)
        
        console.print(f"\n[cyan]PR Title:[/cyan] {pr_title}")
        console.print(f"\n[cyan]PR Body:[/cyan]")
        console.print(pr_body)
        
        repo_owner, repo_name = self._get_repo_info_from_remote()
        if repo_owner and repo_name:
            pr_url = f"https://github.com/{repo_owner}/{repo_name}/compare/{self.target_branch}...{branch_name}"
            console.print(f"\n[cyan]Create PR at:[/cyan] {pr_url}")
        
        if Confirm.ask("\n✅ Have you created the PR and it's been merged?"):
            self._switch_back_to_core_and_pull()

    def _generate_pr_body(self, selected_commits):
        """Generate PR body with commit details.""" 
        lines = [
            f"## Cherry-pick {len(selected_commits)} commits to {self.target_branch}",
            "",
            "### Commits included:",
            ""
        ]
        
        for i, commit in enumerate(selected_commits, 1):
            lines.append(f"{i}. **{commit.short_hash}** - {commit.message.split(chr(10))[0]}")
            lines.append(f"   - Author: {commit.author}")
            lines.append(f"   - Date: {commit.date.strftime('%Y-%m-%d')}")
            lines.append("")
        
        lines.extend([
            "### Changes",
            f"- Cherry-picked {len(selected_commits)} commits from `{self.base_branch}` to `{self.target_branch}`",
            "- All tests passing",
            "- Ready for release",
            "",
            "🤖 Generated with Cherry-Pick Tool"
        ])
        
        return '\n'.join(lines)

    def _continue_to_version_bump(self):
        """Continue to version bump step."""
        console.print(f"\n[bold cyan]🏷️  Step 5: Version Bump Workflow[/bold cyan]")
        
        console.print("\n[yellow]Next steps:[/yellow]")
        console.print(f"1. git checkout {self.target_branch}")
        console.print(f"2. git pull origin {self.target_branch}")
        console.print("3. Create version bump branch")
        console.print("4. Update version in package.json (or relevant file)")
        console.print("5. Create PR with 'Release' label")
        
        if Confirm.ask("\nProceed with automated version bump?"):
            self._automated_version_bump()
        else:
            console.print("[green]✅ Cherry-pick workflow complete![/green]")
            console.print("Run version bump manually when ready.")

    def _automated_version_bump(self):
        """Automated version bump workflow."""
        console.print(f"\n[bold cyan]🔄 Automated Version Bump[/bold cyan]")
        
        # Get current version
        current_version = self.version_manager.get_current_version()
        if not current_version:
            console.print("[red]❌ Could not detect current version[/red]")
            return
        
        console.print(f"Current version: {current_version}")
        
        # Ask for bump type
        bump_type = Prompt.ask("Bump type", choices=["patch", "minor", "major"], default="patch")
        new_version = self.version_manager.bump_version(current_version, bump_type)
        
        console.print(f"New version: {new_version}")
        
        if Confirm.ask("Proceed with version bump?"):
            try:
                # Create version bump branch
                version_branch = f"release-{new_version}"
                self.git_ops.checkout_branch(self.target_branch)
                self.git_ops.pull_branch(self.target_branch)
                self.git_ops.create_branch(version_branch)
                self.git_ops.checkout_branch(version_branch)
                
                # Update version
                self.version_manager.update_version(new_version)
                
                # Show next steps
                console.print(f"\n[yellow]Complete the version bump:[/yellow]")
                console.print(f"git add .")
                console.print(f"git commit -m '{new_version}'")
                console.print(f"git push origin {version_branch}")
                
                console.print(f"\n[green]✅ Release workflow complete![/green]")
                console.print("Create the final release PR manually.")
                
            except Exception as e:
                console.print(f"[red]❌ Version bump failed: {e}[/red]")
    
    def _switch_back_to_core_and_pull(self):
        """Switch back to core branch and pull latest changes after PR merge."""
        console.print(f"\n[bold cyan]🔄 Step 5: Switch back to core branch and pull[/bold cyan]")
        
        console.print(f"\n[yellow]Run these commands:[/yellow]")
        console.print(f"git checkout {self.target_branch}")
        console.print(f"git pull origin {self.target_branch}")
        
        if Confirm.ask(f"\n✅ Have you switched to '{self.target_branch}' and pulled the latest changes?"):
            # Verify we're on the right branch and up to date
            try:
                current_branch = self.git_ops.get_current_branch()
                if current_branch != self.target_branch:
                    console.print(f"[yellow]Warning: You're on '{current_branch}', not '{self.target_branch}'[/yellow]")
                    if Confirm.ask("Switch automatically?"):
                        self.git_ops.checkout_branch(self.target_branch)
                        self.git_ops.pull_branch(self.target_branch)
                    else:
                        console.print("[red]Please switch to the correct branch before continuing[/red]")
                        return
                
                console.print(f"[green]✓ On {self.target_branch} branch and up to date[/green]")
                self._continue_to_version_bump()
                
            except Exception as e:
                console.print(f"[red]❌ Error checking branch status: {e}[/red]")
                console.print("Please manually verify you're on the correct branch and try again")
    
    def _create_cherry_pick_pr(self, selected_commits, branch_name):
        """Create PR automatically using GitHub API."""
        try:
            if not self.github_ops:
                self.github_ops = GitHubOperations()
        except ValueError:
            console.print("[red]GitHub token not found. Falling back to manual PR creation.[/red]")
            self._show_manual_pr_commands(selected_commits, branch_name)
            return
        
        console.print("\n[cyan]Creating PR automatically...[/cyan]")
        
        # Push branch first
        console.print(f"Pushing branch {branch_name}...")
        try:
            self.git_ops.push_branch(branch_name)
        except Exception as e:
            console.print(f"[red]❌ Failed to push branch: {e}[/red]")
            return
        
        # Create PR
        repo_owner, repo_name = self._get_repo_info_from_remote()
        if not repo_owner or repo_name:
            console.print("[red]Could not determine repository info[/red]")
            return
        
        pr_title = f"Cherry-pick {len(selected_commits)} commits to {self.target_branch}"
        pr_body = self._generate_pr_body(selected_commits)
        
        success, message, pr = self.github_ops.create_pull_request(
            f"{repo_owner}/{repo_name}", 
            pr_title, 
            pr_body, 
            branch_name, 
            self.target_branch
        )
        
        if success:
            console.print(f"[green]✅ PR created successfully![/green]")
            console.print(f"[cyan]PR URL:[/cyan] {message}")
            
            if Confirm.ask("\n✅ Has the PR been reviewed and merged?"):
                self._switch_back_to_core_and_pull()
        else:
            console.print(f"[red]❌ Failed to create PR: {message}[/red]")
            console.print("Falling back to manual PR creation...")
            self._show_manual_pr_commands(selected_commits, branch_name)

    def _proceed_with_cherry_pick(self) -> None:
        """Proceed with cherry-picking selected commits."""
        selected_commits = [self.commits[i] for i in sorted(self.selected_indices)]

        console.print(
            f"\n[bold]Selected {len(selected_commits)} commits for cherry-pick[/bold]"
        )

        if not Confirm.ask("Proceed with cherry-pick?"):
            return

        # Create new branch
        new_branch = f"cherry-pick-{self.target_branch.replace('/', '-')}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        console.print(f"Creating branch: [cyan]{new_branch}[/cyan]")

        self.git_ops.checkout_branch(self.target_branch)
        self.git_ops.create_branch(new_branch)
        self.git_ops.checkout_branch(new_branch)

        # Cherry-pick commits
        commit_hashes = [c.hash for c in selected_commits]

        with console.status("[cyan]Cherry-picking commits...[/cyan]"):
            success, message = self.git_ops.cherry_pick_commits(commit_hashes)

        if success:
            console.print("[green]Cherry-pick successful![/green]")
            
            # Clear session on success
            self._clear_session()

            # Run tests if requested
            if Confirm.ask("Run tests before creating PR?"):
                self._run_tests()

            # Create PR
            if Confirm.ask("Create pull request?"):
                self._create_pr(selected_commits, new_branch)
        else:
            console.print(f"[red]Cherry-pick failed: {message}[/red]")
            
            # Handle conflicts
            if "CONFLICT" in message:
                console.print("\n[yellow]Conflicts detected! Here are your options:[/yellow]")
                console.print("1. [cyan]Resolve conflicts manually and run 'git cherry-pick --continue'[/cyan]")
                console.print("2. [cyan]Skip this commit with 'git cherry-pick --skip'[/cyan]")
                console.print("3. [cyan]Abort cherry-pick with 'git cherry-pick --abort'[/cyan]")
                console.print("\n[green]Your session has been saved. You can run this tool again after resolving conflicts.[/green]")
                console.print(f"[green]Branch: {new_branch}[/green]")
            else:
                # Clear session on non-conflict failures
                self._clear_session()

    def _run_tests(self) -> None:
        """Run tests."""
        import subprocess

        test_cmd = Prompt.ask("Enter test command", default="npm run test:unit")

        with console.status(f"[cyan]Running: {test_cmd}[/cyan]"):
            result = subprocess.run(
                test_cmd, shell=True, capture_output=True, text=True
            )

        if result.returncode == 0:
            console.print("[green]Tests passed![/green]")
        else:
            console.print("[red]Tests failed![/red]")
            console.print(result.stdout[-1000:] if result.stdout else "")
            console.print(result.stderr[-1000:] if result.stderr else "")

            if not Confirm.ask("Continue anyway?"):
                sys.exit(1)

    def _create_pr(self, commits: list[CommitInfo], branch: str) -> None:
        """Create a pull request."""
        try:
            if not self.github_ops:
                self.github_ops = GitHubOperations()
        except ValueError:
            console.print(
                "[red]GitHub token not found. Set GH_TOKEN or GITHUB_TOKEN environment variable.[/red]"
            )
            return

        repo_owner, repo_name = self.github_ops.get_repo_info(".")
        if not repo_owner or not repo_name:
            console.print("[red]Could not determine repository information[/red]")
            return

        # Format commits for PR body
        commits_data = []
        for c in commits:
            commits_data.append(
                {
                    "short_hash": c.short_hash,
                    "message": c.message,
                    "author": c.author,
                    "author_email": c.author_email,
                    "date": c.date.isoformat(),
                    "files_changed": c.files_changed,
                    "insertions": c.insertions,
                    "deletions": c.deletions,
                    "pr_number": None,
                }
            )

        pr_body = self.github_ops.format_pr_body_for_cherry_pick(
            commits_data, self.current_branch, self.target_branch
        )

        title = f"Cherry-pick {len(commits)} commits to {self.target_branch}"

        # Push branch
        console.print(f"Pushing branch [cyan]{branch}[/cyan]...")
        self.git_ops.push_branch(branch)

        # Create PR
        with console.status("[cyan]Creating pull request...[/cyan]"):
            success, message, pr = self.github_ops.create_pull_request(
                f"{repo_owner}/{repo_name}", title, pr_body, branch, self.target_branch
            )

        if success:
            console.print(f"[green]Pull request created: {message}[/green]")
            
            # Ask to open PR in browser
            if Confirm.ask("Open PR in browser?"):
                import webbrowser
                try:
                    webbrowser.open(message)
                except Exception as e:
                    console.print(f"[yellow]Could not open browser: {e}[/yellow]")
                    console.print(f"[cyan]URL: {message}[/cyan]")

            # Ask about version bump
            if Confirm.ask("Create version bump PR after merge?"):
                console.print(
                    "[yellow]Please merge the PR, then run this tool again to create the version bump.[/yellow]"
                )
        else:
            console.print(f"[red]Failed to create PR: {message}[/red]")


def main() -> None:
    """Run the interactive cherry-pick CLI."""
    app = InteractiveCherryPick()
    app.run()


if __name__ == "__main__":
    main()

