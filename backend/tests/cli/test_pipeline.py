"""Tests for the pipeline CLI commands."""

from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from src.cli.pipeline import (
    RunConfig,
    app,
    get_pipeline,
    parse_parameters,
    validate_parameters,
)
from src.core.pipeline_definition import ParamDefinition, PipelineDefinition, StepConfig

runner = CliRunner()


@pytest.fixture()
def mock_container():
    """Create a mock container with all required services."""
    container = MagicMock()

    # Mock orchestrator
    orchestrator = MagicMock()
    test_pipeline = PipelineDefinition(
        id="test_pipeline",
        name="Web Content",
        description="Basic pipeline for downloading web content",
        params=[
            ParamDefinition(
                name="input_url", type="string", description="Input URL", required=True
            )
        ],
        steps=[StepConfig(name="download", plugin="web_scrape", depends_on=[])],
    )

    # Mock pipeline definitions and to_dict
    test_pipeline.to_dict = lambda: {
        "id": "test_pipeline",
        "name": "Web Content",
        "description": "Basic pipeline for downloading web content",
        "params": [
            {
                "name": "input_url",
                "type": "string",
                "description": "Input URL",
                "required": True,
            }
        ],
        "steps": [{"name": "download", "plugin": "web_scrape", "depends_on": []}],
    }

    # Mock pipeline registry
    registry = MagicMock()
    registry.get.side_effect = (
        lambda name: test_pipeline if name == "test_pipeline" else None
    )
    registry.get_all.return_value = {"test_pipeline": test_pipeline}
    container.get_pipeline_registry.return_value = registry

    # Mock orchestrator
    async def mock_run_pipeline(pipeline_id, context):
        return None

    orchestrator.run_pipeline = mock_run_pipeline
    container.get_orchestrator.return_value = orchestrator

    # Mock task manager
    task_manager = MagicMock()
    task_manager.create_task.return_value = "test_task_123"
    task_manager.get_task_dir.return_value = "/tmp/artifacts/test_task_123"
    container.get_task_manager.return_value = task_manager

    # Mock artifact manager
    artifact_manager = MagicMock()
    artifact_manager.get_task_dir.return_value = "/tmp/artifacts/test_task_123"
    container.get_artifact_manager.return_value = artifact_manager

    # Mock step registry
    step_registry = MagicMock()
    container.get_step_registry.return_value = step_registry

    # Mock type registry for the new dependency injection pattern
    type_registry = MagicMock()
    container.get_type_registry = MagicMock(return_value=type_registry)

    return container


