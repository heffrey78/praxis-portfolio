import pytest
import tempfile
from pathlib import Path
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition
from src.core.orchestrator import PipelineOrchestrator
from src.core.context import PipelineContext

class MockVideoDownloadPlugin(PluginBase):
    INPUT_TYPES = {"video_url"}
    OUTPUT_TYPES = {"video_file"}
    TYPE_DESCRIPTIONS = {
        "video_url": "URL of the video to download",
        "video_file": "Downloaded video file"
    }
    
    async def create_mock_video(self) -> str:
        return str(Path(self.context.artifacts_dir) / "video.mp4")
    
    async def run(self, context):
        self.context = context
        context["video_path"] = await self.create_mock_video()
        
class MockAudioExtractPlugin(PluginBase):
    INPUT_TYPES = {"video_file"}
    OUTPUT_TYPES = {"audio_file"}
    TYPE_DESCRIPTIONS = {
        "video_file": "Video file to extract audio from",
        "audio_file": "Extracted audio file"
    }
    
    async def create_mock_audio(self) -> str:
        return str(Path(self.context.artifacts_dir) / "audio.mp3")
    
    async def run(self, context):
        self.context = context
        context["audio_path"] = await self.create_mock_audio()
        
class MockAudioTranscribePlugin(PluginBase):
    INPUT_TYPES = {"audio_file"}
    OUTPUT_TYPES = {"transcript", "segments"}
    TYPE_DESCRIPTIONS = {
        "audio_file": "Audio file to transcribe",
        "transcript": "Generated transcript text",
        "segments": "Time-aligned transcript segments"
    }
    
    async def create_mock_transcript(self) -> tuple[str, list]:
        return ("Mock transcript", [{"start": 0, "end": 10, "text": "Mock segment"}])
    
    async def run(self, context):
        self.context = context
        if "audio_path" not in context:
            raise ValueError("No audio path provided")
            
        transcript, segments = await self.create_mock_transcript()
        context["transcript"] = transcript
        context["segments"] = segments
        context["transcript_path"] = Path(context.artifacts_dir) / "transcript.txt"
        # Create the file
        context["transcript_path"].write_text(transcript)

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_transcribe_pipeline(dependency_container):
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("video_download", MockVideoDownloadPlugin)
    registry.register_or_override_plugin("audio_extract", MockAudioExtractPlugin)
    registry.register_or_override_plugin("audio_transcribe", MockAudioTranscribePlugin)
    
    # Create orchestrator
    orchestrator = PipelineOrchestrator(dependency_container)
    
    # Create context with required input
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context["video_url"] = "https://example.com/video.mp4"
    
    # Define pipeline
    pipeline_def = PipelineDefinition(
        id="test_pipeline",
        name="Transcribe Pipeline",
        description="Pipeline for testing video transcription",
        params=[
            ParamDefinition(
                name="video_url",
                required=True,
                description="URL of the video to transcribe",
                type="string"
            )
        ],
        steps=[
            StepConfig(
                name="download",
                plugin="video_download",
                depends_on=[]
            ),
            StepConfig(
                name="extract_audio",
                plugin="audio_extract",
                depends_on=["download"]
            ),
            StepConfig(
                name="transcribe",
                plugin="audio_transcribe",
                depends_on=["extract_audio"]
            )
        ]
    )
    
    # Run pipeline
    await orchestrator.runPipeline(context, pipeline_def)
    
    # Verify outputs
    assert "video_path" in context
    assert "audio_path" in context
    assert "transcript" in context
    assert "segments" in context
    assert context["transcript"] == "Mock transcript"
    assert context["transcript_path"].exists()

@pytest.mark.asyncio
async def test_transcribe_plugin(dependency_container):
    registry = dependency_container.get_step_registry()
    plugin = MockAudioTranscribePlugin()
    
    # Create context with audio path
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    context["audio_path"] = "test.mp3"
    
    # Run plugin
    await plugin.run(context)
    
    # Verify outputs
    assert "transcript" in context
    assert "segments" in context
    assert context["transcript"] == "Mock transcript"
    assert context["transcript_path"].exists()

@pytest.mark.asyncio
async def test_transcribe_missing_audio(dependency_container):
    registry = dependency_container.get_step_registry()
    plugin = MockAudioTranscribePlugin()
    
    # Create context without audio path
    context = PipelineContext(
        task_id="test_task",
        artifact_manager=dependency_container.get_artifact_manager()
    )
    
    # Run plugin and expect error
    with pytest.raises(ValueError) as exc_info:
        await plugin.run(context)
    assert "No audio path provided" in str(exc_info.value) 