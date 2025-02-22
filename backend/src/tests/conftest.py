import pytest
import tempfile
import shutil
import json
from datetime import datetime, UTC
from pathlib import Path
import httpx
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition, StepConfig
from src.plugins.plugin_base import PluginBase
from src.main import app

@pytest.fixture(autouse=True)
def cleanup_artifacts():
    """Clean up test-created contents in the artifacts directory while preserving existing content."""
    artifacts_dir = Path(__file__).parent.parent.parent / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    
    # Record the current time - we'll only clean up tasks created after this
    test_start_time = datetime.now(UTC).isoformat()
    
    # Load existing task history
    history_file = artifacts_dir / "task_history.json"
    if not history_file.exists():
        history_file.write_text('{"tasks": {}}')
    
    with open(history_file, 'r') as f:
        existing_history = json.load(f)
    
    yield
    
    # After test: Load current history and identify test-created tasks
    with open(history_file, 'r') as f:
        current_history = json.load(f)
    
    # Find tasks created during the test
    test_tasks = {
        task_id for task_id, task in current_history["tasks"].items()
        if task.get("created_at", "") >= test_start_time
    }
    
    # Remove only the test-created task directories
    for task_id in test_tasks:
        task_dir = artifacts_dir / task_id
        if task_dir.exists():
            shutil.rmtree(task_dir)
    
    # Restore task history to include only non-test tasks
    restored_history = {"tasks": {}}
    for task_id, task in current_history["tasks"].items():
        if task_id not in test_tasks:
            restored_history["tasks"][task_id] = task
    
    # Write back the restored history
    with open(history_file, 'w') as f:
        json.dump(restored_history, f, indent=2)

@pytest.fixture
def temp_artifacts_dir(tmp_path):
    """Create a temporary artifacts directory."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    return artifacts_dir

@pytest.fixture
def container(temp_artifacts_dir):
    """Create a container with temporary artifacts directory."""
    container = DependencyContainer({"artifacts_dir": str(temp_artifacts_dir)})
    
    # Register test plugins
    registry = container.get_step_registry()
    
    class TestPlugin(PluginBase):
        INPUT_TYPES = {"test_input"}
        OUTPUT_TYPES = {"test_output"}
        async def run(self, context):
            context["test"] = "done"
    
    registry.register_plugin("test_plugin", TestPlugin)
    
    # Register test pipelines
    pipeline_registry = container.get_pipeline_registry()
    
    # Basic test pipeline
    test_pipeline = PipelineDefinition(
        id="test_pipeline",
        name="Test Pipeline",
        description="A test pipeline",
        params=[
            ParamDefinition(
                name="test_param",
                required=True,
                description="Test parameter",
                type="string"
            )
        ],
        steps=[
            StepConfig(
                name="test_step",
                plugin="test_plugin",
                depends_on=[]
            )
        ]
    )
    pipeline_registry.register(test_pipeline)
    
    # YouTube basic pipeline
    youtube_basic = PipelineDefinition(
        id="youtube_basic",
        name="YouTube Basic Analysis",
        description="Basic analysis of a YouTube video",
        params=[
            ParamDefinition(
                name="video_url",
                required=True,
                description="YouTube video URL",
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
                name="extract",
                plugin="audio_extract",
                depends_on=["download"]
            ),
            StepConfig(
                name="transcribe",
                plugin="audio_transcribe",
                depends_on=["extract"]
            )
        ]
    )
    pipeline_registry.register(youtube_basic)
    
    return container

@pytest.fixture
def mock_container():
    """Create a container with mock plugins for testing."""
    container = DependencyContainer()
    registry = container.get_step_registry()
    
    # Clear existing plugins
    registry._plugins.clear()
    
    # Register mock plugins
    class MockVideoDownloadPlugin(PluginBase):
        INPUT_TYPES = {"video_url"}
        OUTPUT_TYPES = {"video_file"}
        TYPE_DESCRIPTIONS = {
            "video_url": "URL of the video to download",
            "video_file": "Downloaded video file"
        }
        
        async def create_mock_video(self) -> str:
            return "mock_video.mp4"
        
        async def run(self, context):
            context["video_file"] = await self.create_mock_video()
    
    class MockAudioExtractPlugin(PluginBase):
        INPUT_TYPES = {"video_file"}
        OUTPUT_TYPES = {"audio_file"}
        TYPE_DESCRIPTIONS = {
            "video_file": "Video file to extract audio from",
            "audio_file": "Extracted audio file"
        }
        
        async def create_mock_audio(self) -> str:
            return "mock_audio.wav"
        
        async def run(self, context):
            context["audio_file"] = await self.create_mock_audio()
    
    class MockAudioTranscribePlugin(PluginBase):
        INPUT_TYPES = {"audio_file"}
        OUTPUT_TYPES = {"transcript"}
        TYPE_DESCRIPTIONS = {
            "audio_file": "Audio file to transcribe",
            "transcript": "Generated transcript text"
        }
        
        async def create_mock_transcript(self) -> str:
            return "mock transcript"
        
        async def run(self, context):
            context["transcript"] = await self.create_mock_transcript()
    
    class MockContentSummarizePlugin(PluginBase):
        INPUT_TYPES = {"transcript"}
        OUTPUT_TYPES = {"summary"}
        TYPE_DESCRIPTIONS = {
            "transcript": "Transcript text to summarize",
            "summary": "Generated summary"
        }
        
        async def create_mock_summary(self) -> str:
            return "mock summary"
        
        async def run(self, context):
            context["summary"] = await self.create_mock_summary()
    
    registry.register_plugin("mock_video_download", MockVideoDownloadPlugin)
    registry.register_plugin("mock_audio_extract", MockAudioExtractPlugin)
    registry.register_plugin("mock_audio_transcribe", MockAudioTranscribePlugin)
    registry.register_plugin("mock_content_summarize", MockContentSummarizePlugin)
    
    return container

@pytest.fixture
async def test_client():
    """Create a FastAPI test client."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
        yield client 