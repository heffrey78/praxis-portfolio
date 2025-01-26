"""Tests for the PipelineBuilder class."""
from typing import Set, Dict, Any
import pytest
from avct.core.pipeline_builder import PipelineBuilder
from avct.plugins.plugin_base import PluginBase

# Mock plugins for testing
class NoInputPlugin(PluginBase):
    INPUT_TYPES: Set[str] = set()  # Source plugin
    OUTPUT_TYPES = {"raw_data"}

class NoOutputPlugin(PluginBase):
    INPUT_TYPES = {"processed_data"}  # Sink plugin
    OUTPUT_TYPES: Set[str] = set()

class MockVideoDownloadPlugin(PluginBase):
    INPUT_TYPES = {"video_url"}
    OUTPUT_TYPES = {"video_file", "video_metadata"}
    TYPE_DESCRIPTIONS = {
        "video_url": "URL of the video to download",
        "video_file": "Downloaded video file",
        "video_metadata": "Metadata about the downloaded video"
    }
    
    async def create_mock_video(self) -> Dict[str, Any]:
        return {
            "path": "mock_video.mp4",
            "metadata": {
                "title": "Mock Video",
                "duration": 120
            }
        }
    
    async def run(self, context):
        result = await self.create_mock_video()
        context["video_path"] = result["path"]
        context["video_metadata"] = result["metadata"]

class MockAudioExtractPlugin(PluginBase):
    INPUT_TYPES = {"video_file"}
    OUTPUT_TYPES = {"audio_file", "audio_metadata"}
    TYPE_DESCRIPTIONS = {
        "video_file": "Video file to extract audio from",
        "audio_file": "Extracted audio file",
        "audio_metadata": "Metadata about the extracted audio"
    }
    
    async def create_mock_audio(self) -> Dict[str, Any]:
        return {
            "path": "mock_audio.mp3",
            "metadata": {
                "duration": 120,
                "format": "mp3"
            }
        }
    
    async def run(self, context):
        result = await self.create_mock_audio()
        context["audio_path"] = result["path"]
        context["audio_metadata"] = result["metadata"]

class MockAudioTranscribePlugin(PluginBase):
    INPUT_TYPES = {"audio_file"}
    OUTPUT_TYPES = {"transcript", "transcription_metadata"}
    TYPE_DESCRIPTIONS = {
        "audio_file": "Audio file to transcribe",
        "transcript": "Generated transcript text",
        "transcription_metadata": "Metadata about the transcription"
    }
    
    async def create_mock_transcript(self) -> Dict[str, Any]:
        return {
            "transcript": "This is a mock transcript.",
            "metadata": {
                "duration": 120,
                "word_count": 50
            }
        }
    
    async def run(self, context):
        result = await self.create_mock_transcript()
        context["transcript"] = result["transcript"]
        context["transcription_metadata"] = result["metadata"]

class MockContentSummarizePlugin(PluginBase):
    INPUT_TYPES = {"transcript"}
    OUTPUT_TYPES = {"summary", "key_points", "themes"}
    TYPE_DESCRIPTIONS = {
        "transcript": "Transcript text to summarize",
        "summary": "Generated summary",
        "key_points": "Key points from the content",
        "themes": "Main themes identified"
    }
    
    async def create_mock_summary(self) -> Dict[str, Any]:
        return {
            "summary": "This is a mock summary.",
            "key_points": ["Point 1", "Point 2"],
            "themes": ["Theme 1", "Theme 2"]
        }
    
    async def run(self, context):
        result = await self.create_mock_summary()
        context["summary"] = result["summary"]
        context["key_points"] = result["key_points"]
        context["themes"] = result["themes"]

@pytest.fixture
def builder():
    """Create a PipelineBuilder with mock plugins registered."""
    builder = PipelineBuilder()
    builder.register_plugin("no_input", NoInputPlugin)
    builder.register_plugin("no_output", NoOutputPlugin)
    builder.register_plugin("video_download", MockVideoDownloadPlugin)
    builder.register_plugin("audio_extract", MockAudioExtractPlugin)
    builder.register_plugin("audio_transcribe", MockAudioTranscribePlugin)
    builder.register_plugin("content_summarize", MockContentSummarizePlugin)
    return builder

def test_register_plugin(builder):
    """Test plugin registration and graph building."""
    # Check that plugins were registered
    assert len(builder.plugins) == 6
    assert "video_download" in builder.plugins
    
    # Check that edges were created based on type compatibility
    plugin = builder.plugins["video_download"]
    assert "video_url" in plugin.input_types
    assert "video_file" in plugin.output_types
    assert "video_metadata" in plugin.output_types

def test_find_source_plugins(builder):
    """Test finding plugins that don't require any input."""
    sources = builder.find_source_plugins()
    assert sources == {"no_input"}

def test_find_sink_plugins(builder):
    """Test finding plugins that don't produce any output."""
    sinks = builder.find_sink_plugins()
    assert sinks == {"no_output"}

def test_get_all_types(builder):
    """Test getting all input and output types."""
    input_types = builder.get_all_input_types()
    output_types = builder.get_all_output_types()
    
    assert "video_url" in input_types
    assert "video_file" in input_types
    assert "audio_file" in input_types
    
    assert "video_file" in output_types
    assert "video_metadata" in output_types
    assert "audio_file" in output_types
    assert "transcript" in output_types

def test_find_path_single_output(builder):
    """Test finding a path for a single output type."""
    path = builder.find_path("video_url", {"summary"})
    assert path == ["video_download", "audio_extract", "audio_transcribe", "content_summarize"]

def test_find_path_multiple_outputs(builder):
    """Test finding a path that produces multiple output types."""
    path = builder.find_path("video_url", {"video_metadata", "audio_metadata"})
    assert path == ["video_download", "audio_extract"]

def test_find_path_no_path(builder):
    """Test finding path when no valid path exists."""
    path = builder.find_path("video_url", {"nonexistent_type"})
    assert path is None

def test_build_pipeline_single_output(builder):
    """Test building a pipeline for a single output."""
    pipeline = builder.build_pipeline("video_url", {"summary"})
    assert pipeline is not None
    assert len(pipeline.steps) == 4
    assert [step.plugin for step in pipeline.steps] == [
        "video_download",
        "audio_extract", 
        "audio_transcribe",
        "content_summarize"
    ]

def test_build_pipeline_multiple_outputs(builder):
    """Test building a pipeline that produces multiple outputs."""
    pipeline = builder.build_pipeline(
        "video_url", 
        {"video_metadata", "audio_metadata"},
        "test_pipeline"
    )
    assert pipeline is not None
    assert pipeline.id == "test_pipeline"
    assert len(pipeline.steps) == 2
    assert [step.plugin for step in pipeline.steps] == [
        "video_download",
        "audio_extract"
    ]

def test_build_pipeline_no_path(builder):
    """Test building pipeline when no valid path exists."""
    pipeline = builder.build_pipeline("video_url", {"nonexistent_type"})
    assert pipeline is None 