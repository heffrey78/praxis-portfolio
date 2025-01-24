import pytest
import os
import tempfile
from pathlib import Path
from ..step_registry import StepRegistry
from ..orchestrator import PipelineOrchestrator
from ..context import AVCTContext
from ..dependency_container import DependencyContainer
from ..plugins.source.video_download import VideoDownloadPlugin
from ..plugins.transform.audio_extract import AudioExtractPlugin
from ..plugins.transform.audio_transcribe import AudioTranscribePlugin
from ..plugins.transform.content_summarize import ContentSummarizePlugin
from ..plugins.transform.content_overview import ContentOverviewPlugin
from ..plugins.transform.chapter_detect import ChapterDetectPlugin
from ..plugins.transform.content_qa import ContentQAPlugin
from ..plugins.plugin_base import PluginBase
from ..pipeline_definition import PipelineDefinition, StepConfig, ParamDefinition

class MockVideoDownloadPlugin(PluginBase):
    async def run(self, context):
        context["video_path"] = str(Path(context.artifacts_dir) / "video.mp4")
        
class MockAudioExtractPlugin(PluginBase):
    async def run(self, context):
        context["audio_path"] = str(Path(context.artifacts_dir) / "audio.mp3")
        
class MockAudioTranscribePlugin(PluginBase):
    async def run(self, context):
        context["transcript"] = "Mock transcript"
        context["segments"] = [{"start": 0, "end": 10, "text": "Mock segment"}]
        
class MockSummarizerPlugin(PluginBase):
    async def run(self, context):
        context["summary"] = "Mock summary"
        context["key_points"] = ["Mock point 1", "Mock point 2"]
        context["themes"] = [{"title": "Mock theme", "description": "Mock description"}]
        
class MockOverviewPlugin(PluginBase):
    async def run(self, context):
        context["overview"] = "Mock overview"
        context["key_questions"] = ["Mock question 1", "Mock question 2"]
        
class MockChapterDetectPlugin(PluginBase):
    async def run(self, context):
        context["chapters"] = [
            {
                "title": "Mock chapter 1",
                "start": 0,
                "end": 10,
                "summary": "Mock chapter summary"
            }
        ]
        
class MockContentQAPlugin(PluginBase):
    async def run(self, context):
        context["qa_pairs"] = [
            {
                "question": "Mock question",
                "answer": "Mock answer",
                "type": "multiple_choice",
                "options": ["A", "B", "C"]
            }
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
    context = AVCTContext(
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