import pytest
from ..step_registry import StepRegistry
from ..plugins.video_downloader import VideoDownloaderPlugin
from ..context import AVCTContext
from ..plugin_base import PluginBase

def test_registry_registration():
    registry = StepRegistry()
    registry.register_plugin("video_downloader", VideoDownloaderPlugin)
    assert "video_downloader" in registry.list_plugins()

def test_registry_invalid_plugin():
    registry = StepRegistry()
    with pytest.raises(TypeError):
        registry.register_plugin("invalid", object)  # Not a PluginBase subclass

def test_registry_duplicate_registration():
    registry = StepRegistry()
    registry.register_plugin("video_downloader", VideoDownloaderPlugin)
    with pytest.raises(ValueError):
        registry.register_plugin("video_downloader", VideoDownloaderPlugin)

def test_video_downloader_plugin():
    context = AVCTContext()
    context["video_url"] = "https://example.com/video.mp4"
    
    plugin = VideoDownloaderPlugin()
    plugin.run(context)
    
    assert "video_path" in context
    assert context["video_path"].endswith(".mp4")

def test_video_downloader_missing_requirements():
    context = AVCTContext()
    plugin = VideoDownloaderPlugin()
    
    with pytest.raises(ValueError) as exc_info:
        plugin.run(context)
    assert "Missing required inputs" in str(exc_info.value)
    assert "video_url" in str(exc_info.value) 