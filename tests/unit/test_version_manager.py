"""Tests for version manager module."""

import json

import pytest
import toml

from src.version_manager import ProjectType, VersionManager


class TestVersionManager:
    """Test cases for VersionManager class."""

    @pytest.fixture
    def version_manager(self, tmp_path):
        """Create VersionManager instance with temporary directory."""
        return VersionManager(str(tmp_path))

    def test_detect_rust_project(self, tmp_path):
        """Test detecting Rust project."""
        (tmp_path / "Cargo.toml").touch()
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.RUST

    def test_detect_typescript_project(self, tmp_path):
        """Test detecting TypeScript project."""
        (tmp_path / "package.json").touch()
        (tmp_path / "tsconfig.json").touch()
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.TYPESCRIPT

    def test_detect_javascript_project(self, tmp_path):
        """Test detecting JavaScript project."""
        (tmp_path / "package.json").touch()
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.JAVASCRIPT

    def test_detect_python_project_pyproject(self, tmp_path):
        """Test detecting Python project with pyproject.toml."""
        (tmp_path / "pyproject.toml").touch()
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.PYTHON

    def test_detect_python_project_setup(self, tmp_path):
        """Test detecting Python project with setup.py."""
        (tmp_path / "setup.py").touch()
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.PYTHON

    def test_detect_makefile_project(self, tmp_path):
        """Test detecting Makefile project."""
        (tmp_path / "Makefile").touch()
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.MAKEFILE

    def test_detect_unknown_project(self, tmp_path):
        """Test detecting unknown project type."""
        vm = VersionManager(str(tmp_path))
        assert vm.detect_project_type() == ProjectType.UNKNOWN

    def test_get_rust_version(self, tmp_path):
        """Test getting version from Rust project."""
        cargo_content = {"package": {"name": "test", "version": "1.2.3"}}
        cargo_path = tmp_path / "Cargo.toml"
        with open(cargo_path, "w") as f:
            toml.dump(cargo_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "1.2.3"

    def test_get_npm_version(self, tmp_path):
        """Test getting version from npm project."""
        package_content = {"name": "test", "version": "2.3.4"}
        package_path = tmp_path / "package.json"
        with open(package_path, "w") as f:
            json.dump(package_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "2.3.4"

    def test_get_python_version_pyproject(self, tmp_path):
        """Test getting version from pyproject.toml."""
        pyproject_content = {"project": {"version": "3.4.5"}}
        pyproject_path = tmp_path / "pyproject.toml"
        with open(pyproject_path, "w") as f:
            toml.dump(pyproject_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "3.4.5"

    def test_get_python_version_poetry(self, tmp_path):
        """Test getting version from Poetry project."""
        pyproject_content = {"tool": {"poetry": {"version": "3.4.5"}}}
        pyproject_path = tmp_path / "pyproject.toml"
        with open(pyproject_path, "w") as f:
            toml.dump(pyproject_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "3.4.5"

    def test_get_python_version_setup_py(self, tmp_path):
        """Test getting version from setup.py."""
        setup_content = """
from setuptools import setup

setup(
    name="test",
    version="4.5.6",
    packages=["test"],
)
"""
        setup_path = tmp_path / "setup.py"
        setup_path.write_text(setup_content)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "4.5.6"

    def test_get_python_version_init(self, tmp_path):
        """Test getting version from __init__.py."""
        init_content = '__version__ = "5.6.7"\n'
        init_path = tmp_path / "__init__.py"
        init_path.write_text(init_content)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "5.6.7"

    def test_get_makefile_version(self, tmp_path):
        """Test getting version from Makefile."""
        makefile_content = "VERSION = 6.7.8\n"
        makefile_path = tmp_path / "Makefile"
        makefile_path.write_text(makefile_content)

        vm = VersionManager(str(tmp_path))
        assert vm.get_current_version() == "6.7.8"

    def test_bump_version_patch(self, tmp_path):
        """Test bumping patch version."""
        package_content = {"name": "test", "version": "1.2.3"}
        package_path = tmp_path / "package.json"
        with open(package_path, "w") as f:
            json.dump(package_content, f)

        vm = VersionManager(str(tmp_path))
        success, message, new_version = vm.bump_version("patch")

        assert success is True
        assert "1.2.3 to 1.2.4" in message
        assert new_version == "1.2.4"

    def test_bump_version_minor(self, tmp_path):
        """Test bumping minor version."""
        package_content = {"name": "test", "version": "1.2.3"}
        package_path = tmp_path / "package.json"
        with open(package_path, "w") as f:
            json.dump(package_content, f)

        vm = VersionManager(str(tmp_path))
        success, message, new_version = vm.bump_version("minor")

        assert success is True
        assert "1.2.3 to 1.3.0" in message
        assert new_version == "1.3.0"

    def test_bump_version_major(self, tmp_path):
        """Test bumping major version."""
        package_content = {"name": "test", "version": "1.2.3"}
        package_path = tmp_path / "package.json"
        with open(package_path, "w") as f:
            json.dump(package_content, f)

        vm = VersionManager(str(tmp_path))
        success, message, new_version = vm.bump_version("major")

        assert success is True
        assert "1.2.3 to 2.0.0" in message
        assert new_version == "2.0.0"

    def test_bump_version_custom(self, tmp_path):
        """Test setting custom version."""
        package_content = {"name": "test", "version": "1.2.3"}
        package_path = tmp_path / "package.json"
        with open(package_path, "w") as f:
            json.dump(package_content, f)

        vm = VersionManager(str(tmp_path))
        success, message, new_version = vm.bump_version(new_version="3.0.0")

        assert success is True
        assert "1.2.3 to 3.0.0" in message
        assert new_version == "3.0.0"

    def test_update_rust_version(self, tmp_path):
        """Test updating Rust version."""
        cargo_content = {"package": {"name": "test", "version": "1.0.0"}}
        cargo_path = tmp_path / "Cargo.toml"
        with open(cargo_path, "w") as f:
            toml.dump(cargo_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm._update_rust_version("2.0.0") is True

        with open(cargo_path) as f:
            data = toml.load(f)
        assert data["package"]["version"] == "2.0.0"

    def test_update_npm_version(self, tmp_path):
        """Test updating npm version."""
        package_content = {"name": "test", "version": "1.0.0"}
        package_path = tmp_path / "package.json"
        with open(package_path, "w") as f:
            json.dump(package_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm._update_npm_version("2.0.0") is True

        with open(package_path) as f:
            data = json.load(f)
        assert data["version"] == "2.0.0"

    def test_update_python_version_pyproject(self, tmp_path):
        """Test updating Python version in pyproject.toml."""
        pyproject_content = {"project": {"version": "1.0.0"}}
        pyproject_path = tmp_path / "pyproject.toml"
        with open(pyproject_path, "w") as f:
            toml.dump(pyproject_content, f)

        vm = VersionManager(str(tmp_path))
        assert vm._update_python_version("1.0.0", "2.0.0") is True

        with open(pyproject_path) as f:
            data = toml.load(f)
        assert data["project"]["version"] == "2.0.0"

    def test_get_version_files_rust(self, tmp_path):
        """Test getting version files for Rust project."""
        (tmp_path / "Cargo.toml").touch()
        vm = VersionManager(str(tmp_path))
        files = vm.get_version_files()
        assert "Cargo.toml" in files

    def test_get_version_files_npm(self, tmp_path):
        """Test getting version files for npm project."""
        (tmp_path / "package.json").touch()
        vm = VersionManager(str(tmp_path))
        files = vm.get_version_files()
        assert "package.json" in files

    def test_get_version_files_python(self, tmp_path):
        """Test getting version files for Python project."""
        (tmp_path / "pyproject.toml").touch()
        (tmp_path / "setup.py").touch()
        init_path = tmp_path / "__init__.py"
        init_path.write_text('__version__ = "1.0.0"')

        vm = VersionManager(str(tmp_path))
        files = vm.get_version_files()
        assert "pyproject.toml" in files
        assert "setup.py" in files
        assert "./__init__.py" in files
