import pytest
from avct.cli import create_parser, run_pipeline, create_pipeline_parser, list_pipelines, get_pipeline_details, print_step_progress, parse_param_value
from avct.core.context import AVCTContext
from avct.core.dependency_container import DependencyContainer
from avct.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig
from avct.core.dag_executor import StepProgress, DAGExecutionError
from avct.plugins.plugin_base import PluginBase
from avct.core.orchestrator import PipelineOrchestrator
import io
import sys
import asyncio
from pathlib import Path

def test_cli_parser_pipeline_command():
    parser = create_parser()
    args = parser.parse_args(['pipeline', 'youtube_basic'])
    assert args.subcommand == 'pipeline'
    assert args.pipeline_name == 'youtube_basic'

def test_cli_parser_no_command():
    parser = create_parser()
    args = parser.parse_args([])
    assert args.subcommand is None

def test_cli_parser_invalid_pipeline():
    container = DependencyContainer()
    with pytest.raises(ValueError) as exc_info:
        run_pipeline('nonexistent_pipeline', {}, container)
    assert "pipeline 'nonexistent_pipeline' not found" in str(exc_info.value).lower()

def test_pipeline_parser_required_param():
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline with required param",
        params=[
            ParamDefinition(
                name="url",
                required=True,
                description="URL to process",
                type="string"
            )
        ],
        steps=[]
    )
    
    parser = create_pipeline_parser(pipeline_def)
    
    # Test missing required param
    with pytest.raises(SystemExit):
        parser.parse_args([])
    
    # Test with required param
    args = parser.parse_args(['--url', 'https://example.com'])
    assert args.url == 'https://example.com'

def test_pipeline_parser_optional_param():
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline with optional param",
        params=[
            ParamDefinition(
                name="mock_mode",
                required=False,
                description="Run in mock mode",
                type="boolean"
            )
        ],
        steps=[]
    )
    
    parser = create_pipeline_parser(pipeline_def)
    
    # Test without optional param
    args = parser.parse_args([])
    assert args.mock_mode is None
    
    # Test with optional param
    args = parser.parse_args(['--mock_mode', 'true'])
    assert args.mock_mode.lower() == 'true'

def test_pipeline_parser_list_param():
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline with list param",
        params=[
            ParamDefinition(
                name="urls",
                required=True,
                description="URLs to process",
                type="list"
            )
        ],
        steps=[]
    )
    
    parser = create_pipeline_parser(pipeline_def)
    
    # Test with single item
    args = parser.parse_args(['--urls', 'https://example.com'])
    assert args.urls == 'https://example.com'
    
    # Test with multiple items
    args = parser.parse_args(['--urls', 'https://example1.com,https://example2.com'])
    assert args.urls == 'https://example1.com,https://example2.com'

def test_parse_param_value_list():
    # Test single item
    result = parse_param_value("https://example.com", "list")
    assert result == ["https://example.com"]
    
    # Test multiple items
    result = parse_param_value("https://example1.com, https://example2.com", "list")
    assert result == ["https://example1.com", "https://example2.com"]
    
    # Test empty string
    result = parse_param_value("", "list")
    assert result == [""]
    
    # Test whitespace handling
    result = parse_param_value("  item1  ,  item2  ", "list")
    assert result == ["item1", "item2"]

def test_list_pipelines():
    container = DependencyContainer()
    registry = container.get_pipeline_registry()
    
    # Clear existing pipelines
    registry._pipelines.clear()
    
    # Register a test pipeline
    test_pipeline = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A test pipeline",
        params=[],
        steps=[
            StepConfig(
                name="test_step",
                plugin="test_plugin",
                depends_on=[]
            )
        ]
    )
    registry.register(test_pipeline)
    
    pipelines = list_pipelines(container)

    # Verify we get a list of dictionaries with pipeline info
    assert isinstance(pipelines, list)
    assert len(pipelines) > 0
    assert pipelines[0]["id"] == "test_pipeline"
    assert pipelines[0]["name"] == "Test Pipeline"

