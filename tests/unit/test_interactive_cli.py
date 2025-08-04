"""Tests for interactive CLI module."""

from datetime import datetime
from unittest.mock import Mock, patch

import pytest

from src.git_ops import CommitInfo
from src.interactive_cli import InteractiveCherryPick


class TestInteractiveCherryPick:
    """Test cases for InteractiveCherryPick class."""

    @pytest.fixture
    def mock_git_ops(self):
        """Create a mock GitOperations instance."""
        with patch("src.interactive_cli.GitOperations") as mock:
            git_ops = mock.return_value
            git_ops.get_current_branch.return_value = "main"
            git_ops.branch_exists.return_value = True
            git_ops.fetch_remote.return_value = None
            git_ops.checkout_branch.return_value = None
            git_ops.create_branch.return_value = None
            git_ops.push_branch.return_value = None
            git_ops.get_commits_between.return_value = []
            yield git_ops

    @pytest.fixture
    def mock_github_ops(self):
        """Create a mock GitHubOperations instance."""
        with patch("src.interactive_cli.GitHubOperations") as mock:
            github_ops = mock.return_value
            github_ops.get_repo_info.return_value = ("owner", "repo")
            github_ops.format_pr_body_for_cherry_pick.return_value = "PR body"
            github_ops.create_pull_request.return_value = (True, "PR URL", None)
            yield github_ops

    @pytest.fixture
    def mock_console(self):
        """Mock the console object."""
        with patch("src.interactive_cli.console") as mock:
            yield mock

    @pytest.fixture
    def cli(self, mock_git_ops):
        """Create InteractiveCherryPick instance with mocked dependencies."""
        return InteractiveCherryPick()

    def test_init(self, cli):
        """Test initialization of InteractiveCherryPick."""
        assert cli.commits == []
        assert cli.selected_indices == set()
        assert cli.current_branch == ""
        assert cli.target_branch == ""
        assert cli.base_branch == ""

    def test_toggle_selection_valid(self, cli):
        """Test toggling selection of a valid commit."""
        # Add some test commits
        cli.commits = [
            Mock(spec=CommitInfo, short_hash="abc123"),
            Mock(spec=CommitInfo, short_hash="def456"),
        ]

        # Toggle selection on
        cli._toggle_selection("1")
        assert 0 in cli.selected_indices

        # Toggle selection off
        cli._toggle_selection("1")
        assert 0 not in cli.selected_indices

    def test_toggle_selection_invalid(self, cli, mock_console):
        """Test toggling selection with invalid input."""
        cli.commits = [Mock(spec=CommitInfo)]

        # Invalid number
        cli._toggle_selection("invalid")
        mock_console.print.assert_called_with("[red]Invalid number: invalid[/red]")

        # Out of range
        cli._toggle_selection("5")
        mock_console.print.assert_called_with("[red]Invalid commit number: 5[/red]")

    def test_select_range_valid(self, cli):
        """Test selecting a valid range of commits."""
        cli.commits = [Mock(spec=CommitInfo) for _ in range(10)]

        cli._select_range("1-5")
        assert cli.selected_indices == {0, 1, 2, 3, 4}

    def test_select_range_invalid(self, cli, mock_console):
        """Test selecting invalid ranges."""
        cli.commits = [Mock(spec=CommitInfo) for _ in range(5)]

        # Invalid format
        cli._select_range("1:5")
        mock_console.print.assert_called()

        # Out of range
        cli._select_range("1-10")
        mock_console.print.assert_called_with("[red]Invalid range: 1-10[/red]")

    @patch("src.interactive_cli.Prompt.ask")
    def test_view_commit_details(self, mock_prompt, cli, mock_console):
        """Test viewing commit details."""
        commit = Mock(
            spec=CommitInfo,
            hash="abcdef1234567890",
            short_hash="abcdef12",
            author="Test Author",
            author_email="test@example.com",
            date=datetime.now(),
            message="Test commit message",
            files_changed=["file1.txt", "file2.txt"],
            insertions=10,
            deletions=5,
            diff="diff content",
        )
        cli.commits = [commit]

        mock_prompt.return_value = ""
        cli._view_commit_details("1")

        # Check that console.clear was called
        mock_console.clear.assert_called_once()
        # Check that a panel was printed
        mock_console.print.assert_called()

    def test_find_version_commit(self, cli, mock_git_ops):
        """Test finding version commit."""
        # Mock commit with version in message
        mock_commit = Mock()
        mock_commit.hexsha = "abc123"
        mock_commit.message = "Release version 1.24.0"
        mock_commit.parents = []

        mock_git_ops.repo.iter_commits.return_value = [mock_commit]
        mock_git_ops.get_current_branch.return_value = "main"

        result = cli._find_version_commit("main", "1.24")
        assert result == "abc123"

    @patch("src.interactive_cli.Confirm.ask")
    @patch("src.interactive_cli.Prompt.ask")
    def test_create_core_branch(self, mock_prompt, mock_confirm, cli, mock_git_ops):
        """Test creating core branch from version commit."""
        cli.target_branch = "core/1.24"
        mock_git_ops.find_version_tag.return_value = "tag123"

        cli._create_core_branch()

        mock_git_ops.create_branch.assert_called_with("core/1.24", "tag123")
        mock_git_ops.push_branch.assert_called_with("core/1.24")

    def test_load_commits(self, cli, mock_git_ops):
        """Test loading commits."""
        mock_commit = Mock()
        mock_commits = [mock_commit]
        mock_git_ops.get_commits_between.return_value = mock_commits

        mock_commit_info = Mock(spec=CommitInfo)
        mock_git_ops.get_commit_info.return_value = mock_commit_info

        cli._load_commits()

        assert len(cli.commits) == 1
        assert cli.commits[0] == mock_commit_info

    @patch("subprocess.run")
    @patch("src.interactive_cli.Prompt.ask")
    @patch("src.interactive_cli.Confirm.ask")
    def test_run_tests_success(
        self, mock_confirm, mock_prompt, mock_run, cli, mock_console
    ):
        """Test running tests successfully."""
        mock_prompt.return_value = "npm test"
        mock_run.return_value = Mock(returncode=0, stdout="", stderr="")

        cli._run_tests()

        mock_run.assert_called_with(
            "npm test", shell=True, capture_output=True, text=True
        )
        mock_console.print.assert_called_with("[green]Tests passed![/green]")

    @patch("subprocess.run")
    @patch("src.interactive_cli.Prompt.ask")
    @patch("src.interactive_cli.Confirm.ask")
    def test_run_tests_failure(
        self, mock_confirm, mock_prompt, mock_run, cli, mock_console
    ):
        """Test running tests with failure."""
        mock_prompt.return_value = "npm test"
        mock_run.return_value = Mock(returncode=1, stdout="Error", stderr="")
        mock_confirm.return_value = True  # Continue anyway

        cli._run_tests()

        mock_console.print.assert_any_call("[red]Tests failed![/red]")

    @patch("src.interactive_cli.Confirm.ask")
    @patch("src.interactive_cli.GitHubOperations")
    def test_create_pr(
        self, mock_github_class, mock_confirm, cli, mock_git_ops, mock_console
    ):
        """Test creating a pull request."""
        # Setup
        cli.github_ops = None
        cli.current_branch = "main"
        cli.target_branch = "core/1.24"

        commits = [
            Mock(
                spec=CommitInfo,
                short_hash="abc123",
                message="Test commit",
                author="Test Author",
                author_email="test@example.com",
                date=datetime.now(),
                files_changed=[],
                insertions=1,
                deletions=0,
            )
        ]

        # Mock GitHub operations
        github_ops = Mock()
        mock_github_class.return_value = github_ops
        github_ops.get_repo_info.return_value = ("owner", "repo")
        github_ops.format_pr_body_for_cherry_pick.return_value = "PR body"
        github_ops.create_pull_request.return_value = (
            True,
            "https://github.com/owner/repo/pull/123",
            None,
        )

        # Mock the confirm prompt
        mock_confirm.return_value = False  # Don't ask about version bump

        cli._create_pr(commits, "test-branch")

        # Verify PR was created
        github_ops.create_pull_request.assert_called_once()
        mock_console.print.assert_any_call(
            "[green]Pull request created: https://github.com/owner/repo/pull/123[/green]"
        )

