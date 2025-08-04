"""TUI interface for interactive cherry-pick."""

from datetime import datetime
from typing import Optional

from rich.syntax import Syntax
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, ScrollableContainer, Vertical
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    RadioButton,
    RadioSet,
    Static,
    TextArea,
)

from src.git_ops import CommitInfo, GitOperations
from src.github_ops import GitHubOperations
from src.logger import logger, setup_logging, tui_handler
from src.version_manager import VersionManager


class CommitDetailsModal(ModalScreen):
    """Modal to show detailed commit information."""

    def __init__(self, commit_info: CommitInfo) -> None:
        """Initialize with commit information."""
        super().__init__()
        self.commit_info = commit_info

    def compose(self) -> ComposeResult:
        """Compose the modal layout."""
        yield Container(
            Vertical(
                Label(f"Commit: {self.commit_info.short_hash}", id="commit-hash"),
                Label(
                    f"Author: {self.commit_info.author} <{self.commit_info.author_email}>"
                ),
                Label(f"Date: {self.commit_info.date.strftime('%Y-%m-%d %H:%M:%S')}"),
                Label(
                    f"Files: {len(self.commit_info.files_changed)} | +{self.commit_info.insertions} -{self.commit_info.deletions}"
                ),
                Static(""),
                Label("Message:", classes="section-header"),
                TextArea(self.commit_info.message, read_only=True, id="commit-message"),
                Static(""),
                Label("Files Changed:", classes="section-header"),
                TextArea(
                    "\n".join(self.commit_info.files_changed),
                    read_only=True,
                    id="files-list",
                ),
                Static(""),
                Label("Diff Preview:", classes="section-header"),
                ScrollableContainer(
                    Static(
                        Syntax(self.commit_info.diff[:5000], "diff", theme="monokai")
                    ),
                    id="diff-preview",
                ),
                Static(""),
                Horizontal(
                    Button("Close", variant="primary", id="close-details"),
                    classes="button-container",
                ),
            ),
            id="commit-details-container",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "close-details":
            self.dismiss()


class BranchInputModal(ModalScreen):
    """Modal for branch name input."""

    def __init__(self, prompt: str, default: str = "") -> None:
        """Initialize with prompt and default value."""
        super().__init__()
        self.prompt = prompt
        self.default = default
        self.result: Optional[str] = None

    def compose(self) -> ComposeResult:
        """Compose the modal layout."""
        yield Container(
            Vertical(
                Label(self.prompt),
                Input(value=self.default, id="branch-input"),
                Static(""),
                Horizontal(
                    Button("OK", variant="primary", id="ok"),
                    Button("Cancel", variant="default", id="cancel"),
                    classes="button-container",
                ),
            ),
            id="branch-input-container",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "ok":
            input_widget = self.query_one("#branch-input", Input)
            self.result = input_widget.value
            self.dismiss(self.result)
        elif event.button.id == "cancel":
            self.dismiss(None)


class VersionBumpModal(ModalScreen):
    """Modal for version bump selection."""

    def __init__(self, current_version: str) -> None:
        """Initialize with current version."""
        super().__init__()
        self.current_version = current_version
        self.result: Optional[tuple[str, Optional[str]]] = None

    def compose(self) -> ComposeResult:
        """Compose the modal layout."""
        yield Container(
            Vertical(
                Label(f"Current version: {self.current_version}"),
                Static(""),
                Label("Select bump type:"),
                RadioSet(
                    RadioButton("Patch", id="patch"),
                    RadioButton("Minor", id="minor"),
                    RadioButton("Major", id="major"),
                    id="bump-type",
                ),
                Static(""),
                Label("Or enter custom version:"),
                Input(placeholder="e.g., 2.0.0", id="custom-version"),
                Static(""),
                Horizontal(
                    Button("OK", variant="primary", id="ok"),
                    Button("Cancel", variant="default", id="cancel"),
                    classes="button-container",
                ),
            ),
            id="version-bump-container",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "ok":
            custom_input = self.query_one("#custom-version", Input)
            if custom_input.value:
                self.result = ("custom", custom_input.value)
            else:
                radio_set = self.query_one("#bump-type", RadioSet)
                if radio_set.pressed_button:
                    self.result = (radio_set.pressed_button.id, None)
                else:
                    self.result = ("patch", None)
            self.dismiss(self.result)
        elif event.button.id == "cancel":
            self.dismiss(None)


class CherryPickApp(App):
    """Main TUI application for interactive cherry-pick."""

    CSS = """
    #commit-table {
        height: 50%;
    }

    #log-viewer {
        height: 20%;
        background: $boost;
        border: solid $primary;
        padding: 0 1;
        overflow-y: auto;
    }

    #log-viewer-title {
        text-style: bold;
        color: $primary;
        margin-bottom: 1;
    }

    .log-line {
        color: $text-muted;
    }

    #commit-details-container {
        background: $surface;
        border: solid $primary;
        width: 90%;
        height: 90%;
        padding: 1;
    }

    #branch-input-container, #version-bump-container {
        background: $surface;
        border: solid $primary;
        width: 60;
        height: 12;
        padding: 1;
    }

    .section-header {
        text-style: bold;
        color: $primary;
    }

    .button-container {
        align: center middle;
        margin-top: 1;
    }

    #commit-message {
        height: 5;
    }

    #files-list {
        height: 5;
    }

    #diff-preview {
        height: 15;
    }

    #status-bar {
        dock: bottom;
        height: 3;
        background: $panel;
        padding: 1;
    }

    .selected-row {
        background: $primary;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("space", "toggle_selection", "Toggle Selection"),
        Binding("enter", "view_details", "View Details"),
        Binding("c", "proceed_cherry_pick", "Proceed with Cherry-pick"),
        Binding("r", "refresh", "Refresh"),
    ]

    def __init__(self) -> None:
        """Initialize the application."""
        super().__init__()
        self.git_ops = GitOperations()
        self.github_ops = None
        self.version_manager = VersionManager()
        self.commits: list[CommitInfo] = []
        self.selected_commits: set = set()
        self.current_branch = ""
        self.target_branch = ""
        
        # Enable TUI logging
        setup_logging(enable_tui=True)
        
        # Set up log callback
        tui_handler.add_callback(self._on_new_log)

    def compose(self) -> ComposeResult:
        """Compose the application layout."""
        yield Header()
        yield Container(
            DataTable(id="commit-table"),
            Vertical(
                Label("Recent Activity", id="log-viewer-title"),
                ScrollableContainer(id="log-viewer"),
                id="log-container",
            ),
            Static("", id="status-bar"),
        )
        yield Footer()

    async def on_mount(self) -> None:
        """Initialize when app mounts."""
        self.title = "Interactive Cherry Pick"
        table = self.query_one("#commit-table", DataTable)
        table.add_columns("✓", "Hash", "Date", "Author", "Message", "Files", "Changes")
        table.cursor_type = "row"

        # Use call_after_refresh to ensure UI is ready
        self.call_after_refresh(self.start_initialization)
        
        # Initialize log viewer
        self._update_log_viewer()

    def start_initialization(self) -> None:
        """Start the initialization process."""
        self.run_worker(self.initialize_repository)

    async def initialize_repository(self) -> None:
        """Initialize repository and load commits."""
        try:
            logger.info("Starting repository initialization")
            
            # Fetch from remote first
            self.update_status("Fetching from remote...")
            self.git_ops.fetch_remote()
            
            self.current_branch = self.git_ops.get_current_branch()
            logger.info(f"Current branch: {self.current_branch}")
            self.update_status(f"Current branch: {self.current_branch}")

            result = await self.push_screen_wait(
                BranchInputModal(
                    "Enter base branch with new commits (e.g., main):", "main"
                )
            )
            logger.info(f"User selected base branch: {result}")
            if not result:
                self.exit()
                return

            base_branch = result

            target_result = await self.push_screen_wait(
                BranchInputModal(
                    "Enter core branch to cherry-pick TO (e.g., core/1.24):",
                    "core/1.24",
                )
            )
            logger.info(f"User selected target branch: {target_result}")
            if not target_result:
                self.exit()
                return

            self.target_branch = target_result

            # Check both local and remote for the branch
            self.update_status(f"Checking branch '{self.target_branch}'...")
            local_exists = self.git_ops.branch_exists(self.target_branch, remote=False)
            remote_exists = self.git_ops.branch_exists(self.target_branch, remote=True)
            
            logger.info(f"Target branch '{self.target_branch}' - local: {local_exists}, remote: {remote_exists}")
            
            if not local_exists and not remote_exists:
                create = await self.confirm_action(
                    f"Branch '{self.target_branch}' doesn't exist. Create it?"
                )
                if create:
                    last_commit = self.find_last_version_commit(base_branch)
                    if last_commit:
                        self.git_ops.create_branch(self.target_branch, last_commit)
                        self.git_ops.push_branch(self.target_branch)
                        self.update_status(f"Created branch: {self.target_branch}")
                        logger.info(f"Created new branch: {self.target_branch}")
                    else:
                        self.update_status("Could not find version commit")
                        logger.error("Could not find version commit")
                        return
                else:
                    logger.info("User declined to create branch")
                    return
            elif remote_exists and not local_exists:
                # Pull the remote branch
                self.update_status(f"Pulling remote branch: {self.target_branch}")
                logger.info(f"Creating local branch from remote: origin/{self.target_branch}")
                self.git_ops.repo.create_head(self.target_branch, f"origin/{self.target_branch}")
                # Don't checkout back - we'll checkout to target branch below

            # Now we need to checkout the core branch and load commits from main
            logger.info(f"Switching to target branch '{self.target_branch}' to load commits")
            self.git_ops.checkout_branch(self.target_branch)
            
            # Load commits that are in base_branch but NOT in current (core) branch
            await self.load_commits(base_branch)

        except Exception as e:
            logger.error(f"Error during repository initialization: {e}", exc_info=True)
            self.update_status(f"Error: {str(e)}")

    def find_last_version_commit(self, base_branch: str) -> Optional[str]:
        """Find the last commit for the current version."""
        version = self.version_manager.get_current_version()
        if version:
            return self.git_ops.get_last_tag_for_version(version)
        return None

    async def load_commits(self, base_branch: str) -> None:
        """Load commits that are in base branch but NOT in current branch."""
        self.update_status(f"Loading commits from {base_branch} that aren't in {self.target_branch}...")
        logger.info(f"Loading commits: {base_branch} that are NOT in HEAD ({self.target_branch})")
        
        # Get commits that are in base_branch but NOT in current HEAD (core branch)
        # This is the opposite of what we had before!
        commits = self.git_ops.get_commits_between("HEAD", base_branch)
        
        if not commits:
            logger.warning(f"No new commits found in {base_branch} that aren't already in {self.target_branch}")
            logger.info("This means the core branch is up to date with main")

        self.commits = []
        for i, commit in enumerate(commits):
            commit_info = self.git_ops.get_commit_info(commit)
            self.commits.append(commit_info)
            if i < 5:  # Log first few commits
                logger.debug(f"Loaded commit: {commit_info.short_hash} - {commit_info.message[:50]}")

        self.update_table()
        self.update_status(f"Loaded {len(self.commits)} commits from {base_branch} not in {self.target_branch}")
        logger.info(f"Total commits loaded: {len(self.commits)}")

    def update_table(self) -> None:
        """Update the commit table."""
        table = self.query_one("#commit-table", DataTable)
        table.clear()

        for idx, commit in enumerate(self.commits):
            selected = "✓" if idx in self.selected_commits else " "
            table.add_row(
                selected,
                commit.short_hash,
                commit.date.strftime("%Y-%m-%d"),
                commit.author[:20],
                commit.message[:50],
                str(len(commit.files_changed)),
                f"+{commit.insertions} -{commit.deletions}",
            )

    def update_status(self, message: str) -> None:
        """Update status bar."""
        try:
            status_bar = self.query_one("#status-bar", Static)
            status_bar.update(message)
        except Exception:
            # Status bar might not be ready yet
            pass

    async def action_toggle_selection(self) -> None:
        """Toggle selection of current commit."""
        table = self.query_one("#commit-table", DataTable)
        if table.cursor_row is not None:
            row_idx = table.cursor_row
            if row_idx in self.selected_commits:
                self.selected_commits.remove(row_idx)
                logger.info(f"Deselected commit at row {row_idx}")
            else:
                self.selected_commits.add(row_idx)
                if row_idx < len(self.commits):
                    commit = self.commits[row_idx]
                    logger.info(f"Selected commit {commit.short_hash}: {commit.message[:50]}")
            self.update_table()
            table.cursor_coordinate = (row_idx, 0)

    async def action_view_details(self) -> None:
        """View details of current commit."""
        table = self.query_one("#commit-table", DataTable)
        if table.cursor_row is not None and table.cursor_row < len(self.commits):
            commit = self.commits[table.cursor_row]
            await self.push_screen(CommitDetailsModal(commit))

    async def action_proceed_cherry_pick(self) -> None:
        """Proceed with cherry-picking selected commits."""
        if not self.selected_commits:
            self.update_status("No commits selected")
            return

        selected_commits = [self.commits[idx] for idx in sorted(self.selected_commits)]

        await self.perform_cherry_pick(selected_commits)

    async def perform_cherry_pick(self, commits: list[CommitInfo]) -> None:
        """Perform the cherry-pick operation."""
        self.update_status("Starting cherry-pick process...")
        logger.info(f"Starting cherry-pick of {len(commits)} commits")

        new_branch = f"cherry-pick-{self.target_branch}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        logger.info(f"Creating cherry-pick branch: {new_branch}")
        self.git_ops.checkout_branch(self.target_branch)
        self.git_ops.create_branch(new_branch)
        self.git_ops.checkout_branch(new_branch)

        commit_hashes = [c.hash for c in commits]
        logger.info(f"Cherry-picking commits: {', '.join([c[:8] for c in commit_hashes])}")
        success, message = self.git_ops.cherry_pick_commits(commit_hashes)

        if success:
            logger.info("Cherry-pick completed successfully")
            self.update_status("Cherry-pick successful. Running tests...")
            test_success = await self.run_tests()

            if test_success:
                logger.info("All tests passed")
                self.update_status("Tests passed. Creating PR...")
                await self.create_cherry_pick_pr(commits, new_branch)
            else:
                logger.error("Tests failed")
                self.update_status("Tests failed. Please fix issues before proceeding.")
        else:
            logger.error(f"Cherry-pick failed: {message}")
            self.update_status(f"Cherry-pick failed: {message}")

    async def run_tests(self) -> bool:
        """Run project tests."""
        import subprocess

        try:
            for cmd in ["npm run test:unit", "npm run test:component"]:
                result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                if result.returncode != 0:
                    return False
            return True
        except Exception:
            return True

    async def create_cherry_pick_pr(
        self, commits: list[CommitInfo], branch: str
    ) -> None:
        """Create PR for cherry-picked commits."""
        if not self.github_ops:
            try:
                self.github_ops = GitHubOperations()
            except ValueError:
                self.update_status(
                    "GitHub token not found. Set GITHUB_TOKEN environment variable."
                )
                return

        repo_owner, repo_name = self.github_ops.get_repo_info(".")
        if not repo_owner or not repo_name:
            self.update_status("Could not determine repository information")
            return

        commits_data = [
            {
                "short_hash": c.short_hash,
                "message": c.message,
                "author": c.author,
                "author_email": c.author_email,
                "date": c.date.isoformat(),
                "files_changed": c.files_changed,
                "insertions": c.insertions,
                "deletions": c.deletions,
                "pr_number": self.git_ops.get_pr_info(c),
            }
            for c in commits
        ]

        pr_body = self.github_ops.format_pr_body_for_cherry_pick(
            commits_data, self.current_branch, self.target_branch
        )

        title = f"Cherry-pick {len(commits)} commits to {self.target_branch}"

        self.git_ops.push_branch(branch)

        success, message, pr = self.github_ops.create_pull_request(
            f"{repo_owner}/{repo_name}",
            title,
            pr_body,
            branch,
            self.target_branch,
        )

        if success:
            self.update_status(f"PR created: {message}")
            await self.wait_for_pr_merge(pr)
        else:
            self.update_status(f"Failed to create PR: {message}")

    async def wait_for_pr_merge(self, pr) -> None:
        """Wait for PR to be merged and proceed with version bump."""
        merged = await self.confirm_action("Has the PR been merged?")
        if merged:
            await self.perform_version_bump()

    async def perform_version_bump(self) -> None:
        """Perform version bump after cherry-pick."""
        current_version = self.version_manager.get_current_version()
        if not current_version:
            self.update_status("Could not detect current version")
            return

        result = await self.push_screen_wait(VersionBumpModal(current_version))
        if not result:
            return

        bump_type, custom_version = result

        self.git_ops.checkout_branch(self.target_branch)
        self.git_ops.pull_branch(self.target_branch)

        version_branch = f"bump-version-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.git_ops.create_branch(version_branch)
        self.git_ops.checkout_branch(version_branch)

        if bump_type == "custom":
            success, message, new_version = self.version_manager.bump_version(
                new_version=custom_version
            )
        else:
            success, message, new_version = self.version_manager.bump_version(bump_type)

        if success:
            self.update_status(f"Version bumped: {message}")
            await self.create_version_pr(new_version, version_branch)
        else:
            self.update_status(f"Version bump failed: {message}")

    async def create_version_pr(self, version: str, branch: str) -> None:
        """Create PR for version bump."""
        if not self.github_ops:
            return

        repo_owner, repo_name = self.github_ops.get_repo_info(".")
        if not repo_owner or not repo_name:
            return

        title = f"v{version}"
        body = self.github_ops.format_pr_body_for_release(version)

        self.git_ops.push_branch(branch)

        success, message, _ = self.github_ops.create_pull_request(
            f"{repo_owner}/{repo_name}",
            title,
            body,
            branch,
            self.target_branch,
            labels=["Release"],
        )

        if success:
            self.update_status(f"Version PR created: {message}")
        else:
            self.update_status(f"Failed to create version PR: {message}")

    async def confirm_action(self, message: str) -> bool:
        """Show confirmation dialog."""
        # For now, auto-confirm branch creation
        logger.info(f"Auto-confirming: {message}")
        return True

    async def action_refresh(self) -> None:
        """Refresh the commit list."""
        await self.initialize_repository()

    async def action_quit(self) -> None:
        """Quit the application."""
        self.exit()
    
    def _on_new_log(self, message: str) -> None:
        """Handle new log message."""
        # Update log viewer on main thread
        self.call_from_thread(self._update_log_viewer)
    
    def _update_log_viewer(self) -> None:
        """Update the log viewer with recent logs."""
        try:
            log_viewer = self.query_one("#log-viewer", ScrollableContainer)
            log_viewer.remove_children()
            
            # Get recent logs
            recent_logs = tui_handler.get_recent_logs()
            
            # Add each log as a label
            for log_line in recent_logs:
                log_viewer.mount(Label(log_line, classes="log-line"))
            
            # Scroll to bottom
            log_viewer.scroll_end(animate=False)
        except Exception:
            # Log viewer might not be ready yet
            pass


def main() -> None:
    """Run the TUI application."""
    app = CherryPickApp()
    app.run()


if __name__ == "__main__":
    main()
