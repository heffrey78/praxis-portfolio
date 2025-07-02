from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from src.cli.main import app
from src.core.task_manager import TaskManager

runner = CliRunner()


@pytest.fixture()
def mock_container(temp_artifacts_dir):
    """Create a mock container with a real TaskManager."""
    container = MagicMock()
    container.get_task_manager.return_value = TaskManager(str(temp_artifacts_dir))
    return container


@pytest.fixture()
def task_with_content(mock_container):
    """Create a test task with some content."""
    manager = mock_container.get_task_manager()
    task_id = manager.create_task("test_pipeline", {"param1": "value1"})

    # Add some content
    task_dir = manager.get_task_dir(task_id)
    task_dir.mkdir(parents=True, exist_ok=True)
    test_file = task_dir / "test.txt"
    test_file.write_text("test content")

    return task_id


@pytest.fixture()
def mock_cli_context():
    """Mock the CLI context to avoid dependency issues."""
    with patch("src.cli.pipeline.DependencyContainer") as mock_dep:
        yield mock_dep


def test_export_interactive_mode(
    mock_container, task_with_content, tmp_path, monkeypatch, mock_cli_context
):
    """Test the export command in fully interactive mode."""
    export_path = tmp_path / "exported"
    export_path.mkdir(parents=True, exist_ok=True)
    mock_cli_context.return_value = mock_container

    # Mock questionary responses
    def mock_select(*args, **kwargs):
        print(f"Mock select called with args: {args}")
        return task_with_content

    def mock_path(*args, **kwargs):
        print(f"Mock path called with args: {args}")
        return str(export_path)

    monkeypatch.setattr(
        "questionary.select",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_select(*args, **kwargs)),
    )
    monkeypatch.setattr(
        "questionary.path",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_path(*args, **kwargs)),
    )

    with runner.isolated_filesystem():
        result = runner.invoke(app, ["pipeline", "export", "--zip"])
        print(f"\nCommand output:\n{result.output}")
        assert result.exit_code == 0

        # Verify export was successful - zip file should be in the export directory
        expected_path = export_path / f"{task_with_content}.zip"
        print(f"\nChecking for zip file at: {expected_path}")
        print(f"Export path contents: {list(export_path.iterdir())}")
        assert expected_path.exists()


def test_export_interactive_mode_no_zip(
    mock_container, task_with_content, tmp_path, monkeypatch, mock_cli_context
):
    """Test the export command choosing directory copy."""
    export_path = tmp_path / "exported"
    mock_cli_context.return_value = mock_container

    # Mock questionary responses
    def mock_select(*args, **kwargs):
        if "Create zip archive?" in str(args):
            return False
        return task_with_content

    def mock_path(*args, **kwargs):
        return str(export_path)

    monkeypatch.setattr(
        "questionary.select",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_select(*args, **kwargs)),
    )
    monkeypatch.setattr(
        "questionary.path",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_path(*args, **kwargs)),
    )

    with runner.isolated_filesystem():
        result = runner.invoke(app, ["pipeline", "export"])
        assert result.exit_code == 0

        # Verify export was successful - should be in a subdirectory with task ID
        expected_path = export_path / task_with_content
        assert expected_path.exists()
        assert expected_path.is_dir()
        assert (expected_path / "test.txt").exists()


def test_export_interactive_mode_cancel_compression(
    mock_container, task_with_content, tmp_path, monkeypatch, mock_cli_context
):
    """Test cancelling export at compression prompt."""
    export_path = tmp_path / "exported"
    mock_cli_context.return_value = mock_container

    # Mock questionary responses
    def mock_select(*args, **kwargs):
        if "Create zip archive?" in str(args):
            return None  # Simulate cancellation
        return task_with_content

    def mock_path(*args, **kwargs):
        return None  # Simulate cancellation

    monkeypatch.setattr(
        "questionary.select",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_select(*args, **kwargs)),
    )
    monkeypatch.setattr(
        "questionary.path",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_path(*args, **kwargs)),
    )

    with runner.isolated_filesystem():
        result = runner.invoke(app, ["pipeline", "export"])
        assert result.exit_code == 0
        assert "Export cancelled" in result.stdout


def test_export_interactive_mode_cancel_confirmation(
    mock_container, task_with_content, tmp_path, monkeypatch, mock_cli_context
):
    """Test cancelling export at final confirmation."""
    export_path = tmp_path / "exported"
    mock_cli_context.return_value = mock_container

    # Mock questionary responses
    def mock_select(*args, **kwargs):
        if "Create zip archive?" in str(args):
            return None  # Simulate cancellation
        return task_with_content

    def mock_path(*args, **kwargs):
        return None  # Simulate cancellation

    monkeypatch.setattr(
        "questionary.select",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_select(*args, **kwargs)),
    )
    monkeypatch.setattr(
        "questionary.path",
        lambda *args, **kwargs: MagicMock(ask=lambda: mock_path(*args, **kwargs)),
    )

    with runner.isolated_filesystem():
        result = runner.invoke(app, ["pipeline", "export"])
        assert result.exit_code == 0
        assert "Export cancelled" in result.stdout
