"""Git operations module for interactive cherry-pick."""

import contextlib
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

from git import Commit, GitCommandError, Repo

from .logger import logger


@dataclass
class CommitInfo:
    """Information about a git commit."""

    hash: str
    short_hash: str
    message: str
    author: str
    author_email: str
    date: datetime
    files_changed: list[str]
    insertions: int
    deletions: int
    diff: str


@dataclass
class ConflictInfo:
    """Information about potential merge conflicts."""

    has_conflicts: bool
    conflicting_files: list[str]
    conflict_details: str


class GitOperations:
    """Handles all git operations for the cherry-pick process."""

    def __init__(self, repo_path: str = ".") -> None:
        """Initialize GitOperations with repository path."""
        self.repo_path = Path(repo_path)
        self.repo = Repo(self.repo_path)
        logger.info(f"Initialized GitOperations for repo: {self.repo_path}")

    def get_current_branch(self) -> str:
        """Get the name of the current branch."""
        return self.repo.active_branch.name

    def get_remote_branches(self) -> list[str]:
        """Get list of all remote branches."""
        remote_branches = []
        for ref in list(self.repo.refs):
            # Check if it's a remote reference by looking at the path
            if ref.path.startswith("refs/remotes/"):
                remote_branches.append(ref.name)
        return remote_branches

    def get_local_branches(self) -> list[str]:
        """Get list of all local branches."""
        return [branch.name for branch in list(self.repo.branches)]

    def branch_exists(self, branch_name: str, remote: bool = False) -> bool:
        """Check if a branch exists locally or remotely."""
        if remote:
            exists = f"origin/{branch_name}" in self.get_remote_branches()
            logger.debug(f"Remote branch '{branch_name}' exists: {exists}")
        else:
            exists = branch_name in self.get_local_branches()
            logger.debug(f"Local branch '{branch_name}' exists: {exists}")
        return exists

    def create_branch(
        self, branch_name: str, from_commit: Optional[str] = None
    ) -> None:
        """Create a new branch from a specific commit or HEAD."""
        if from_commit:
            logger.info(
                f"Creating branch '{branch_name}' from commit {from_commit[:8]}"
            )
            commit = self.repo.commit(from_commit)
            self.repo.create_head(branch_name, commit)
        else:
            logger.info(f"Creating branch '{branch_name}' from HEAD")
            self.repo.create_head(branch_name)

    def checkout_branch(self, branch_name: str) -> None:
        """Checkout to a specific branch."""
        logger.info(f"Checking out branch '{branch_name}'")
        self.repo.heads[branch_name].checkout()

    def push_branch(self, branch_name: str, force: bool = False) -> None:
        """Push a branch to remote."""
        logger.info(
            f"Pushing branch '{branch_name}' to remote{' (force)' if force else ''}"
        )
        try:
            if force:
                self.repo.remotes.origin.push(
                    f"{branch_name}:{branch_name}", force=True
                )
            else:
                self.repo.remotes.origin.push(f"{branch_name}:{branch_name}")
            logger.info(f"Successfully pushed '{branch_name}'")
        except Exception as e:
            logger.error(f"Failed to push branch: {e}")
            raise

    def get_commits_between(
        self, base_ref: str, head_ref: Optional[str] = None
    ) -> list[Commit]:
        """Get all commits between two references."""
        try:
            rev_range = f"{base_ref}..{head_ref}" if head_ref else f"{base_ref}..HEAD"

            logger.info(f"Getting commits between: {rev_range}")
            commits = list(self.repo.iter_commits(rev_range))
            logger.info(f"Found {len(commits)} commits")

            # Log first few commits for debugging
            for i, commit in enumerate(commits[:3]):
                logger.debug(
                    f"Commit {i}: {commit.hexsha[:8]} - {str(commit.message).strip()[:50]}"
                )

            return commits
        except Exception as e:
            logger.error(
                f"Error getting commits between {base_ref} and {head_ref}: {e}"
            )
            return []

    def get_commit_info(self, commit: Commit) -> CommitInfo:
        """Get detailed information about a commit."""
        stats = commit.stats.total
        diff = self._get_commit_diff(commit)

        return CommitInfo(
            hash=commit.hexsha,
            short_hash=commit.hexsha[:8],
            message=str(commit.message).strip(),
            author=str(commit.author.name) if commit.author.name else "",
            author_email=str(commit.author.email) if commit.author.email else "",
            date=commit.authored_datetime,
            files_changed=list(stats.keys()),
            insertions=stats.get("insertions", 0),
            deletions=stats.get("deletions", 0),
            diff=diff,
        )

    def _get_commit_diff(self, commit: Commit) -> str:
        """Get the diff for a specific commit."""
        if commit.parents:
            diff = self.repo.git.diff(commit.parents[0].hexsha, commit.hexsha)
        else:
            diff = self.repo.git.show(commit.hexsha)
        return str(diff)

    def check_cherry_pick_conflicts(
        self, commit_hash: str, target_branch: str
    ) -> ConflictInfo:
        """Check if cherry-picking a commit would result in conflicts."""
        original_branch = self.get_current_branch()
        temp_branch = f"temp-conflict-check-{commit_hash[:8]}"

        try:
            self.create_branch(temp_branch, target_branch)
            self.checkout_branch(temp_branch)

            try:
                self.repo.git.cherry_pick(commit_hash, no_commit=True)
                has_conflicts = False
                conflicting_files = []
                conflict_details = ""
            except GitCommandError as e:
                has_conflicts = True
                conflicting_files = self._get_conflicting_files()
                conflict_details = str(e)
                # Reset the index to clean up the failed cherry-pick
                with contextlib.suppress(Exception):
                    self.repo.git.reset("--hard", "HEAD")

            return ConflictInfo(
                has_conflicts=has_conflicts,
                conflicting_files=conflicting_files,
                conflict_details=conflict_details,
            )
        finally:
            self.checkout_branch(original_branch)
            if temp_branch in self.get_local_branches():
                self.repo.git.branch("-D", temp_branch)

    def _get_conflicting_files(self) -> list[str]:
        """Get list of files with merge conflicts."""
        result = subprocess.run(
            ["git", "diff", "--name-only", "--diff-filter=U"],
            cwd=self.repo_path,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and result.stdout:
            return result.stdout.strip().split("\n")
        return []

    def cherry_pick_commits(
        self, commit_hashes: list[str], no_commit: bool = False
    ) -> tuple[bool, str]:
        """Cherry-pick a list of commits."""
        try:
            for commit_hash in commit_hashes:
                if no_commit:
                    self.repo.git.cherry_pick(commit_hash, no_commit=True)
                else:
                    self.repo.git.cherry_pick(commit_hash)
            return True, "All commits cherry-picked successfully"
        except GitCommandError as e:
            return False, str(e)

    def get_last_tag_for_version(self, version_prefix: str) -> Optional[str]:
        """Get the last commit for a specific version."""
        try:
            commits = list(self.repo.iter_commits("--all"))
            for commit in commits:
                if version_prefix in commit.message:
                    return commit.hexsha
            return None
        except Exception:
            return None

    def find_version_tag(self, version: str) -> Optional[str]:
        """Find a tag that matches the given version."""
        try:
            # Try different tag formats
            tag_patterns = [
                version,
                f"v{version}",
                f"V{version}",
                f"{version}.0",
                f"v{version}.0",
                f"V{version}.0",
            ]

            for tag in self.repo.tags:
                tag_name = tag.name
                if tag_name in tag_patterns:
                    logger.info(f"Found tag '{tag_name}' for version {version}")
                    return tag.commit.hexsha

            logger.debug(f"No tag found for version {version}")
            return None
        except Exception as e:
            logger.error(f"Error searching for version tag: {e}")
            return None

    def fetch_remote(self) -> None:
        """Fetch from remote repository."""
        try:
            logger.info("Fetching from remote...")
            self.repo.remotes.origin.fetch()
            logger.info("Fetch completed")
        except Exception as e:
            logger.error(f"Error fetching from remote: {e}")

    def pull_branch(self, branch_name: str) -> None:
        """Pull latest changes for a branch."""
        logger.info(f"Pulling latest changes for branch '{branch_name}'")
        self.checkout_branch(branch_name)
        self.repo.remotes.origin.pull()
        logger.info("Pull completed")

    def get_pr_info(self, commit: Commit) -> Optional[str]:
        """Try to extract PR information from commit message."""
        message = str(commit.message)
        if "#" in message:
            import re

            pr_match = re.search(r"#(\d+)", message)
            if pr_match:
                return pr_match.group(1)
        return None
