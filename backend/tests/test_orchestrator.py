import pytest
from typing import Dict, Any
from src.core.orchestrator import PipelineOrchestrator
from src.core.context import PipelineContext
from src.plugins.source.video_download import VideoDownloadPlugin
from src.core.pipeline_definition import PipelineDefinition
from src.core.step_config import StepConfig
from src.core.dependency_container import DependencyContainer
import tempfile
from src.plugins.plugin_base import PluginBase
from src.core.dag_executor import DAGExecutionError

class MockVideoDownloadPlugin(VideoDownloadPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_orchestrator_single_step(dependency_container):
    registry = dependency_container.get_step_registry()
    
    class TestPlugin(PluginBase):
        # Declare output for adapter
        outputs = ["test"]
        async def run(self, context):
            context["test"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    orchestrator = PipelineOrchestrator(dependency_container)
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A simple test pipeline",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="test",
                depends_on=[],
                critical=True
            )
        ]
    )
    
    await orchestrator.runPipeline(context, pipeline_def)
    assert context["test"] == "done"

@pytest.mark.asyncio
async def test_orchestrator_invalid_pipeline(dependency_container):
    orchestrator = PipelineOrchestrator(dependency_container)
    registry = dependency_container.get_step_registry()
    
    # Register test plugin first
    class TestPlugin(PluginBase):
        async def run(self, context):
            pass
    registry.register_plugin("test", TestPlugin)
    
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    invalid_pipeline = PipelineDefinition(
        id="invalid",
        name="Invalid Pipeline",
        description="A pipeline with invalid dependencies",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="test",
                depends_on=["nonexistent"],
                critical=True
            )
        ]
    )
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, invalid_pipeline)
    assert "unknown step" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_orchestrator_missing_plugin(dependency_container):
    orchestrator = PipelineOrchestrator(dependency_container)
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A pipeline with a nonexistent plugin",
        params=[],
        steps=[
            StepConfig(
                name="step1",
                plugin="nonexistent",
                depends_on=[],
                critical=True
            )
        ]
    )
    
    with pytest.raises(ValueError) as exc_info:
        orchestrator.validate_pipeline(pipeline_def)
        
    # Update expected error message based on StepRegistry.hasPlugin check
    assert f"Unknown plugin 'nonexistent' referenced in step 'step1'" in str(exc_info.value)

@pytest.mark.asyncio
async def test_orchestrator_max_workers(dependency_container):
    registry = dependency_container.get_step_registry()
    
    class TestPlugin(PluginBase):
        # Declare output for adapter
        outputs = ["test"]
        async def run(self, context):
            context["test"] = "done"
            
    registry.register_plugin("test", TestPlugin)
    
    # Create orchestrator with custom max_workers
    orchestrator = PipelineOrchestrator(dependency_container, max_workers=2)
    assert orchestrator._dag_executor.max_workers == 2
    
    # Create pipeline with parallel steps
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A pipeline with parallel steps",
        params=[],
        steps=[
            StepConfig(name="step1", plugin="test", depends_on=[], critical=True),
            StepConfig(name="step2", plugin="test", depends_on=[], critical=True),
            StepConfig(name="step3", plugin="test", depends_on=[], critical=True)
        ]
    )
    
    # Run pipeline and verify it completes
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    await orchestrator.runPipeline(context, pipeline_def)
    assert context["test"] == "done" 