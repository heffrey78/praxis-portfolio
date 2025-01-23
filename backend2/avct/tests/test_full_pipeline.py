import pytest
import os
import tempfile
from pathlib import Path
from ..step_registry import StepRegistry
from ..orchestrator import PipelineOrchestrator
from ..context import AVCTContext
from ..dependency_container import DependencyContainer
from ..plugins.video_download import VideoDownloadPlugin
from ..plugins.audio_extract import AudioExtractPlugin
from ..plugins.plugin_base import PluginBase

class MockVideoDownloadPlugin(VideoDownloadPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

class MockAudioExtractPlugin(AudioExtractPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

class MockAudioTranscribePlugin(PluginBase):
    def __init__(self):
        self.api_key = "mock-key"
        
    async def run(self, context: AVCTContext) -> None:
        # Mock transcription
        context["transcript"] = "Mock transcript"
        context["segments"] = [
            {"start": 0, "end": 5, "text": "First segment"},
            {"start": 5, "end": 10, "text": "Second segment"}
        ]

class MockSummarizerPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["summary"] = "Mock summary"

class MockOverviewPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["overview"] = "Mock overview"

class MockChapterDetectPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["chapters"] = ["Chapter 1", "Chapter 2"]

class MockContentQAPlugin(PluginBase):
    async def run(self, context: AVCTContext) -> None:
        context["qa_pairs"] = [
            {"question": "Q1?", "answer": "A1"},
            {"question": "Q2?", "answer": "A2"}
        ]

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_full_analysis_pipeline(dependency_container):
    # Set up registry with all plugins
    registry = dependency_container.get_step_registry()

    registry.register_plugin("video_download", MockVideoDownloadPlugin)
    registry.register_plugin("audio_extract", MockAudioExtractPlugin)
    registry.register_plugin("audio_transcribe", MockAudioTranscribePlugin)
    registry.register_plugin("content_summarize", MockSummarizerPlugin)
    registry.register_plugin("content_overview", MockOverviewPlugin)
    registry.register_plugin("chapter_detect", MockChapterDetectPlugin)
    registry.register_plugin("content_qa", MockContentQAPlugin)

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
    await orchestrator.runPipeline(context, "youtube_analysis")
    
    # Verify core outputs
    assert "video_path" in context
    assert "audio_path" in context
    assert "transcript" in context
    assert "segments" in context
    
    # Verify analysis outputs
    assert "summary" in context
    assert "overview" in context
    assert "chapters" in context
    assert "qa_pairs" in context 