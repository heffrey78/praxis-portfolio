import pytest
from ..dag_executor import DAGExecutor
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_download import VideoDownloadPlugin
from ..plugins.audio_extract import AudioExtractPlugin
from ..step_config import StepConfig
import tempfile
from pathlib import Path

class MockVideoDownloadPlugin(VideoDownloadPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

class MockAudioExtractPlugin(AudioExtractPlugin):
    def __init__(self):
        super().__init__(mock_mode=True)

@pytest.mark.asyncio
async def test_dag_executor_single_step():
    registry = StepRegistry()
    registry.register_plugin("video_download", MockVideoDownloadPlugin)
    
    executor = DAGExecutor()
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        context["video_url"] = "https://example.com/video.mp4"
        
        steps = [
            StepConfig(name="download", plugin="video_download", depends_on=[])
        ]
        
        await executor.executeDAG(steps, registry, context)
        assert "video_path" in context
        assert context["video_path"].endswith(".mp4")

@pytest.mark.asyncio
async def test_dag_executor_multi_step():
    registry = StepRegistry()
    registry.register_plugin("video_download", MockVideoDownloadPlugin)
    registry.register_plugin("audio_extract", MockAudioExtractPlugin)
    
    executor = DAGExecutor()
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        context["video_url"] = "https://example.com/video.mp4"
        
        steps = [
            StepConfig(name="download", plugin="video_download", depends_on=[]),
            StepConfig(name="extract_audio", plugin="audio_extract", depends_on=["download"])
        ]
        
        await executor.executeDAG(steps, registry, context)
        assert "video_path" in context
        assert "audio_path" in context
        assert context["audio_path"].endswith(".mp3")

@pytest.mark.asyncio
async def test_dag_executor_cycle_detection():
    registry = StepRegistry()
    steps = [
        StepConfig(name="a", plugin="video_download", depends_on=["b"]),
        StepConfig(name="b", plugin="audio_extract", depends_on=["a"])
    ]
    
    executor = DAGExecutor()
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        
        with pytest.raises(ValueError) as exc_info:
            await executor.executeDAG(steps, registry, context)
        assert "circular dependencies" in str(exc_info.value).lower()

@pytest.mark.asyncio
async def test_dag_executor_parallel_steps():
    registry = StepRegistry()
    registry.register_plugin("video_download", MockVideoDownloadPlugin)
    registry.register_plugin("audio_extract", MockAudioExtractPlugin)
    
    executor = DAGExecutor()
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        context["video_url"] = "https://example.com/video.mp4"
        
        # Two steps that can run in parallel (no dependencies)
        steps = [
            StepConfig(name="download1", plugin="video_download", depends_on=[]),
            StepConfig(name="download2", plugin="video_download", depends_on=[])
        ]
        
        await executor.executeDAG(steps, registry, context)
        assert "video_path" in context 