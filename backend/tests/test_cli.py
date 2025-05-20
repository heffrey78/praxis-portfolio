"""Tests for the CLI functionality."""
import pytest
from typer.testing import CliRunner
from src.cli.pipeline import app as pipeline_app
from src.cli.dynamic import app as dynamic_app
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig
from src.core.dag_executor import StepProgress, DAGExecutionError
from src.plugins.plugin_base import PluginBase
import io
import sys
import asyncio
from pathlib import Path
from unittest.mock import patch, MagicMock

runner = CliRunner()

@pytest.fixture
def mock_container():
    """Create a mock container with test pipeline."""
    container = MagicMock(spec=DependencyContainer)
    
    # Create test pipeline definition
    test_pipeline = PipelineDefinition(
        id="youtube_basic",
        name="Basic YouTube Pipeline",
        description="Test pipeline",
        params=[
            ParamDefinition(
                name="video_url",
                required=True,
                description="Video URL",
                type="string"
            )
        ],
        steps=[
            StepConfig(
                name="test_step",
                plugin="test_plugin",
                depends_on=[]
            )
        ]
    )
    
    # Mock pipeline registry
    registry = MagicMock()
    registry.get.side_effect = lambda name: test_pipeline if name == "youtube_basic" else None
    registry.get_all.return_value = {"youtube_basic": test_pipeline}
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
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, [
            "run", 
            "youtube_basic",
            "--param", "video_url=https://example.com",
            "--no-interactive"  # Ensure we don't enter interactive mode
        ])
        assert result.exit_code == 0
        assert "Running Pipeline:" in result.stdout

def test_cli_pipeline_help():
    """Test pipeline help command."""
    result = runner.invoke(pipeline_app, ["--help"])
    assert result.exit_code == 0
    assert "Pipeline management commands" in result.stdout

def test_cli_invalid_pipeline(mock_container):
    """Test error handling for invalid pipeline."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, ["run", "nonexistent_pipeline", "--no-interactive"])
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
        assert "youtube_basic" in result.stdout

def test_pipeline_show(mock_container):
    """Test showing pipeline details."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, ["show", "youtube_basic"])
        assert result.exit_code == 0
        assert "Parameters:" in result.stdout
        assert "Steps:" in result.stdout

def test_pipeline_run_missing_params(mock_container):
    """Test running pipeline with missing parameters."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, ["run", "youtube_basic", "--no-interactive"])
        assert result.exit_code == 1
        assert "Error: Missing required parameters:" in result.stdout
        assert "video_url: Video URL" in result.stdout

def test_pipeline_run_invalid_param_format(mock_container):
    """Test running pipeline with invalid parameter format."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, ["run", "youtube_basic", "--param", "invalid"])
        assert result.exit_code == 1
        assert "Invalid parameter format" in result.stdout

def test_pipeline_run_quiet_mode(mock_container):
    """Test running pipeline in quiet mode."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, [
            "run",
            "youtube_basic",
            "--quiet",
            "--param", "video_url=https://example.com"
        ])
        assert result.exit_code == 0
        assert "⚡" not in result.stdout

@pytest.mark.asyncio
async def test_pipeline_progress_reporting(mock_container):
    """Test that progress reporting works during pipeline execution."""
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, [
            "run", 
            "youtube_basic", 
            "--param", "video_url=https://example.com"
        ])
        assert result.exit_code == 0
        assert "Running Pipeline:" in result.stdout

@pytest.mark.asyncio
async def test_pipeline_progress_with_failure(mock_container):
    """Test that progress reporting works when a step fails."""
    async def mock_run_pipeline(*args, **kwargs):
        raise ValueError("Test failure")
    mock_container.get_orchestrator.return_value.run_pipeline = mock_run_pipeline
    
    with patch("src.cli.pipeline.DependencyContainer", return_value=mock_container):
        result = runner.invoke(pipeline_app, [
            "run", 
            "youtube_basic", 
            "--param", "video_url=https://example.com"
        ])
        assert result.exit_code == 1
        assert "Error:" in result.stdout
        assert "Test failure" in result.stdout

@pytest.fixture
def temp_artifacts_dir(tmp_path):
    """Create a temporary artifacts directory."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir

