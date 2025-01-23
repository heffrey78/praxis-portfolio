import pytest
from ..dag_executor import DAGExecutor
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_downloader import VideoDownloaderPlugin
from ..plugins.audio_extractor import AudioExtractorPlugin
from ..step_config import StepConfig

def test_dag_executor_single_step():
    registry = StepRegistry()
    registry.register_plugin("video_downloader", VideoDownloaderPlugin)
    
    executor = DAGExecutor()
    context = AVCTContext()
    context["video_url"] = "https://example.com/video.mp4"
    
    steps = [
        StepConfig(name="download", plugin="video_downloader", depends_on=[])
    ]
    
    executor.executeDAG(steps, registry, context)
    assert "video_path" in context
    assert context["video_path"].endswith(".mp4")

def test_dag_executor_multi_step():
    registry = StepRegistry()
    registry.register_plugin("video_downloader", VideoDownloaderPlugin)
    registry.register_plugin("audio_extractor", AudioExtractorPlugin)
    
    executor = DAGExecutor()
    context = AVCTContext()
    context["video_url"] = "https://example.com/video.mp4"
    
    steps = [
        StepConfig(name="download", plugin="video_downloader", depends_on=[]),
        StepConfig(name="extract_audio", plugin="audio_extractor", depends_on=["download"])
    ]
    
    executor.executeDAG(steps, registry, context)
    assert "video_path" in context
    assert "audio_path" in context
    assert context["audio_path"].endswith(".mp3")

def test_dag_executor_cycle_detection():
    registry = StepRegistry()
    steps = [
        StepConfig(name="a", plugin="video_downloader", depends_on=["b"]),
        StepConfig(name="b", plugin="audio_extractor", depends_on=["a"])
    ]
    
    executor = DAGExecutor()
    context = AVCTContext()
    
    with pytest.raises(ValueError) as exc_info:
        executor.executeDAG(steps, registry, context)
    assert "circular dependencies" in str(exc_info.value).lower()

def test_dag_executor_parallel_steps():
    registry = StepRegistry()
    registry.register_plugin("video_downloader", VideoDownloaderPlugin)
    registry.register_plugin("audio_extractor", AudioExtractorPlugin)
    
    executor = DAGExecutor()
    context = AVCTContext()
    context["video_url"] = "https://example.com/video.mp4"
    
    # Two steps that can run in parallel (no dependencies)
    steps = [
        StepConfig(name="download1", plugin="video_downloader", depends_on=[]),
        StepConfig(name="download2", plugin="video_downloader", depends_on=[])
    ]
    
    executor.executeDAG(steps, registry, context)
    assert "video_path" in context 