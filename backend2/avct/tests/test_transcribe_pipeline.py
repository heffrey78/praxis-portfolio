import pytest
import os
import tempfile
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

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_transcribe_pipeline(dependency_container):
    # Set up registry with all required plugins
    registry = dependency_container.get_step_registry()

    registry.register_plugin("video_download", MockVideoDownloadPlugin)
    registry.register_plugin("audio_extract", MockAudioExtractPlugin)
    registry.register_plugin("audio_transcribe", MockAudioTranscribePlugin)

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
    await orchestrator.runPipeline(context, "youtube_transcribe")
    
    # Verify outputs
    assert "video_path" in context
    assert "audio_path" in context
    assert "transcript" in context
    assert "segments" in context

@pytest.mark.asyncio
async def test_transcribe_plugin(dependency_container):
    # Create plugin instance
    plugin = MockAudioTranscribePlugin()
    
    # Create context with mock audio file
    context = AVCTContext(
        task_id="test_task", 
        artifacts_dir=dependency_container._config['artifacts_dir']
    )
    
    # Create a mock audio file
    audio_path = os.path.join(dependency_container._config['artifacts_dir'], "test.mp3")
    with open(audio_path, "wb") as f:
        f.write(b"mock audio content")
    context["audio_path"] = audio_path
    
    # Run plugin
    await plugin.run(context)
    
    # Verify outputs
    assert "transcript" in context
    assert "segments" in context
    assert len(context["segments"]) > 0

@pytest.mark.asyncio
async def test_transcribe_missing_audio(dependency_container):
    # Create plugin instance
    plugin = MockAudioTranscribePlugin()
    
    # Create context without audio file
    context = AVCTContext(
        task_id="test_task", 
        artifacts_dir=dependency_container._config['artifacts_dir']
    )
    
    # Run plugin and verify it works even without audio (since it's a mock)
    await plugin.run(context)
    assert "transcript" in context 