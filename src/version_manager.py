"""Version detection and management module."""

import json
import re
from enum import Enum
from pathlib import Path
from typing import Optional

import semver
import toml


class ProjectType(Enum):
    """Supported project types."""

    PYTHON = "python"
    RUST = "rust"
    TYPESCRIPT = "typescript"
    JAVASCRIPT = "javascript"
    MAKEFILE = "makefile"
    UNKNOWN = "unknown"


class VersionManager:
    """Manages version detection and bumping across different project types."""

    def __init__(self, project_path: str = ".") -> None:
        """Initialize VersionManager with project path."""
        self.project_path = Path(project_path)

    def detect_project_type(self) -> ProjectType:
        """Detect the project type based on files present."""
        if (self.project_path / "Cargo.toml").exists():
            return ProjectType.RUST
        elif (self.project_path / "package.json").exists():
            if (self.project_path / "tsconfig.json").exists():
                return ProjectType.TYPESCRIPT
            return ProjectType.JAVASCRIPT
        elif (
            (self.project_path / "pyproject.toml").exists()
            or (self.project_path / "setup.py").exists()
            or (self.project_path / "__init__.py").exists()
        ):
            return ProjectType.PYTHON
        elif (self.project_path / "Makefile").exists():
            return ProjectType.MAKEFILE
        return ProjectType.UNKNOWN

    def get_current_version(self) -> Optional[str]:
        """Get the current version based on project type."""
        project_type = self.detect_project_type()

        if project_type == ProjectType.RUST:
            return self._get_rust_version()
        elif project_type in [ProjectType.TYPESCRIPT, ProjectType.JAVASCRIPT]:
            return self._get_npm_version()
        elif project_type == ProjectType.PYTHON:
            return self._get_python_version()
        elif project_type == ProjectType.MAKEFILE:
            return self._get_makefile_version()
        return None

    def _get_rust_version(self) -> Optional[str]:
        """Get version from Cargo.toml."""
        cargo_path = self.project_path / "Cargo.toml"
        if not cargo_path.exists():
            return None

        try:
            data = toml.load(cargo_path)
            version = data.get("package", {}).get("version")
            return str(version) if version else None
        except Exception:
            return None

    def _get_npm_version(self) -> Optional[str]:
        """Get version from package.json."""
        package_path = self.project_path / "package.json"
        if not package_path.exists():
            return None

        try:
            with open(package_path) as f:
                data = json.load(f)
            version = data.get("version")
            return str(version) if version else None
        except Exception:
            return None

    def _get_python_version(self) -> Optional[str]:
        """Get version from Python project files."""
        pyproject_path = self.project_path / "pyproject.toml"
        if pyproject_path.exists():
            try:
                data = toml.load(pyproject_path)
                version = data.get("project", {}).get("version") or data.get(
                    "tool", {}
                ).get("poetry", {}).get("version")
                return str(version) if version else None
            except Exception:
                pass

        setup_py_path = self.project_path / "setup.py"
        if setup_py_path.exists():
            try:
                content = setup_py_path.read_text()
                version_match = re.search(r'version\s*=\s*["\']([^"\']+)["\']', content)
                if version_match:
                    return version_match.group(1)
            except Exception:
                pass

        # Check root directory first
        init_path = self.project_path / "__init__.py"
        if init_path.exists():
            try:
                content = init_path.read_text()
                version_match = re.search(
                    r'__version__\s*=\s*["\']([^"\']+)["\']', content
                )
                if version_match:
                    return version_match.group(1)
            except Exception:
                pass

        # Check other common directories
        for src_dir in ["src", "lib", self.project_path.name]:
            init_path = self.project_path / src_dir / "__init__.py"
            if init_path.exists():
                try:
                    content = init_path.read_text()
                    version_match = re.search(
                        r'__version__\s*=\s*["\']([^"\']+)["\']', content
                    )
                    if version_match:
                        return version_match.group(1)
                except Exception:
                    pass

        return None

    def _get_makefile_version(self) -> Optional[str]:
        """Get version from Makefile."""
        makefile_path = self.project_path / "Makefile"
        if not makefile_path.exists():
            return None

        try:
            content = makefile_path.read_text()
            version_match = re.search(r"VERSION\s*[:\?]?=\s*([^\s]+)", content)
            if version_match:
                return version_match.group(1)
        except Exception:
            pass

        return None

    def bump_version(
        self, bump_type: str = "patch", new_version: Optional[str] = None
    ) -> tuple[bool, str, Optional[str]]:
        """Bump the version based on project type."""
        current_version = self.get_current_version()
        if not current_version:
            return False, "Could not detect current version", None

        if new_version:
            next_version = new_version
        else:
            try:
                version_info = semver.VersionInfo.parse(current_version)
                if bump_type == "major":
                    version_info = version_info.bump_major()
                elif bump_type == "minor":
                    version_info = version_info.bump_minor()
                else:
                    version_info = version_info.bump_patch()
                next_version = str(version_info)
            except Exception:
                return False, f"Invalid version format: {current_version}", None

        project_type = self.detect_project_type()
        success = False

        if project_type == ProjectType.RUST:
            success = self._update_rust_version(next_version)
        elif project_type in [ProjectType.TYPESCRIPT, ProjectType.JAVASCRIPT]:
            success = self._update_npm_version(next_version)
        elif project_type == ProjectType.PYTHON:
            success = self._update_python_version(current_version, next_version)
        elif project_type == ProjectType.MAKEFILE:
            success = self._update_makefile_version(current_version, next_version)

        if success:
            return (
                True,
                f"Version bumped from {current_version} to {next_version}",
                next_version,
            )
        else:
            return False, "Failed to update version", None

    def _update_rust_version(self, new_version: str) -> bool:
        """Update version in Cargo.toml."""
        cargo_path = self.project_path / "Cargo.toml"
        try:
            data = toml.load(cargo_path)
            if "package" in data:
                data["package"]["version"] = new_version
                with open(cargo_path, "w") as f:
                    toml.dump(data, f)
                return True
        except Exception:
            pass
        return False

    def _update_npm_version(self, new_version: str) -> bool:
        """Update version in package.json."""
        package_path = self.project_path / "package.json"
        try:
            with open(package_path) as f:
                data = json.load(f)
            data["version"] = new_version
            with open(package_path, "w") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception:
            pass
        return False

    def _update_python_version(self, old_version: str, new_version: str) -> bool:
        """Update version in Python project files."""
        updated = False

        pyproject_path = self.project_path / "pyproject.toml"
        if pyproject_path.exists():
            try:
                data = toml.load(pyproject_path)
                if "project" in data and "version" in data["project"]:
                    data["project"]["version"] = new_version
                    updated = True
                elif "tool" in data and "poetry" in data["tool"]:
                    if "version" in data["tool"]["poetry"]:
                        data["tool"]["poetry"]["version"] = new_version
                        updated = True

                if updated:
                    with open(pyproject_path, "w") as f:
                        toml.dump(data, f)
            except Exception:
                pass

        setup_py_path = self.project_path / "setup.py"
        if setup_py_path.exists() and not updated:
            try:
                content = setup_py_path.read_text()
                new_content = re.sub(
                    r'version\s*=\s*["\'][^"\']+["\']',
                    f'version="{new_version}"',
                    content,
                )
                setup_py_path.write_text(new_content)
                updated = True
            except Exception:
                pass

        init_paths = []
        init_path = self.project_path / "__init__.py"
        if init_path.exists():
            init_paths.append(init_path)
        for src_dir in ["src", "lib", self.project_path.name]:
            init_path = self.project_path / src_dir / "__init__.py"
            if init_path.exists():
                init_paths.append(init_path)

        for init_path in init_paths:
            try:
                content = init_path.read_text()
                if (
                    f'__version__ = "{old_version}"' in content
                    or f"__version__ = '{old_version}'" in content
                ):
                    new_content = content.replace(
                        f'__version__ = "{old_version}"',
                        f'__version__ = "{new_version}"',
                    ).replace(
                        f"__version__ = '{old_version}'",
                        f'__version__ = "{new_version}"',
                    )
                    init_path.write_text(new_content)
                    updated = True
            except Exception:
                pass

        return updated

    def _update_makefile_version(self, old_version: str, new_version: str) -> bool:
        """Update version in Makefile."""
        makefile_path = self.project_path / "Makefile"
        try:
            content = makefile_path.read_text()
            new_content = re.sub(
                r"VERSION\s*[:\?]?=\s*" + re.escape(old_version),
                f"VERSION = {new_version}",
                content,
            )
            makefile_path.write_text(new_content)
            return True
        except Exception:
            pass
        return False

    def get_version_files(self) -> dict[str, str]:
        """Get all files that contain version information."""
        files = {}
        project_type = self.detect_project_type()

        if project_type == ProjectType.RUST:
            cargo_path = self.project_path / "Cargo.toml"
            if cargo_path.exists():
                files["Cargo.toml"] = str(cargo_path)

        elif project_type in [ProjectType.TYPESCRIPT, ProjectType.JAVASCRIPT]:
            package_path = self.project_path / "package.json"
            if package_path.exists():
                files["package.json"] = str(package_path)

        elif project_type == ProjectType.PYTHON:
            pyproject_path = self.project_path / "pyproject.toml"
            if pyproject_path.exists():
                files["pyproject.toml"] = str(pyproject_path)

            setup_py_path = self.project_path / "setup.py"
            if setup_py_path.exists():
                files["setup.py"] = str(setup_py_path)

            for src_dir in [".", "src", "lib", self.project_path.name]:
                init_path = self.project_path / src_dir / "__init__.py"
                if init_path.exists():
                    try:
                        content = init_path.read_text()
                        if "__version__" in content:
                            files[f"{src_dir}/__init__.py"] = str(init_path)
                    except Exception:
                        pass

        elif project_type == ProjectType.MAKEFILE:
            makefile_path = self.project_path / "Makefile"
            if makefile_path.exists():
                files["Makefile"] = str(makefile_path)

        return files
