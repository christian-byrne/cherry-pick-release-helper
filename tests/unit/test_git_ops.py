"""Tests for git operations module."""

from datetime import datetime
from unittest.mock import Mock, patch

import pytest
from git import Commit, GitCommandError, Repo

from src.git_ops import CommitInfo, GitOperations


class TestGitOperations:
    """Test cases for GitOperations class."""

    @pytest.fixture
    def mock_repo(self):
        """Create a mock repository."""
        repo = Mock(spec=Repo)
        mock_branch = Mock()
        mock_branch.name = "main"
        repo.active_branch = mock_branch

        mock_main = Mock()
        mock_main.name = "main"
        mock_develop = Mock()
        mock_develop.name = "develop"
        repo.branches = [mock_main, mock_develop]

        repo.refs = []
        repo.remotes = Mock()
        repo.remotes.origin = Mock()
        return repo

    @pytest.fixture
    def git_ops(self, mock_repo):
        """Create GitOperations instance with mocked repo."""
        with patch("src.git_ops.Repo", return_value=mock_repo):
            ops = GitOperations(".")
            ops.repo = mock_repo
            return ops

    def test_get_current_branch(self, git_ops):
        """Test getting current branch name."""
        assert git_ops.get_current_branch() == "main"

    def test_get_remote_branches(self, git_ops):
        """Test getting list of remote branches."""
        # Create mock remote refs
        mock_remote_ref1 = Mock()
        mock_remote_ref1.path = "refs/remotes/origin/main"
        mock_remote_ref1.name = "origin/main"

        mock_remote_ref2 = Mock()
        mock_remote_ref2.path = "refs/remotes/origin/develop"
        mock_remote_ref2.name = "origin/develop"

        mock_local_ref = Mock()
        mock_local_ref.path = "refs/heads/feature"
        mock_local_ref.name = "feature"

        git_ops.repo.refs = [mock_remote_ref1, mock_remote_ref2, mock_local_ref]

        branches = git_ops.get_remote_branches()
        assert len(branches) == 2
        assert "origin/main" in branches
        assert "origin/develop" in branches
        assert "feature" not in branches

    def test_get_local_branches(self, git_ops):
        """Test getting list of local branches."""
        branches = git_ops.get_local_branches()
        assert len(branches) == 2
        assert "main" in branches
        assert "develop" in branches

    def test_branch_exists_local(self, git_ops):
        """Test checking if local branch exists."""
        assert git_ops.branch_exists("main") is True
        assert git_ops.branch_exists("feature") is False

    def test_create_branch_from_head(self, git_ops):
        """Test creating branch from HEAD."""
        git_ops.create_branch("feature")
        git_ops.repo.create_head.assert_called_once_with("feature")

    def test_create_branch_from_commit(self, git_ops):
        """Test creating branch from specific commit."""
        mock_commit = Mock()
        git_ops.repo.commit.return_value = mock_commit

        git_ops.create_branch("feature", "abc123")
        git_ops.repo.commit.assert_called_once_with("abc123")
        git_ops.repo.create_head.assert_called_once_with("feature", mock_commit)

    def test_checkout_branch(self, git_ops):
        """Test checking out a branch."""
        mock_branch = Mock()
        git_ops.repo.heads = {"develop": mock_branch}

        git_ops.checkout_branch("develop")
        mock_branch.checkout.assert_called_once()

    def test_push_branch(self, git_ops):
        """Test pushing branch to remote."""
        git_ops.push_branch("feature")
        git_ops.repo.remotes.origin.push.assert_called_once_with("feature:feature")

    def test_push_branch_force(self, git_ops):
        """Test force pushing branch to remote."""
        git_ops.push_branch("feature", force=True)
        git_ops.repo.remotes.origin.push.assert_called_once_with(
            "feature:feature", force=True
        )

    def test_get_commits_between(self, git_ops):
        """Test getting commits between references."""
        # Create proper mock commits with required attributes
        mock_commit1 = Mock(spec=Commit)
        mock_commit1.hexsha = "abcdef1234567890"
        mock_commit1.message = "Test commit 1"

        mock_commit2 = Mock(spec=Commit)
        mock_commit2.hexsha = "1234567890abcdef"
        mock_commit2.message = "Test commit 2"

        mock_commits = [mock_commit1, mock_commit2]
        git_ops.repo.iter_commits.return_value = mock_commits

        commits = git_ops.get_commits_between("main", "develop")
        git_ops.repo.iter_commits.assert_called_once_with("main..develop")
        assert len(commits) == 2

    def test_get_commit_info(self, git_ops):
        """Test getting detailed commit information."""
        mock_commit = Mock(spec=Commit)
        mock_commit.hexsha = "abcdef1234567890"
        mock_commit.message = "Test commit message"
        mock_commit.author.name = "Test Author"
        mock_commit.author.email = "test@example.com"
        mock_commit.authored_datetime = datetime.now()
        mock_commit.stats.total = {
            "file1.txt": {"insertions": 10, "deletions": 5},
            "insertions": 10,
            "deletions": 5,
        }
        mock_commit.parents = [Mock(hexsha="parent123")]

        git_ops.repo.git.diff.return_value = "diff content"

        info = git_ops.get_commit_info(mock_commit)

        assert isinstance(info, CommitInfo)
        assert info.hash == "abcdef1234567890"
        assert info.short_hash == "abcdef12"
        assert info.message == "Test commit message"
        assert info.author == "Test Author"
        assert info.insertions == 10
        assert info.deletions == 5

    @patch("subprocess.run")
    def test_get_conflicting_files(self, mock_run, git_ops):
        """Test getting list of conflicting files."""
        mock_run.return_value = Mock(returncode=0, stdout="file1.txt\nfile2.txt\n")

        files = git_ops._get_conflicting_files()
        assert files == ["file1.txt", "file2.txt"]

    def test_cherry_pick_commits_success(self, git_ops):
        """Test successful cherry-pick of commits."""
        git_ops.repo.git.cherry_pick = Mock()

        success, message = git_ops.cherry_pick_commits(["abc123", "def456"])

        assert success is True
        assert message == "All commits cherry-picked successfully"
        assert git_ops.repo.git.cherry_pick.call_count == 2

    def test_cherry_pick_commits_failure(self, git_ops):
        """Test failed cherry-pick of commits."""
        git_ops.repo.git.cherry_pick = Mock(
            side_effect=GitCommandError("cherry-pick", 1)
        )

        success, message = git_ops.cherry_pick_commits(["abc123"])

        assert success is False
        assert "cherry-pick" in message

    def test_fetch_remote(self, git_ops):
        """Test fetching from remote repository."""
        git_ops.fetch_remote()
        git_ops.repo.remotes.origin.fetch.assert_called_once()

    def test_pull_branch(self, git_ops):
        """Test pulling latest changes for a branch."""
        git_ops.checkout_branch = Mock()

        git_ops.pull_branch("develop")

        git_ops.checkout_branch.assert_called_once_with("develop")
        git_ops.repo.remotes.origin.pull.assert_called_once()

    def test_get_pr_info_with_pr(self, git_ops):
        """Test extracting PR information from commit message."""
        mock_commit = Mock(spec=Commit)
        mock_commit.message = "Fix bug (#123)"

        pr_info = git_ops.get_pr_info(mock_commit)
        assert pr_info == "123"

    def test_get_pr_info_without_pr(self, git_ops):
        """Test extracting PR info when no PR reference exists."""
        mock_commit = Mock(spec=Commit)
        mock_commit.message = "Fix bug"

        pr_info = git_ops.get_pr_info(mock_commit)
        assert pr_info is None
