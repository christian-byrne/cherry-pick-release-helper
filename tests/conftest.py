"""Pytest configuration and fixtures."""

import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from git import Repo


@pytest.fixture
def temp_git_repo() -> Generator[Repo, None, None]:
    """Create a temporary git repository for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        repo = Repo.init(tmpdir)

        # Configure git user
        repo.config_writer().set_value("user", "name", "Test User").release()
        repo.config_writer().set_value("user", "email", "test@example.com").release()

        # Create initial commit
        readme_path = Path(tmpdir) / "README.md"
        readme_path.write_text("# Test Repository\n")
        repo.index.add(["README.md"])
        repo.index.commit("Initial commit")

        # Create main branch
        repo.create_head("main")

        yield repo


@pytest.fixture
def mock_github_token(monkeypatch) -> None:
    """Mock GitHub token for testing."""
    monkeypatch.setenv("GITHUB_TOKEN", "test-token-12345")


@pytest.fixture
def sample_package_json() -> dict:
    """Sample package.json content."""
    return {
        "name": "test-package",
        "version": "1.0.0",
        "description": "Test package",
        "main": "index.js",
        "scripts": {
            "test": "jest",
            "test:unit": "jest --testPathPattern=unit",
            "test:component": "jest --testPathPattern=component",
        },
        "dependencies": {
            "express": "^4.18.0",
        },
        "devDependencies": {
            "jest": "^29.0.0",
        },
    }


@pytest.fixture
def sample_cargo_toml() -> dict:
    """Sample Cargo.toml content."""
    return {
        "package": {
            "name": "test-crate",
            "version": "0.1.0",
            "edition": "2021",
        },
        "dependencies": {
            "serde": "1.0",
        },
    }


@pytest.fixture
def sample_pyproject_toml() -> dict:
    """Sample pyproject.toml content."""
    return {
        "project": {
            "name": "test-project",
            "version": "2.3.4",
            "description": "Test Python project",
        },
        "dependencies": [
            "requests>=2.28.0",
            "click>=8.0.0",
        ],
    }
