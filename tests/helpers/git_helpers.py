"""Helper functions for git-related tests."""

from pathlib import Path

from git import Actor, Repo


def create_test_commits(
    repo: Repo,
    branch: str = "main",
    num_commits: int = 5,
    file_prefix: str = "file",
) -> list[str]:
    """Create test commits in a repository."""
    repo.heads[branch].checkout()
    commit_hashes = []

    for i in range(num_commits):
        filename = f"{file_prefix}_{i}.txt"
        filepath = Path(repo.working_dir) / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, "w") as f:
            f.write(f"Content for {filename}\n")
            f.write("Line 2\n")
            f.write("Line 3\n")

        repo.index.add([filename])
        commit = repo.index.commit(
            f"Add {filename}",
            author=Actor(f"Author{i}", f"author{i}@example.com"),
            committer=Actor("Committer", "committer@example.com"),
        )
        commit_hashes.append(commit.hexsha)

    return commit_hashes


def create_branch_with_commits(
    repo: Repo,
    branch_name: str,
    base_branch: str = "main",
    num_commits: int = 3,
) -> list[str]:
    """Create a new branch with commits."""
    repo.heads[base_branch].checkout()
    new_branch = repo.create_head(branch_name)
    new_branch.checkout()

    return create_test_commits(repo, branch_name, num_commits, f"{branch_name}_file")


def simulate_merge_conflict(
    repo: Repo,
    branch1: str,
    branch2: str,
    filename: str = "conflict.txt",
) -> None:
    """Create a merge conflict scenario between two branches."""
    # Make conflicting change in branch1
    repo.heads[branch1].checkout()
    filepath = Path(repo.working_dir) / filename

    with open(filepath, "w") as f:
        f.write("Content from branch1\n")

    repo.index.add([filename])
    repo.index.commit(f"Add {filename} in {branch1}")

    # Make conflicting change in branch2
    repo.heads[branch2].checkout()

    with open(filepath, "w") as f:
        f.write("Content from branch2\n")

    repo.index.add([filename])
    repo.index.commit(f"Add {filename} in {branch2}")


def get_commit_count(repo: Repo, branch: str) -> int:
    """Get the number of commits in a branch."""
    return len(list(repo.iter_commits(branch)))


def branch_contains_commit(repo: Repo, branch: str, commit_hash: str) -> bool:
    """Check if a branch contains a specific commit."""
    branch_commits = [c.hexsha for c in repo.iter_commits(branch)]
    return commit_hash in branch_commits
