import os
import pytest
from ..orchestrator import PipelineOrchestrator
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_downloader import VideoDownloaderPlugin
from ..pipeline_definition import PipelineDefinition
from ..step_config import StepConfig

def test_orchestrator_single_step():
    # Set up registry with video downloader plugin
    registry = StepRegistry()
    registry.register_plugin("video_downloader", VideoDownloaderPlugin)
    
    # Create orchestrator
    orchestrator = PipelineOrchestrator(registry)
    
    # Create context with required input
    context = AVCTContext()
    context["video_url"] = "https://example.com/video.mp4"
    
    # Run the pipeline
    orchestrator.runPipeline(context, "youtube_basic")
    
    # Verify the plugin executed successfully
    assert "video_path" in context
    assert context["video_path"].endswith(".mp4")

def test_orchestrator_invalid_pipeline():
    registry = StepRegistry()
    orchestrator = PipelineOrchestrator(registry)
    context = AVCTContext()
    
    with pytest.raises(ValueError) as exc_info:
        orchestrator.runPipeline(context, "nonexistent_pipeline")
    assert "Pipeline not found" in str(exc_info.value)

def test_orchestrator_missing_plugin():
    # Create pipeline definition without registering the required plugin
    registry = StepRegistry()
    orchestrator = PipelineOrchestrator(registry)
    context = AVCTContext()
    
    with pytest.raises(ValueError) as exc_info:
        orchestrator.runPipeline(context, "youtube_basic")
    assert "Plugin not found" in str(exc_info.value) 