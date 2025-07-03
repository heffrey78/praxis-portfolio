"""Tests for the CLI functionality."""

from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from src.cli.pipeline import app as pipeline_app
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import ParamDefinition, PipelineDefinition, StepConfig

runner = CliRunner()


@pytest.fixture()
def mock_container():
    """Create a mock container with test pipeline."""
    container = MagicMock(spec=DependencyContainer)

    # Create test pipeline definition
    test_pipeline = PipelineDefinition(
        id="test_pipeline",
        name="Basic Test Pipeline",
        description="Test pipeline",
        params=[
            ParamDefinition(
                name="input_url", required=True, description="Input URL", type="string"
            )
        ],
        steps=[StepConfig(name="test_step", plugin="test_plugin", depends_on=[])],
    )

    # Mock pipeline registry
    registry = MagicMock()
    registry.get.side_effect = (
        lambda name: test_pipeline if name == "test_pipeline" else None
    )
    registry.get_all.return_value = {"test_pipeline": test_pipeline}
    container.get_pipeline_registry.return_value = registry

    # Mock orchestrator with async run_pipeline
    orchestrator = MagicMock()

    async def mock_run_pipeline(*args, **kwargs):
        return None

    orchestrator.run_pipeline = mock_run_pipeline
    container.get_orchestrator.return_value = orchestrator

    # Mock task manager
    task_manager = MagicMock()
    task_manager.create_task.return_value = "test_task_123"
    container.get_task_manager.return_value = task_manager

    # Mock artifact manager
    artifact_manager = MagicMock()
    container.get_artifact_manager.return_value = artifact_manager

    return container


def test_cli_pipeline_command(mock_container):
    """Test basic pipeline command with parameters."""
    with (
        patch("src.cli.pipeline.DependencyContainer", return_value=mock_container),
        patch("src.cli.pipeline.PipelineExecutor") as mock_executor_class,
    ):
        # Mock the executor instance
        mock_executor = MagicMock()
        mock_executor.execute.return_value = (True, "")
        mock_executor_class.return_value = mock_executor

        result = runner.invoke(
            pipeline_app,
            [
                "run",
                "test_pipeline",
                "--param",
                "input_url=https://example.com",
                "--no-interactive",  # Ensure we don't enter interactive mode
            ],
        )
        assert result.exit_code == 0
        assert "Pipeline completed successfully!" in result.stdout


def test_cli_pipeline_help():
    """Test pipeline help command."""
    result = runner.invoke(pipeline_app, ["--help"])
    assert result.exit_code == 0
    assert "Pipeline management commands" in result.stdout


def test_cli_invalid_pipeline(mock_container):
    """Test error handling for invalid pipeline."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(
            pipeline_app, ["run", "nonexistent_pipeline", "--no-interactive"]
        )
        assert result.exit_code == 1
        assert "Error: Pipeline 'nonexistent_pipeline' not found" in result.stdout


def test_pipeline_list(mock_container):
    """Test listing available pipelines."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, ["list"])
        assert result.exit_code == 0
        assert "Name" in result.stdout
        assert "Description" in result.stdout
        assert "Required Parameters" in result.stdout
        assert "test_pipeline" in result.stdout


def test_pipeline_show(mock_container):
    """Test showing pipeline details."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, ["show", "test_pipeline"])
        assert result.exit_code == 0
        assert "Parameters:" in result.stdout
        assert "Steps:" in result.stdout


def test_pipeline_run_missing_params(mock_container):
    """Test running pipeline with missing parameters."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(
            pipeline_app, ["run", "test_pipeline", "--no-interactive"]
        )
        assert result.exit_code == 1
        assert "Error: Missing required parameters:" in result.stdout
        assert "input_url: Input URL" in result.stdout


def test_pipeline_run_invalid_param_format(mock_container):
    """Test running pipeline with invalid parameter format."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(
            pipeline_app, ["run", "test_pipeline", "--param", "invalid"]
        )
        assert result.exit_code == 1
        assert "Invalid parameter format" in result.stdout


def test_pipeline_run_quiet_mode(mock_container):
    """Test running pipeline in quiet mode."""
    with (
        patch("src.cli.pipeline.DependencyContainer", return_value=mock_container),
        patch("src.cli.pipeline.PipelineExecutor") as mock_executor_class,
    ):
        # Mock the executor instance
        mock_executor = MagicMock()
        mock_executor.execute.return_value = (True, "")
        mock_executor_class.return_value = mock_executor

        result = runner.invoke(
            pipeline_app,
            [
                "run",
                "test_pipeline",
                "--quiet",
                "--param",
                "input_url=https://example.com",
            ],
        )
        assert result.exit_code == 0
        assert "⚡" not in result.stdout


def test_pipeline_progress_reporting(mock_container):
    """Test that progress reporting works during pipeline execution."""
    with (
        patch("src.cli.pipeline.DependencyContainer", return_value=mock_container),
        patch("src.cli.pipeline.PipelineExecutor") as mock_executor_class,
    ):
        # Mock the executor instance
        mock_executor = MagicMock()
        mock_executor.execute.return_value = (True, "")
        mock_executor_class.return_value = mock_executor

        result = runner.invoke(
            pipeline_app,
            [
                "run",
                "test_pipeline",
                "--param",
                "input_url=https://example.com",
                "--no-interactive",
            ],
        )
        assert result.exit_code == 0
        assert "Pipeline completed successfully!" in result.stdout


def test_pipeline_progress_with_failure(mock_container):
    """Test that progress reporting works when a step fails."""
    with (
        patch("src.cli.pipeline.DependencyContainer", return_value=mock_container),
        patch("src.cli.pipeline.PipelineExecutor") as mock_executor_class,
    ):
        # Mock the executor instance to fail
        mock_executor = MagicMock()
        mock_executor.execute.return_value = (False, "Test failure")
        mock_executor_class.return_value = mock_executor

        result = runner.invoke(
            pipeline_app,
            [
                "run",
                "test_pipeline",
                "--param",
                "input_url=https://example.com",
                "--no-interactive",
            ],
        )
        assert result.exit_code == 1
        assert "Error:" in result.stdout
        assert "Test failure" in result.stdout


@pytest.fixture()
def temp_artifacts_dir(tmp_path):
    """Create a temporary artifacts directory."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir


@pytest.fixture()
def container(temp_artifacts_dir):
    """Create a container with temporary artifacts directory."""
    print(f"[debug] Creating container with artifacts dir: {temp_artifacts_dir}")
    container = DependencyContainer({"artifacts_dir": str(temp_artifacts_dir)})

    # Verify artifact manager is configured correctly
    artifact_manager = container.get_artifact_manager()
    print(f"[debug] Artifact manager base dir: {artifact_manager.base_dir}")
    assert str(artifact_manager.base_dir) == str(temp_artifacts_dir)

    return container


def test_run_pipeline_container_error():
    """Test error handling when container initialization fails."""
    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        mock_container_cls.side_effect = Exception("Failed to initialize container")
        result = runner.invoke(
            pipeline_app,
            ["run", "test_pipeline", "--param", "input_url=https://example.com"],
        )
        assert result.exit_code == 1
        assert "Error: Failed to initialize container" in result.stdout