@pytest.fixture
def container(temp_artifacts_dir):
    """Create a container with temporary artifacts directory."""
    print(f"[debug] Creating container with artifacts dir: {temp_artifacts_dir}")
    container = DependencyContainer({"artifacts_dir": str(temp_artifacts_dir)})
    
    # Verify artifact manager is configured correctly
    artifact_manager = container.get_artifact_manager()
    print(f"[debug] Artifact manager base dir: {artifact_manager.base_dir}")
    assert str(artifact_manager.base_dir) == str(temp_artifacts_dir)
    
    return container

def test_pipeline_artifacts_in_task_dir(container, temp_artifacts_dir):
    """Test that pipeline artifacts are saved in the task-specific directory."""
    # Create a simple pipeline definition
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline for artifact location",
        params=[
            ParamDefinition(name="test_param", required=True, description="Test param", type="string")
        ],
        steps=[
            StepConfig(name="test_step", plugin="test_plugin", depends_on=[])
        ]
    )
    
    # Register plugin
    registry = container.get_step_registry()
    
    class MockPlugin(PluginBase):
        # Data types for dynamic pipeline generation
        INPUT_TYPES = {"test_input"}
        OUTPUT_TYPES = {"test_output"}
        
        # Type descriptions
        TYPE_DESCRIPTIONS = {
            "test_input": "Test input parameter",
            "test_output": "Test output result"
        }
        
        async def create_mock_output(self) -> str:
            """Create mock output for testing."""
            return "Test output"
        
        async def run(self, context):
            print(f"[debug] Plugin running with task_id: {context.task_id}")
            print(f"[debug] Temp artifacts dir: {temp_artifacts_dir}")
            
            # Create mock output
            output = await self.create_mock_output()
            
            # Save the artifact using the context
            print("[debug] Saving artifact through context")
            await context.save_artifact("test_output.txt", output)
            
            # Ensure the file is written
            task_dir = Path(context.artifacts_dir)
            output_file = task_dir / "test_output.txt"
            output_file.write_text(output)
            
            context["test_output"] = output
            print("[debug] Plugin execution complete")
    
    registry.register_plugin("test_plugin", MockPlugin)
    
    # Register the pipeline
    container.get_pipeline_registry().register(pipeline_def)
    
    # Mock the container creation in CLI
    with patch("src.cli.pipeline.DependencyContainer", return_value=container):
        # Run pipeline through CLI
        print("[debug] Running pipeline through CLI")
        result = runner.invoke(pipeline_app, [
            "run",
            "test_pipeline",
            "--param", "test_param=test_value"
        ])
        print(f"[debug] Pipeline result: {result.stdout}")
        
        # Verify task directory exists
        task_dirs = list(temp_artifacts_dir.glob("*"))
        print(f"[debug] Found task dirs: {task_dirs}")
        assert len(task_dirs) > 0
        
        # Find the task directory (should be a directory, and not task_history.json or its .lock file)
        task_dir = next(d for d in task_dirs if d.is_dir() and d.name != "task_history.json" and not d.name.endswith(".lock"))
        print(f"[debug] Using task directory: {task_dir}")
        
        # Verify artifact was created
        artifact_files = list(task_dir.glob("test_output.txt"))
        print(f"[debug] Found artifact files: {artifact_files}")
        assert len(artifact_files) > 0
        assert artifact_files[0].read_text() == "Test output"

def test_run_pipeline_container_error():
    """Test error handling when container initialization fails."""
    with patch("src.cli.pipeline.DependencyContainer") as mock_container_cls:
        mock_container_cls.side_effect = Exception("Failed to initialize container")
        result = runner.invoke(pipeline_app, [
            "run",
            "youtube_basic",
            "--param", "video_url=https://example.com/video"
        ])
        assert result.exit_code == 1
        assert "Error: Failed to initialize container" in result.stdout 