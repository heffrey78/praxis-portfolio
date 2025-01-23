import os
import pytest
from ..orchestrator import PipelineOrchestrator
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_download import VideoDownloadPlugin
from ..pipeline_definition import PipelineDefinition
from ..step_config import StepConfig
from ..dependency_container import DependencyContainer
import tempfile
from pathlib import Path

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
    # Register mock plugin
    registry = dependency_container.get_step_registry()
    registry.register_plugin("video_download", MockVideoDownloadPlugin)
    
    # Create orchestrator with injected dependencies
    orchestrator = PipelineOrchestrator(
        step_registry=registry,
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    # Create context with required input
    context = AVCTContext(
        task_id="test_task", 
        artifacts_dir=dependency_container._config['artifacts_dir']
    )
    context["video_url"] = "https://example.com/video.mp4"
    
    # Run the pipeline
    await orchestrator.runPipeline(context, "youtube_basic")
    
    # Verify the plugin executed successfully
    assert "video_path" in context
    assert context["video_path"].endswith(".mp4")

@pytest.mark.asyncio
async def test_orchestrator_invalid_pipeline(dependency_container):
    orchestrator = PipelineOrchestrator(
        step_registry=dependency_container.get_step_registry(),
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    context = AVCTContext(
        task_id="test_task", 
        artifacts_dir=dependency_container._config['artifacts_dir']
    )
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, "nonexistent_pipeline")
    assert "Pipeline not found" in str(exc_info.value)

@pytest.mark.asyncio
async def test_orchestrator_missing_plugin(dependency_container):
    # Create pipeline definition without registering the required plugin
    orchestrator = PipelineOrchestrator(
        step_registry=dependency_container.get_step_registry(),
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    context = AVCTContext(
        task_id="test_task", 
        artifacts_dir=dependency_container._config['artifacts_dir']
    )
    
    with pytest.raises(ValueError) as exc_info:
        await orchestrator.runPipeline(context, "youtube_basic")
    assert "references unknown plugin" in str(exc_info.value) 