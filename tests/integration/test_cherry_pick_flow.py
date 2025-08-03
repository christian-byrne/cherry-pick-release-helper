"""Integration tests for the complete cherry-pick flow."""

import json
from pathlib import Path

from src.git_ops import GitOperations
from src.version_manager import VersionManager
from tests.helpers.git_helpers import create_branch_with_commits, create_test_commits


class TestCherryPickFlow:
    """Integration tests for cherry-pick workflow."""

    def test_basic_cherry_pick_flow(self, temp_git_repo, tmp_path):
        """Test basic cherry-pick workflow."""
        # Setup
        git_ops = GitOperations(temp_git_repo.working_dir)

        # Create feature branch with commits
        feature_commits = create_branch_with_commits(
            temp_git_repo, "feature/test", "main", 3
        )

        # Create core branch
        temp_git_repo.heads.main.checkout()
        core_branch = temp_git_repo.create_head("core/1.0")

        # Get commits to cherry-pick
        commits = git_ops.get_commits_between("main", "feature/test")
        assert len(commits) == 3

        # Cherry-pick commits to core branch
        core_branch.checkout()
        success, message = git_ops.cherry_pick_commits(feature_commits[:2])

        assert success is True
        assert "successfully" in message

        # Verify commits are in core branch
        core_commits = list(temp_git_repo.iter_commits("core/1.0"))
        assert len(core_commits) == 3  # Initial + 2 cherry-picked

    def test_version_detection_and_bumping(self, tmp_path):
        """Test version detection and bumping in different project types."""
        # Test with npm project
        package_json = tmp_path / "package.json"
        package_json.write_text(json.dumps({"name": "test", "version": "1.0.0"}))

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "1.0.0"

        success, message, new_version = vm.bump_version("minor")
        assert success is True
        assert new_version == "1.1.0"

        # Verify file was updated
        with open(package_json) as f:
            data = json.load(f)
        assert data["version"] == "1.1.0"

    def test_conflict_detection(self, temp_git_repo):
        """Test conflict detection before cherry-pick."""
        git_ops = GitOperations(temp_git_repo.working_dir)

        # Get initial commit
        initial_commit = list(temp_git_repo.iter_commits())[-1]

        # Create feature branch from initial commit
        feature_branch = temp_git_repo.create_head("feature/conflict", initial_commit)
        feature_branch.checkout()

        # Create file in feature branch
        conflict_file = Path(temp_git_repo.working_dir) / "conflict.txt"
        conflict_file.write_text("Feature branch content")
        temp_git_repo.index.add(["conflict.txt"])
        feature_commit = temp_git_repo.index.commit("Add conflict file in feature")

        # Switch to main and create conflicting file
        main_branch = temp_git_repo.heads.main
        main_branch.checkout()

        conflict_file.write_text("Main branch content")
        temp_git_repo.index.add(["conflict.txt"])
        temp_git_repo.index.commit("Add conflict file in main")

        # Check for conflicts
        conflict_info = git_ops.check_cherry_pick_conflicts(
            feature_commit.hexsha, "main"
        )

        assert conflict_info.has_conflicts is True
        assert "conflict.txt" in conflict_info.conflicting_files

    def test_branch_creation_from_version(self, temp_git_repo, tmp_path):
        """Test creating branch from last version commit."""
        git_ops = GitOperations(temp_git_repo.working_dir)

        # Add version file
        package_json = Path(temp_git_repo.working_dir) / "package.json"
        package_json.write_text(json.dumps({"name": "test", "version": "1.0.0"}))
        temp_git_repo.index.add(["package.json"])
        version_commit = temp_git_repo.index.commit("Set version to 1.0.0")

        # Add more commits
        create_test_commits(temp_git_repo, "main", 3)

        # Find last version commit
        last_commit = git_ops.get_last_tag_for_version("1.0.0")
        assert last_commit == version_commit.hexsha

        # Create branch from version commit
        git_ops.create_branch("core/1.0", last_commit)
        assert git_ops.branch_exists("core/1.0")

        # Verify branch is at correct commit
        core_branch = temp_git_repo.heads["core/1.0"]
        assert core_branch.commit.hexsha == version_commit.hexsha
