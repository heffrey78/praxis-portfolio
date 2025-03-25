import pytest
import os
import tempfile
from pathlib import Path
from src.core.orchestrator import PipelineOrchestrator
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase
from src.core.pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition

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
        transcript, segments = await self.create_mock_transcript()
        context["transcript"] = transcript
        context["segments"] = segments
        
class MockSummarizerPlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"summary", "key_points", "themes"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to summarize",
        "summary": "Generated summary",
        "key_points": "Key points from the content",
        "themes": "Main themes identified"
    }
    
    async def create_mock_summary(self) -> tuple[str, list, list]:
        return (
            "Mock summary",
            ["Mock point 1", "Mock point 2"],
            [{"title": "Mock theme", "description": "Mock description"}]
        )
    
    async def run(self, context):
        self.context = context
        summary, key_points, themes = await self.create_mock_summary()
        context["summary"] = summary
        context["key_points"] = key_points
        context["themes"] = themes
        
class MockOverviewPlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"overview", "key_questions"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to create overview from",
        "overview": "Generated overview",
        "key_questions": "Key questions about the content"
    }
    
    async def create_mock_overview(self) -> tuple[str, list]:
        return ("Mock overview", ["Mock question 1", "Mock question 2"])
    
    async def run(self, context):
        self.context = context
        overview, key_questions = await self.create_mock_overview()
        context["overview"] = overview
        context["key_questions"] = key_questions
        
class MockChapterDetectPlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"chapters"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to detect chapters in",
        "chapters": "Detected chapters with summaries"
    }
    
    async def create_mock_chapters(self) -> list:
        return [{
            "title": "Mock chapter 1",
            "start": 0,
            "end": 10,
            "summary": "Mock chapter summary"
        }]
    
    async def run(self, context):
        self.context = context
        context["chapters"] = await self.create_mock_chapters()
        
class MockContentQAPlugin(PluginBase):
    INPUT_TYPES = {"chapters"}
    OUTPUT_TYPES = {"qa_pairs"}
    TYPE_DESCRIPTIONS = {
        "chapters": "Chapter content to generate QA from",
        "qa_pairs": "Generated question-answer pairs"
    }
    
    async def create_mock_qa(self) -> list:
        return [{
            "question": "Mock question",
            "answer": "Mock answer",
            "type": "multiple_choice",
            "options": ["A", "B", "C"]
        }]
    
    async def run(self, context):
        self.context = context
        context["qa_pairs"] = await self.create_mock_qa()

@pytest.fixture
def dependency_container():
    with tempfile.TemporaryDirectory() as temp_dir:
        container = DependencyContainer({
            'artifacts_dir': temp_dir
        })
        yield container

@pytest.mark.asyncio
async def test_full_analysis_pipeline(dependency_container):
    registry = dependency_container.get_step_registry()
    
    # Register mock plugins
    registry.register_or_override_plugin("video_download", MockVideoDownloadPlugin)
    registry.register_or_override_plugin("audio_extract", MockAudioExtractPlugin)
    registry.register_or_override_plugin("audio_transcribe", MockAudioTranscribePlugin)
    registry.register_or_override_plugin("content_summarize", MockSummarizerPlugin)
    registry.register_or_override_plugin("content_overview", MockOverviewPlugin)
    registry.register_or_override_plugin("chapter_detect", MockChapterDetectPlugin)
    registry.register_or_override_plugin("content_qa", MockContentQAPlugin)
    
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
        name="Full Analysis Pipeline",
        description="Pipeline for testing full video analysis",
        params=[
            ParamDefinition(
                name="video_url",
                required=True,
                description="URL of the video to analyze",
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
            ),
            StepConfig(
                name="summarize",
                plugin="content_summarize",
                depends_on=["transcribe"]
            ),
            StepConfig(
                name="overview",
                plugin="content_overview",
                depends_on=["transcribe"]
            ),
            StepConfig(
                name="chapters",
                plugin="chapter_detect",
                depends_on=["transcribe"]
            ),
            StepConfig(
                name="qa",
                plugin="content_qa",
                depends_on=["chapters"]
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
    assert "summary" in context
    assert "key_points" in context
    assert "themes" in context
    assert "overview" in context
    assert "key_questions" in context
    assert "chapters" in context
    assert "qa_pairs" in context 