import pytest
from ..step_registry import StepRegistry
from ..context import AVCTContext
from ..plugins.video_download import VideoDownloadPlugin
import tempfile
from pathlib import Path

def test_registry_registration():
    registry = StepRegistry()
    registry.register_plugin("video_download", VideoDownloadPlugin)
    
    plugin = registry.getPlugin("video_download")
    assert isinstance(plugin, VideoDownloadPlugin)

def test_registry_invalid_plugin():
    registry = StepRegistry()
    
    with pytest.raises(ValueError) as exc_info:
        registry.getPlugin("nonexistent_plugin")
    assert "Plugin nonexistent_plugin not found" in str(exc_info.value)

def test_registry_duplicate_registration():
    registry = StepRegistry()
    registry.register_plugin("video_download", VideoDownloadPlugin)
    
    with pytest.raises(ValueError) as exc_info:
        registry.register_plugin("video_download", VideoDownloadPlugin)
    assert "already registered" in str(exc_info.value)

@pytest.mark.asyncio
async def test_video_downloader_plugin():
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        context["video_url"] = "https://example.com/video.mp4"
        
        plugin = VideoDownloadPlugin(mock_mode=True)
        await plugin.run(context)
        
        assert "video_path" in context
        assert context["video_path"].endswith(".mp4")

@pytest.mark.asyncio
async def test_video_downloader_missing_requirements():
    with tempfile.TemporaryDirectory() as temp_dir:
        context = AVCTContext(task_id="test_task", artifacts_dir=temp_dir)
        plugin = VideoDownloadPlugin(mock_mode=True)
        
        with pytest.raises(ValueError) as exc_info:
            await plugin.run(context)
        assert "No video URL provided" in str(exc_info.value) 