"""Tests for the pipeline resume CLI command."""

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from src.cli.pipeline import (
    app,
    validate_json,
    validate_resume_data,
)
from src.models.checkpoint import PipelineCheckpoint

runner = CliRunner()


def test_validate_json():
    """Test JSON validation function."""
    # Valid JSON
    assert validate_json('{"key": "value"}') is True

    # Invalid JSON
    result = validate_json("{invalid}")
    assert isinstance(result, str)
    assert "Invalid JSON" in result


def test_validate_resume_data():
    """Test resume data validation."""
    # Valid data matching schema
    data = {"step1": {"answer": "test"}}
    schemas = {"step1": {"answer": {"type": "string", "required": True}}}

    # Should not raise
    validate_resume_data(data, schemas)

    # Missing required step
    with pytest.raises(ValueError, match="Missing resume data for step"):
        validate_resume_data({}, schemas)

    # Missing required field
    data = {"step1": {}}
    with pytest.raises(ValueError, match="Missing required field"):
        validate_resume_data(data, schemas)


@patch("src.cli.pipeline.asyncio.run")
def test_resume_command_no_checkpoint(mock_asyncio_run):
    """Test resume command when no checkpoint is found."""
    # Mock checkpoint manager to return None
    mock_asyncio_run.side_effect = [None]  # No checkpoint found

    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        container = MagicMock()
        checkpoint_manager = MagicMock()
        container.get_checkpoint_manager.return_value = checkpoint_manager
        mock_container_cls.return_value = container

        result = runner.invoke(app, ["resume", "test-task-id"])
        assert result.exit_code == 1
        assert "No checkpoint found" in result.stdout


@patch("src.cli.pipeline.asyncio.run")
def test_resume_command_info_only(mock_asyncio_run):
    """Test resume command with --info flag."""
    # Create mock checkpoint
    checkpoint = PipelineCheckpoint(
        checkpoint_id="test-checkpoint",
        task_id="test-task",
        pipeline_id="test-pipeline",
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=168),
        suspended_at_steps=["step1"],
        suspend_data={
            "step1": {
                "message": "Please provide input",
                "resume_schema": {"answer": {"type": "string"}},
            }
        },
        suspend_reasons={"step1": "User input required"},
        dag_state_path="/path/to/dag_state.json",
        context_path="/path/to/context.json",
    )

    mock_asyncio_run.side_effect = [checkpoint]

    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        container = MagicMock()
        checkpoint_manager = MagicMock()
        container.get_checkpoint_manager.return_value = checkpoint_manager
        mock_container_cls.return_value = container

        result = runner.invoke(app, ["resume", "test-task-id", "--info"])
        assert result.exit_code == 0
        assert "Checkpoint Information" in result.stdout
        assert "test-checkpoint" in result.stdout
        assert "Suspended Steps" in result.stdout


@patch("src.cli.pipeline.asyncio.run")
def test_resume_command_with_data_file(mock_asyncio_run):
    """Test resume command with data file."""
    # Create mock checkpoint
    checkpoint = PipelineCheckpoint(
        checkpoint_id="test-checkpoint",
        task_id="test-task",
        pipeline_id="test-pipeline",
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=168),
        suspended_at_steps=["step1"],
        suspend_data={
            "step1": {
                "message": "Please provide input",
                "resume_schema": {"answer": {"type": "string"}},
            }
        },
        suspend_reasons={"step1": "User input required"},
        dag_state_path="/path/to/dag_state.json",
        context_path="/path/to/context.json",
    )

    # Create temp data file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump({"step1": {"answer": "test answer"}}, f)
        data_file = f.name

    try:
        mock_asyncio_run.side_effect = [checkpoint, True]  # checkpoint, resume success

        with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
            container = MagicMock()
            checkpoint_manager = MagicMock()
            container.get_checkpoint_manager.return_value = checkpoint_manager
            mock_container_cls.return_value = container

            # Mock get_resume_data to avoid file system operations
            with patch("src.cli.pipeline.get_resume_data") as mock_get_resume_data:
                mock_get_resume_data.return_value = {"step1": {"answer": "test answer"}}

                result = runner.invoke(
                    app, ["resume", "test-task-id", "--data", data_file]
                )
                assert result.exit_code == 0

                # Verify get_resume_data was called with correct arguments
                mock_get_resume_data.assert_called_once()
                args = mock_get_resume_data.call_args[0]
                assert args[0] == checkpoint
                assert str(args[1]) == data_file
                assert args[2] is True  # interactive flag
    finally:
        Path(data_file).unlink()


@patch("src.cli.pipeline.asyncio.run")
def test_resume_command_stdin_json(mock_asyncio_run):
    """Test resume command with JSON from stdin."""
    # Create mock checkpoint
    checkpoint = PipelineCheckpoint(
        checkpoint_id="test-checkpoint",
        task_id="test-task",
        pipeline_id="test-pipeline",
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=168),
        suspended_at_steps=["step1"],
        suspend_data={
            "step1": {
                "message": "What is your name?",
                "resume_schema": {"answer": {"type": "string"}},
            }
        },
        suspend_reasons={"step1": "User input required"},
        dag_state_path="/path/to/dag_state.json",
        context_path="/path/to/context.json",
    )

    # JSON data to pass via stdin
    stdin_data = json.dumps({"step1": {"answer": "John Doe"}})

    mock_asyncio_run.side_effect = [checkpoint, True]  # checkpoint, resume success

    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        container = MagicMock()
        checkpoint_manager = MagicMock()
        container.get_checkpoint_manager.return_value = checkpoint_manager
        mock_container_cls.return_value = container

        # Use --no-interactive flag and provide JSON via stdin
        result = runner.invoke(
            app, ["resume", "test-task-id", "--no-interactive"], input=stdin_data
        )
        assert result.exit_code == 0


@patch("src.cli.pipeline.asyncio.run")
def test_resume_command_already_resuming(mock_asyncio_run):
    """Test resume command when pipeline is already resuming."""
    # Create mock checkpoint
    checkpoint = PipelineCheckpoint(
        checkpoint_id="test-checkpoint",
        task_id="test-task",
        pipeline_id="test-pipeline",
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=168),
        suspended_at_steps=["step1"],
        suspend_data={"step1": {"message": "Please provide input"}},
        suspend_reasons={"step1": "User input required"},
        dag_state_path="/path/to/dag_state.json",
        context_path="/path/to/context.json",
    )

    # Mock resume to return False (already resuming)
    mock_asyncio_run.side_effect = [checkpoint, False]

    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        container = MagicMock()
        checkpoint_manager = MagicMock()
        container.get_checkpoint_manager.return_value = checkpoint_manager
        mock_container_cls.return_value = container

        result = runner.invoke(app, ["resume", "test-task-id", "--no-interactive"])
        assert result.exit_code == 1
