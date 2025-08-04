"""Tests for GitHub operations module."""

from unittest.mock import Mock, patch

import pytest
from github import GithubException

from src.github_ops import GitHubOperations


class TestGitHubOperations:
    """Test cases for GitHubOperations class."""

    @pytest.fixture
    def mock_github(self):
        """Create mock GitHub instance."""
        with patch("src.github_ops.Github") as mock:
            yield mock

    @pytest.fixture
    def github_ops(self, mock_github, monkeypatch):
        """Create GitHubOperations instance with mocked GitHub."""
        monkeypatch.setenv("GITHUB_TOKEN", "test-token")
        ops = GitHubOperations()
        return ops

    def test_init_with_token(self, mock_github):
        """Test initialization with explicit token."""
        ops = GitHubOperations(token="explicit-token")
        assert ops.token == "explicit-token"

    def test_init_without_token_raises_error(self, monkeypatch):
        """Test initialization without token raises error."""
        # Ensure both tokens are unset
        monkeypatch.delenv("GH_TOKEN", raising=False)
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        
        with pytest.raises(ValueError, match="GitHub token required. Set GH_TOKEN or GITHUB_TOKEN"):
            GitHubOperations()

    def test_create_pull_request_success(self, github_ops, mock_github):
        """Test successful PR creation."""
        mock_repo = Mock()
        mock_pr = Mock()
        mock_pr.html_url = "https://github.com/owner/repo/pull/123"
        mock_repo.create_pull.return_value = mock_pr
        github_ops.github.get_repo.return_value = mock_repo

        success, message, pr = github_ops.create_pull_request(
            "owner/repo",
            "Test PR",
            "Test body",
            "feature",
            "main",
            labels=["bug", "enhancement"],
        )

        assert success is True
        assert "https://github.com/owner/repo/pull/123" in message
        assert pr == mock_pr
        mock_pr.add_to_labels.assert_called_once_with("bug", "enhancement")

    def test_create_pull_request_failure(self, github_ops, mock_github):
        """Test failed PR creation."""
        github_ops.github.get_repo.side_effect = GithubException(
            404, {"message": "Not found"}
        )

        success, message, pr = github_ops.create_pull_request(
            "owner/repo",
            "Test PR",
            "Test body",
            "feature",
            "main",
        )

        assert success is False
        assert "Failed to create PR" in message
        assert pr is None

    def test_check_pr_merged(self, github_ops, mock_github):
        """Test checking if PR is merged."""
        mock_repo = Mock()
        mock_pr = Mock(merged=True)
        mock_repo.get_pull.return_value = mock_pr
        github_ops.github.get_repo.return_value = mock_repo

        assert github_ops.check_pr_merged("owner/repo", 123) is True

    def test_check_pr_not_merged(self, github_ops, mock_github):
        """Test checking if PR is not merged."""
        mock_repo = Mock()
        mock_pr = Mock(merged=False)
        mock_repo.get_pull.return_value = mock_pr
        github_ops.github.get_repo.return_value = mock_repo

        assert github_ops.check_pr_merged("owner/repo", 123) is False

    @patch("subprocess.run")
    def test_get_repo_info_ssh(self, mock_run, github_ops):
        """Test extracting repo info from SSH URL."""
        mock_run.return_value = Mock(
            returncode=0, stdout="git@github.com:owner/repo.git\n"
        )

        owner, name = github_ops.get_repo_info("/path/to/repo")
        assert owner == "owner"
        assert name == "repo"

    @patch("subprocess.run")
    def test_get_repo_info_https(self, mock_run, github_ops):
        """Test extracting repo info from HTTPS URL."""
        mock_run.return_value = Mock(
            returncode=0, stdout="https://github.com/owner/repo.git\n"
        )

        owner, name = github_ops.get_repo_info("/path/to/repo")
        assert owner == "owner"
        assert name == "repo"

    def test_format_pr_body_for_cherry_pick(self, github_ops):
        """Test formatting PR body for cherry-pick."""
        commits_info = [
            {
                "short_hash": "abc123",
                "message": "Fix bug",
                "author": "John Doe",
                "author_email": "john@example.com",
                "date": "2024-01-01T12:00:00",
                "files_changed": ["file1.py", "file2.py"],
                "insertions": 20,
                "deletions": 5,
                "pr_number": "42",
            },
            {
                "short_hash": "def456",
                "message": "Add feature",
                "author": "Jane Smith",
                "author_email": "jane@example.com",
                "date": "2024-01-02T12:00:00",
                "files_changed": ["file3.py"],
                "insertions": 30,
                "deletions": 10,
                "pr_number": None,
            },
        ]

        body = github_ops.format_pr_body_for_cherry_pick(
            commits_info, "main", "release/1.0"
        )

        assert "Cherry-pick from main to release/1.0" in body
        assert "abc123" in body
        assert "Fix bug" in body
        assert "John Doe" in body
        assert "Original PR: #42" in body
        assert "Total commits: 2" in body
        assert "Total files changed: 3" in body
        assert "Total insertions: +50" in body
        assert "Total deletions: -15" in body

    def test_format_pr_body_for_release(self, github_ops):
        """Test formatting PR body for release."""
        body = github_ops.format_pr_body_for_release(
            "2.0.0", "- Added new feature\n- Fixed bug"
        )

        assert "Release v2.0.0" in body
        assert "bumps the version to `2.0.0`" in body
        assert "Added new feature" in body
        assert "Fixed bug" in body