@pytest.fixture(autouse=True)
def mock_dependency_container(mock_container):
    """Automatically patch DependencyContainer for all tests."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        yield mock_container


def test_list_pipelines_text():
    """Test listing pipelines in text format."""
    result = runner.invoke(app, ["list"])
    assert result.exit_code == 0
    assert "Name" in result.stdout
    assert "Description" in result.stdout
    assert (
        "Required" in result.stdout
    )  # Changed from "Required Parameters" to just "Required"
    assert "Parameters" in result.stdout
    assert "test_pipeline" in result.stdout


def test_list_pipelines_json():
    """Test listing pipelines in JSON format."""
    result = runner.invoke(app, ["list", "--format", "json"])
    assert result.exit_code == 0
    # Modified to account for the structure rather than exact string matching
    # Since the output contains ANSI color codes, check for structure-related elements
    assert "test_pipeline" in result.stdout  # Pipeline ID
    assert "id" in result.stdout
    assert "description" in result.stdout
    assert "params" in result.stdout


def test_list_pipelines_invalid_format():
    """Test error handling for invalid format."""
    result = runner.invoke(app, ["list", "--format", "invalid"])
    assert result.exit_code == 1
    # Modified to handle ANSI color codes in output
    assert "Format must be either" in result.stdout
    assert "text" in result.stdout
    assert "json" in result.stdout


def test_show_pipeline_text():
    """Test showing pipeline details in text format."""
    result = runner.invoke(app, ["show", "test_pipeline"])
    assert result.exit_code == 0
    assert "Parameters:" in result.stdout
    assert "Steps:" in result.stdout


def test_show_pipeline_json():
    """Test showing pipeline details in JSON format."""
    result = runner.invoke(app, ["show", "test_pipeline", "--format", "json"])
    assert result.exit_code == 0
    # Modified to account for the structure rather than exact string matching
    # Since the output contains ANSI color codes, check for structure-related elements
    assert "id" in result.stdout
    assert "test_pipeline" in result.stdout  # The ID value
    assert "steps" in result.stdout
    assert "params" in result.stdout


def test_show_pipeline_not_found():
    """Test error handling for non-existent pipeline."""
    result = runner.invoke(app, ["show", "nonexistent"])
    assert result.exit_code == 1
    # Modified to handle ANSI color codes in the output
    assert "Pipeline" in result.stdout
    assert "nonexistent" in result.stdout
    assert "not found" in result.stdout


def test_run_pipeline_missing_params():
    """Test error handling for missing required parameters."""
    result = runner.invoke(app, ["run", "test_pipeline", "--no-interactive"])
    assert result.exit_code == 1
    # Modified to handle ANSI color codes in output
    assert "Missing required parameters:" in result.stdout
    assert "input_url: Input URL" in result.stdout


def test_run_pipeline_invalid_param_format():
    """Test error handling for invalid parameter format."""
    result = runner.invoke(app, ["run", "test_pipeline", "--param", "invalid"])
    assert result.exit_code == 1
    assert "Error: Invalid parameter format" in result.stdout


@patch("src.cli.pipeline.PipelineExecutor")
def test_run_pipeline_quiet_mode(mock_executor_class, mock_container):
    """Test running pipeline in quiet mode."""
    # Mock the executor instance
    mock_executor = MagicMock()
    mock_executor.execute.return_value = (True, "")
    mock_executor_class.return_value = mock_executor

    result = runner.invoke(
        app,
        ["run", "test_pipeline", "--quiet", "--param", "input_url=https://example.com"],
    )
    assert result.exit_code == 0
    # Progress output should be suppressed
    assert "⚡" not in result.stdout
    # Verify execute was called with quiet=True
    mock_executor.execute.assert_called_once()
    args = mock_executor.execute.call_args[0]
    assert args[2] is True  # quiet parameter


@patch("src.cli.pipeline.PipelineExecutor")
def test_run_pipeline_success(mock_executor_class):
    """Test successful pipeline execution."""
    # Mock the executor instance
    mock_executor = MagicMock()
    mock_executor.execute.return_value = (True, "")
    mock_executor_class.return_value = mock_executor

    result = runner.invoke(
        app,
        [
            "run",
            "test_pipeline",
            "--verbose",
            "--param",
            "input_url=https://example.com",
        ],
    )
    assert result.exit_code == 0
    assert "Pipeline completed successfully!" in result.stdout


@patch("src.cli.pipeline.PipelineExecutor")
def test_run_pipeline_execution_error(mock_executor_class, mock_container):
    """Test error handling during pipeline execution."""
    # Mock the executor instance to fail
    mock_executor = MagicMock()
    mock_executor.execute.return_value = (False, "Pipeline execution failed")
    mock_executor_class.return_value = mock_executor

    result = runner.invoke(
        app, ["run", "test_pipeline", "--param", "input_url=https://example.com"]
    )
    assert result.exit_code == 1
    assert "Pipeline execution failed" in result.stdout


def test_run_pipeline_dry_run(mock_container):
    """Test dry-run mode shows execution plan without running."""
    result = runner.invoke(
        app,
        [
            "run",
            "test_pipeline",
            "--dry-run",
            "--param",
            "input_url=https://example.com",
        ],
    )
    assert result.exit_code == 0
    assert "Execution Plan:" in result.stdout
    assert "Parameters:" in result.stdout
    assert "input_url = https://example.com" in result.stdout


@patch("src.cli.pipeline.PipelineExecutor")
def test_run_pipeline_interactive_mode(mock_executor_class, mock_container):
    """Test interactive mode prompts for parameters."""
    # Mock the executor instance
    mock_executor = MagicMock()
    mock_executor.execute.return_value = (True, "")
    mock_executor_class.return_value = mock_executor

    with patch("src.cli.pipeline.questionary") as mock_questionary:
        # Mock questionary.text to return a value
        mock_questionary.text.return_value.ask.return_value = "https://example.com"

        result = runner.invoke(app, ["run", "test_pipeline", "--interactive"])

        assert result.exit_code == 0
        assert "Pipeline completed successfully!" in result.stdout

        # Verify questionary was called with correct prompt
        mock_questionary.text.assert_called_once()
        args, kwargs = mock_questionary.text.call_args
        assert "input_url" in args[0]  # Check that prompt contains parameter name
        assert "Input URL" in args[0]  # Check that prompt contains description


def test_run_pipeline_container_error():
    """Test error handling when container initialization fails."""
    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        mock_container_cls.side_effect = Exception("Failed to initialize container")
        result = runner.invoke(
            app, ["run", "test_pipeline", "--param", "input_url=https://example.com"]
        )
        assert result.exit_code == 1
        assert "Error: Failed to initialize container" in result.stdout


def test_run_pipeline_orchestrator_error():
    """Test error handling when orchestrator initialization fails."""
    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        container = MagicMock()
        orchestrator = MagicMock()

        # Mock pipeline registry to return None for invalid pipeline
        registry = MagicMock()
        registry.get.return_value = None
        container.get_pipeline_registry.return_value = registry

        # Mock orchestrator
        container.get_orchestrator.return_value = orchestrator
        mock_container_cls.return_value = container

        result = runner.invoke(
            app, ["run", "test_pipeline", "--param", "input_url=https://example.com"]
        )
        assert result.exit_code == 1
        assert "Error: Pipeline 'test_pipeline' not found" in result.stdout


def test_run_pipeline_missing_required_param_help(mock_container):
    """Test helpful error message when required parameters are missing."""
    result = runner.invoke(app, ["run", "test_pipeline", "--no-interactive"])
    assert result.exit_code == 1
    assert "Error: Missing required parameters:" in result.stdout
    assert "input_url: Input URL" in result.stdout


def test_run_pipeline_invalid_quotes(mock_container):
    """Test handling of invalid parameter format."""
    result = runner.invoke(
        app,
        [
            "run",
            "test_pipeline",
            "--param",
            "invalid_format",  # Not in name=value format
        ],
    )
    assert result.exit_code == 1
    assert "Error: Invalid parameter format" in result.stdout


def test_get_pipeline():
    """Test getting pipeline definition."""
    container = MagicMock()
    registry = MagicMock()
    test_pipeline = PipelineDefinition(
        id="test",
        name="Test Pipeline",
        description="Test pipeline",
        params=[],
        steps=[],
    )
    registry.get.return_value = test_pipeline
    container.get_pipeline_registry.return_value = registry

    # Test successful retrieval
    pipeline, error = get_pipeline(container, "test")
    assert pipeline == test_pipeline
    assert error is None

    # Test pipeline not found
    registry.get.return_value = None
    pipeline, error = get_pipeline(container, "nonexistent")
    assert pipeline is None
    assert "Pipeline 'nonexistent' not found" in error


def test_parse_parameters():
    """Test parameter parsing."""
    # Test empty parameters
    params, error = parse_parameters([])
    assert params == {}
    assert error == ""

    # Test valid parameters
    params, error = parse_parameters(["name=value", "other=123"])
    assert params == {"name": "value", "other": "123"}
    assert error == ""

    # Test invalid format
    params, error = parse_parameters(["invalid"])
    assert params == {}
    assert "Invalid parameter format" in error

    # Test quoted values
    params, error = parse_parameters(['name="quoted value"'])
    assert params == {"name": "quoted value"}
    assert error == ""


def test_validate_parameters():
    """Test parameter validation."""
    pipeline = PipelineDefinition(
        id="test",
        name="Test",
        description="Test pipeline",
        params=[
            ParamDefinition(
                name="required",
                type="string",
                description="Required param",
                required=True,
            ),
            ParamDefinition(
                name="optional",
                type="string",
                description="Optional param",
                required=False,
            ),
        ],
        steps=[],
    )

    # Test valid parameters
    error = validate_parameters(pipeline, {"required": "value"})
    assert error == ""

    # Test missing required parameter
    error = validate_parameters(pipeline, {})
    assert "Missing required parameters" in error
    assert "required: Required param" in error

    # Test optional parameter not required
    error = validate_parameters(pipeline, {"required": "value", "optional": "value"})
    assert error == ""


@patch("src.cli.pipeline.PipelineExecutor")
def test_run_pipeline_with_config(mock_executor_class, mock_container):
    """Test running pipeline with RunConfig."""
    # Mock the executor instance
    mock_executor = MagicMock()
    mock_executor.execute.return_value = (True, "")
    mock_executor_class.return_value = mock_executor

    config = RunConfig(
        pipeline_name="test_pipeline",
        parameters={"input_url": "https://example.com"},
        interactive=False,
        dry_run=False,
        quiet=False,
        verbose=True,
    )

    result = runner.invoke(
        app,
        [
            "run",
            config.pipeline_name,
            "--param",
            f"input_url={config.parameters['input_url']}",
            "--verbose",
        ],
    )
    assert result.exit_code == 0
    assert "Pipeline completed successfully!" in result.stdout
