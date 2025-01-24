import pytest
from avct.core.pipeline_definition import PipelineDefinition, StepConfig
from avct.core.pipeline_orchestrator import PipelineOrchestrator
from avct.core.dependency_container import DependencyContainer
from avct.core.context import AVCTContext
from avct.core.dag_executor import StepProgress, DAGExecutionError
from avct.plugins.plugin_base import PluginBase

def test_print_step_progress(capsys):
    """Test that step progress is printed correctly."""
    # Test pending status
    print_step_progress("test_pipeline", StepProgress("step1", "pending"))
    captured = capsys.readouterr()
    assert "PENDING" in captured.out
    assert "step1" in captured.out

    # Test running status with step numbers
    print_step_progress("test_pipeline", StepProgress(
        step_name="step2",
        status="running",
        step_number=1,
        total_steps=3
    ))
    captured = capsys.readouterr()
    assert "RUNNING" in captured.out
    assert "step2" in captured.out
    assert "[1/3]" in captured.out

    # Test completed status with timing
    print_step_progress("test_pipeline", StepProgress(
        step_name="step3",
        status="completed",
        start_time=1000.0,
        end_time=1002.5
    ))
    captured = capsys.readouterr()
    assert "COMPLETED" in captured.out
    assert "step3" in captured.out
    assert "(2.50s)" in captured.out

    # Test failed status with error
    error = ValueError("Test error")
    print_step_progress("test_pipeline", StepProgress(
        step_name="step4",
        status="failed",
        error=error
    ))
    captured = capsys.readouterr()
    assert "FAILED" in captured.out
    assert "step4" in captured.out
    assert "Test error" in captured.out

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

    # Create a simple pipeline definition with fail_on_error=True and no retries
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
                fail_on_error=True,
                max_retries=0  # Disable retries for this test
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
    with pytest.raises(DAGExecutionError):  # Expect DAGExecutionError specifically
        await orchestrator.runPipeline(context, pipeline_def)

    # Verify progress updates
    assert len(progress_updates) >= 2  # Should have at least running and failed states
    assert any(status == "running" for _, _, status, _ in progress_updates)
    assert any(status == "failed" for _, _, status, _ in progress_updates)
    assert any(isinstance(error, ValueError) and str(error) == "Test failure" 
              for _, _, _, error in progress_updates if error is not None) 