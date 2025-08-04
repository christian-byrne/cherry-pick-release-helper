"""GitHub operations module for PR creation."""

import os
from typing import Optional

from github import Github, GithubException
from github.PullRequest import PullRequest


class GitHubOperations:
    """Handles GitHub operations for PR creation."""

    def __init__(self, token: Optional[str] = None) -> None:
        """Initialize GitHub operations."""
        # Support both GH_TOKEN and GITHUB_TOKEN environment variables
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not self.token:
            raise ValueError(
                "GitHub token required. Set GH_TOKEN or GITHUB_TOKEN environment variable."
            )
        self.github = Github(self.token)

    def create_pull_request(
        self,
        repo_name: str,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str,
        labels: Optional[list[str]] = None,
    ) -> tuple[bool, str, Optional[PullRequest]]:
        """Create a pull request."""
        try:
            repo = self.github.get_repo(repo_name)
            pr = repo.create_pull(
                title=title, body=body, head=head_branch, base=base_branch
            )

            if labels:
                pr.add_to_labels(*labels)

            return True, f"PR created successfully: {pr.html_url}", pr
        except GithubException as e:
            return False, f"Failed to create PR: {str(e)}", None

    def get_pr_url(self, pr: PullRequest) -> str:
        """Get the URL of a pull request."""
        return pr.html_url

    def check_pr_merged(self, repo_name: str, pr_number: int) -> bool:
        """Check if a PR has been merged."""
        try:
            repo = self.github.get_repo(repo_name)
            pr = repo.get_pull(pr_number)
            return pr.merged
        except GithubException:
            return False

    def get_repo_info(self, repo_path: str) -> tuple[Optional[str], Optional[str]]:
        """Extract repo owner and name from git remote URL."""
        import subprocess

        try:
            result = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                cwd=repo_path,
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                url = result.stdout.strip()
                if "github.com" in url:
                    if url.startswith("git@"):
                        parts = url.split(":")[-1].replace(".git", "").split("/")
                    else:
                        parts = (
                            url.split("github.com/")[-1].replace(".git", "").split("/")
                        )

                    if len(parts) >= 2:
                        return parts[0], parts[1]
        except Exception:
            pass

        return None, None

    def format_pr_body_for_cherry_pick(
        self, commits_info: list[dict], base_branch: str, target_branch: str
    ) -> str:
        """Format PR body for cherry-pick PRs."""
        body = f"## Cherry-pick from {base_branch} to {target_branch}\n\n"
        body += "### Commits included:\n\n"

        for info in commits_info:
            body += f"- **{info['short_hash']}** - {info['message']}\n"
            body += f"  - Author: {info['author']} ({info['author_email']})\n"
            body += f"  - Date: {info['date']}\n"
            body += f"  - Files changed: {len(info['files_changed'])}\n"
            body += f"  - Insertions: +{info['insertions']}, Deletions: -{info['deletions']}\n"
            if info.get("pr_number"):
                body += f"  - Original PR: #{info['pr_number']}\n"
            body += "\n"

        body += "### Summary of changes:\n\n"
        total_files = set()
        total_insertions = 0
        total_deletions = 0

        for info in commits_info:
            total_files.update(info["files_changed"])
            total_insertions += info["insertions"]
            total_deletions += info["deletions"]

        body += f"- Total commits: {len(commits_info)}\n"
        body += f"- Total files changed: {len(total_files)}\n"
        body += f"- Total insertions: +{total_insertions}\n"
        body += f"- Total deletions: -{total_deletions}\n\n"

        body += "### Files modified:\n\n"
        for file in sorted(total_files):
            body += f"- `{file}`\n"

        return body

    def format_pr_body_for_release(self, version: str, changes: str = "") -> str:
        """Format PR body for release PRs."""
        body = f"## Release v{version}\n\n"
        body += f"This PR bumps the version to `{version}`.\n\n"

        if changes:
            body += "### Changes included:\n\n"
            body += changes

        return body
