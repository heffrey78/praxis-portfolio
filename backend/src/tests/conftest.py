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
import os
import warnings

# Configure pytest to filter common warnings
def pytest_configure(config):
    """Configure pytest with custom settings including warning filters."""
    
    # Create categories of warnings for better organization
    
    # 1. External dependency warnings we can't fix directly
    # These come from FastAPI, starlette, and other libraries
    warnings.filterwarnings(
        "ignore",
        message=".*general_plain_validator_function.*",
        category=DeprecationWarning
    )
    warnings.filterwarnings(
        "ignore",
        message=".*Please use `import python_multipart`.*",
        category=PendingDeprecationWarning
    )
    
    # 2. SWIG-related warnings from C extensions
    warnings.filterwarnings(
        "ignore",
        message=".*builtin type SwigPyObject has no __module__ attribute.*",
        category=DeprecationWarning
    )
    warnings.filterwarnings(
        "ignore", 
        message=".*builtin type SwigPyPacked has no __module__ attribute.*",
        category=DeprecationWarning
    )
    warnings.filterwarnings(
        "ignore",
        message=".*builtin type swigvarlink has no __module__ attribute.*",
        category=DeprecationWarning
    )
    
    # 3. Note: We're NOT filtering our own code's warnings
    # This is important because these should be fixed properly
    # Any Pydantic warnings with 'Field' in our own code should be fixed!
    
    # Add a comment explaining our approach to warnings
    """
    Note on warning handling strategy:
    
    1. We only filter warnings from third-party libraries that we can't fix directly
    2. We DO NOT filter warnings from our own code - these should be fixed properly
    3. For Pydantic Field warnings and others in our code, the proper fixes are:
       - Replace 'example=' with 'json_schema_extra={"example": value}'
       - Replace 'min_items/max_items' with 'min_length/max_length'
       - Replace 'class Config' with 'model_config = ConfigDict(...)'
    """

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
    artifacts_dir.mkdir(exist_ok=True)
    return artifacts_dir

@pytest.fixture
def test_artifacts_dir(tmp_path):
    """Create a temporary directory for test artifacts."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True)
    yield artifacts_dir
    # Cleanup
    if artifacts_dir.exists():
        shutil.rmtree(artifacts_dir)

@pytest.fixture
def container(test_artifacts_dir):
    """Create a DependencyContainer with test configuration."""
    config = {
        "artifacts_dir": str(test_artifacts_dir),
        "openai_api_key": "test_key"
    }
    container = DependencyContainer(config)
    yield container

@pytest.fixture(autouse=True)
def cleanup_task_history(container):
    """Ensure task history is clean before each test."""
    task_manager = container.get_task_manager()
    if task_manager.history_file.exists():
        task_manager.history_file.write_text('{"tasks": {}}')
    yield
    # Cleanup after test
    if task_manager.history_file.exists():
        task_manager.history_file.write_text('{"tasks": {}}')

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