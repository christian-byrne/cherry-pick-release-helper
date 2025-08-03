"""Tests for TUI module."""

import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest
from textual.widgets import DataTable, Static

from src.git_ops import CommitInfo, GitOperations
from src.tui import BranchInputModal, CherryPickApp, VersionBumpModal


class TestCherryPickApp:
    """Test cases for CherryPickApp."""

    @pytest.fixture
    def mock_git_ops(self):
        """Create mock GitOperations."""
        mock = Mock(spec=GitOperations)
        mock.get_current_branch.return_value = "main"
        mock.get_commits_between.return_value = []
        mock.branch_exists.return_value = True
        return mock

    @pytest.fixture
    def app(self, mock_git_ops):
        """Create CherryPickApp instance."""
        with patch("src.tui.GitOperations", return_value=mock_git_ops):
            app = CherryPickApp()
            app.git_ops = mock_git_ops
            return app

    @pytest.mark.asyncio
    async def test_on_mount_does_not_block(self, app):
        """Test that on_mount completes without blocking."""
        # Mock the UI components
        mock_table = Mock(spec=DataTable)
        app.query_one = Mock(return_value=mock_table)
        app.call_after_refresh = Mock()

        # Call on_mount
        await app.on_mount()

        # Verify it sets up the table
        mock_table.add_columns.assert_called_once()
        assert mock_table.cursor_type == "row"

        # Verify it schedules initialization
        app.call_after_refresh.assert_called_once()

    def test_start_initialization_runs_worker(self, app):
        """Test that start_initialization runs the worker."""
        app.run_worker = Mock()

        app.start_initialization()

        app.run_worker.assert_called_once_with(app.initialize_repository)

    def test_update_status_handles_missing_element(self, app):
        """Test that update_status handles missing status bar gracefully."""
        # Make query_one raise an exception
        app.query_one = Mock(side_effect=Exception("Element not found"))

        # Should not raise exception
        app.update_status("Test message")

    def test_update_status_updates_element(self, app):
        """Test that update_status updates the status bar when it exists."""
        mock_status_bar = Mock(spec=Static)
        app.query_one = Mock(return_value=mock_status_bar)

        app.update_status("Test message")

        app.query_one.assert_called_once_with("#status-bar", Static)
        mock_status_bar.update.assert_called_once_with("Test message")


class TestBranchInputModal:
    """Test cases for BranchInputModal."""

    def test_initialization(self):
        """Test modal initialization."""
        modal = BranchInputModal("Test prompt", "default-branch")
        
        assert modal.prompt == "Test prompt"
        assert modal.default == "default-branch"
        assert modal.result is None

    @pytest.mark.asyncio
    async def test_on_button_pressed_ok(self):
        """Test OK button press."""
        modal = BranchInputModal("Test prompt", "default")
        
        # Mock UI elements
        mock_input = Mock()
        mock_input.value = "new-branch"
        modal.query_one = Mock(return_value=mock_input)
        modal.dismiss = AsyncMock()

        # Create mock button event
        mock_button = Mock()
        mock_button.id = "ok"
        mock_event = Mock()
        mock_event.button = mock_button

        # Press OK button
        modal.on_button_pressed(mock_event)
        await asyncio.sleep(0)  # Let async operations complete

        assert modal.result == "new-branch"
        modal.dismiss.assert_called_once_with("new-branch")

    @pytest.mark.asyncio
    async def test_on_button_pressed_cancel(self):
        """Test Cancel button press."""
        modal = BranchInputModal("Test prompt", "default")
        modal.dismiss = AsyncMock()

        # Create mock button event
        mock_button = Mock()
        mock_button.id = "cancel"
        mock_event = Mock()
        mock_event.button = mock_button

        # Press Cancel button
        modal.on_button_pressed(mock_event)
        await asyncio.sleep(0)  # Let async operations complete

        modal.dismiss.assert_called_once_with(None)


class TestVersionBumpModal:
    """Test cases for VersionBumpModal."""

    def test_initialization(self):
        """Test modal initialization."""
        modal = VersionBumpModal("1.2.3")
        
        assert modal.current_version == "1.2.3"
        assert modal.result is None

    @pytest.mark.asyncio
    async def test_custom_version_input(self):
        """Test custom version input."""
        modal = VersionBumpModal("1.2.3")
        
        # Mock UI elements
        mock_input = Mock()
        mock_input.value = "2.0.0"
        modal.query_one = Mock(return_value=mock_input)
        modal.dismiss = AsyncMock()

        # Create mock button event
        mock_button = Mock()
        mock_button.id = "ok"
        mock_event = Mock()
        mock_event.button = mock_button

        # Press OK with custom version
        modal.on_button_pressed(mock_event)
        await asyncio.sleep(0)

        assert modal.result == ("custom", "2.0.0")
        modal.dismiss.assert_called_once_with(("custom", "2.0.0"))

    @pytest.mark.asyncio
    async def test_bump_type_selection(self):
        """Test bump type selection."""
        modal = VersionBumpModal("1.2.3")
        
        # Mock UI elements
        mock_input = Mock()
        mock_input.value = ""  # No custom version
        mock_radio_button = Mock()
        mock_radio_button.id = "minor"
        mock_radio_set = Mock()
        mock_radio_set.pressed_button = mock_radio_button
        
        def query_one_side_effect(selector, widget_type):
            if selector == "#custom-version":
                return mock_input
            elif selector == "#bump-type":
                return mock_radio_set
            return Mock()
        
        modal.query_one = Mock(side_effect=query_one_side_effect)
        modal.dismiss = AsyncMock()

        # Create mock button event
        mock_button = Mock()
        mock_button.id = "ok"
        mock_event = Mock()
        mock_event.button = mock_button

        # Press OK with radio selection
        modal.on_button_pressed(mock_event)
        await asyncio.sleep(0)

        assert modal.result == ("minor", None)
        modal.dismiss.assert_called_once_with(("minor", None))