def test_show_pipeline_details():
    container = DependencyContainer()
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline with params and steps",
        params=[
            ParamDefinition(
                name="url",
                required=True,
                description="URL to process",
                type="string"
            ),
            ParamDefinition(
                name="mock_mode",
                required=False,
                description="Run in mock mode",
                type="boolean"
            )
        ],
        steps=[
            StepConfig(
                name="step1",
                plugin="web_scrape",
                fail_on_error=True
            ),
            StepConfig(
                name="step2",
                plugin="content_summarize",
                depends_on=["step1"]
            )
        ]
    )
    
    details = get_pipeline_details(pipeline_def)
    
    # Check basic pipeline info
    assert details["id"] == "test_pipeline"
    assert details["name"] == "Test Pipeline"
    assert details["description"] == "Test pipeline with params and steps"
    
    # Check parameters
    assert len(details["parameters"]) == 2
    url_param = next(p for p in details["parameters"] if p["name"] == "url")
    assert url_param["required"] is True
    assert url_param["type"] == "string"
    
    # Check steps
    assert len(details["steps"]) == 2
    step2 = next(s for s in details["steps"] if s["name"] == "step2")
    assert step2["plugin"] == "content_summarize"
    assert step2["depends_on"] == ["step1"]

def test_show_nonexistent_pipeline():
    container = DependencyContainer()
    with pytest.raises(ValueError) as exc_info:
        get_pipeline_details("nonexistent_pipeline", container)
    assert "pipeline 'nonexistent_pipeline' not found" in str(exc_info.value).lower()

def test_print_step_progress(capsys):
    """Test that step progress is printed correctly."""
    # Test pending status
    print_step_progress("test_pipeline", StepProgress("step1", "pending"))
    captured = capsys.readouterr()
    assert "• step1:" in captured.out
    assert "PENDING" in captured.out

    # Test running status
    print_step_progress("test_pipeline", StepProgress("step1", "running"))
    captured = capsys.readouterr()
    assert "⚡ step1:" in captured.out
    assert "RUNNING" in captured.out

    # Test completed status
    print_step_progress("test_pipeline", StepProgress("step1", "completed"))
    captured = capsys.readouterr()
    assert "✓ step1:" in captured.out
    assert "COMPLETED" in captured.out

    # Test failed status with error
    print_step_progress("test_pipeline", StepProgress("step1", "failed", error="Test error"))
    captured = capsys.readouterr()
    assert "✗ step1:" in captured.out
    assert "FAILED" in captured.out
    assert "Error: Test error" in captured.out
    assert "This error is non-critical" in captured.out

@pytest.mark.asyncio
async def test_pipeline_progress_reporting():
    """Test that progress reporting works during pipeline execution."""
    container = DependencyContainer()
    registry = container.get_step_registry()
    
    # Create a test plugin that we can control
    class TestPlugin(PluginBase):
        async def run(self, context):
            context["test"] = "done"
            await asyncio.sleep(0.1)  # Small delay to ensure we see progress
            
    registry.register_plugin("test", TestPlugin)
    
    # Create a simple pipeline definition
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline with progress reporting",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="test",
                depends_on=[],
                fail_on_error=True
            ),
            StepConfig(
                name="step2",
                plugin="test",
                depends_on=["step1"],
                fail_on_error=True
            )
        ]
    )
    
    # Create a list to store progress updates
    progress_updates = []
    
    def progress_callback(pipeline_id: str, progress: StepProgress):
        progress_updates.append((pipeline_id, progress.step_name, progress.status))
    
    # Create orchestrator and set progress callback
    orchestrator = PipelineOrchestrator(container)
    orchestrator.set_progress_callback(progress_callback)
    
    # Run pipeline
    context = AVCTContext(task_id="test_task", artifact_manager=container.get_artifact_manager())
    await orchestrator.runPipeline(context, pipeline_def)
    
    # Verify progress updates
    assert len(progress_updates) >= 4  # At least pending and completed for each step
    
    # Check that we got the expected status transitions
    step1_updates = [status for (_, step, status) in progress_updates if step == "step1"]
    step2_updates = [status for (_, step, status) in progress_updates if step == "step2"]
    
    assert "pending" in step1_updates
    assert "running" in step1_updates
    assert "completed" in step1_updates
    
    assert "pending" in step2_updates
    assert "running" in step2_updates
    assert "completed" in step2_updates
    
    # Verify pipeline ID was passed correctly
    assert all(pid == "test_pipeline" for (pid, _, _) in progress_updates)

@pytest.mark.asyncio
async def test_pipeline_progress_with_failure():
    """Test that progress reporting works when a step fails."""
    container = DependencyContainer()
    registry = container.get_step_registry()
    
    # Create a test plugin that fails
    class FailingPlugin(PluginBase):
        def __init__(self, openai_client=None, artifact_manager=None, config=None):
            super().__init__(openai_client, artifact_manager, config)
            
        async def run(self, context):
            raise ValueError("Test failure")
            
    registry.register_plugin("test", FailingPlugin)
    
    # Create a simple pipeline definition
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="Test pipeline with failing step",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="test",
                depends_on=[],
                fail_on_error=True
            )
        ]
    )
    
    # Create a list to store progress updates
    progress_updates = []
    
    def progress_callback(pipeline_id: str, progress: StepProgress):
        progress_updates.append((pipeline_id, progress.step_name, progress.status, progress.error))
    
    # Create orchestrator and set progress callback
    orchestrator = PipelineOrchestrator(container)
    orchestrator.set_progress_callback(progress_callback)
    
    # Run pipeline (should fail)
    context = AVCTContext(task_id="test_task", artifact_manager=container.get_artifact_manager())
    with pytest.raises(DAGExecutionError) as exc_info:  # Test for DAGExecutionError specifically
        await orchestrator.runPipeline(context, pipeline_def)
    
    # Verify error message contains key information
    assert "Test failure" in str(exc_info.value)
    assert "step1" in str(exc_info.value)  # Verify step name is in error
    
    # Verify progress updates
    assert len(progress_updates) >= 2  # At least pending and failed
    
    # Check status transitions
    statuses = [status for (_, _, status, _) in progress_updates]
    assert "pending" in statuses
    assert "failed" in statuses
    
    # Verify error was captured in progress updates
    failed_updates = [(pid, step, status, error) for (pid, step, status, error) in progress_updates if status == "failed"]
    assert len(failed_updates) > 0
    assert any("Test failure" in str(error) for (_, _, _, error) in failed_updates if error is not None)

@pytest.fixture
def temp_artifacts_dir(tmp_path):
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir

@pytest.fixture
def container(temp_artifacts_dir):
    return DependencyContainer({"artifacts_dir": str(temp_artifacts_dir)})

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
    registry.register_or_override_plugin("test_plugin", MockPlugin)
    
    # Register pipeline definition
    pipeline_registry = container.get_pipeline_registry()
    pipeline_registry.register(pipeline_def)
    
    # Run pipeline
    param_values = {"test_param": "test_value"}
    run_pipeline("test_pipeline", param_values, container)
    
    # Get the task ID from history
    task_manager = container.get_task_manager()
    task_id = task_manager.find_task_by_params("test_pipeline", "test_param", "test_value")
    assert task_id is not None
    
    # Verify task directory exists and contains the test artifact
    task_dir = task_manager.get_task_dir(task_id)
    assert task_dir.exists()
    assert task_dir.is_dir()
    test_artifact = task_dir / "test_output.txt"
    assert test_artifact.exists()
    assert test_artifact.read_text() == "Test output"

class MockPlugin(PluginBase):
    """Mock plugin for testing."""
    def __init__(self, openai_client=None, artifact_manager=None, config=None):
        super().__init__(openai_client, artifact_manager, config)
        self.config = config

    async def run(self, context):
        """Mock run method that just adds a test artifact."""
        context.save_artifact("test_output.txt", "Test output")
        context["test_output"] = "Test output"

def test_batch_pipeline_list_param():
    """Test that the batch pipeline correctly handles list parameters."""
    container = DependencyContainer()
    registry = container.get_pipeline_registry()
    
    # Register the batch pipeline
    pipeline_def = PipelineDefinition(
        id="youtube_batch_analysis",
        name="YouTube Batch Analysis",
        description="Process multiple videos",
        params=[
            ParamDefinition(
                name="video_urls",
                required=True,
                description="List of video URLs",
                type="list"
            )
        ],
        steps=[
            StepConfig(
                name="video_download",
                plugin="video_download",
                depends_on=[]
            )
        ]
    )
    registry.register(pipeline_def)
    
    # Test with single URL
    single_url = "https://youtube.com/watch?v=123"
    param_values = {"video_urls": single_url}
    context = AVCTContext(task_id="test_task", artifact_manager=container.get_artifact_manager())
    
    for name, value in param_values.items():
        param_def = next((p for p in pipeline_def.params if p.name == name), None)
        context[name] = parse_param_value(value, param_def.type)
    
    assert context["video_urls"] == ["https://youtube.com/watch?v=123"]
    
    # Test with multiple URLs
    multiple_urls = "https://youtube.com/watch?v=123, https://youtube.com/watch?v=456"
    param_values = {"video_urls": multiple_urls}
    context = AVCTContext(task_id="test_task", artifact_manager=container.get_artifact_manager())
    
    for name, value in param_values.items():
        param_def = next((p for p in pipeline_def.params if p.name == name), None)
        context[name] = parse_param_value(value, param_def.type)
    
    assert len(context["video_urls"]) == 2
    assert context["video_urls"][0] == "https://youtube.com/watch?v=123"
    assert context["video_urls"][1] == "https://youtube.com/watch?v=456" 