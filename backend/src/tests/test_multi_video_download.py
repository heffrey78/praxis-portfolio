import pytest
from pathlib import Path
import json

from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.source.multi_video_download import MultiVideoDownloadPlugin

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with output directory."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
    context["output_dir"] = str(artifact_manager.base_dir)
    return context

@pytest.mark.asyncio
async def test_multi_video_download_single_url(context):
    """Test downloading a single video URL."""
    plugin = MultiVideoDownloadPlugin(config={"mock_mode": True})
    context["video_urls"] = ["https://youtube.com/watch?v=test1"]
    
    await plugin.run(context)
    
    assert "video_paths" in context
    assert len(context["video_paths"]) == 1
    assert Path(context["video_paths"][0]).exists()
    assert len(context["video_metadata"]) == 1

@pytest.mark.asyncio
async def test_multi_video_download_multiple_urls(context):
    """Test downloading multiple video URLs."""
    plugin = MultiVideoDownloadPlugin(config={"mock_mode": True})
    context["video_urls"] = [
        "https://youtube.com/watch?v=test1",
        "https://youtube.com/watch?v=test2"
    ]
    
    await plugin.run(context)
    
    assert "video_paths" in context
    assert len(context["video_paths"]) == 2
    for path in context["video_paths"]:
        assert Path(path).exists()
    assert len(context["video_metadata"]) == 2

@pytest.mark.asyncio
async def test_multi_video_download_comma_string(context):
    """Test downloading videos from a comma-separated string."""
    plugin = MultiVideoDownloadPlugin(config={"mock_mode": True})
    context["video_urls"] = "https://youtube.com/watch?v=test1, https://youtube.com/watch?v=test2"
    
    await plugin.run(context)
    
    assert "video_paths" in context
    assert len(context["video_paths"]) == 2
    for path in context["video_paths"]:
        assert Path(path).exists()
    assert len(context["video_metadata"]) == 2

@pytest.mark.asyncio
async def test_multi_video_download_missing_urls(context):
    """Test that plugin raises error when video_urls is missing."""
    plugin = MultiVideoDownloadPlugin(config={"mock_mode": True})
    
    with pytest.raises(ValueError):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_video_download_empty_urls(context):
    """Test handling of empty URL list."""
    plugin = MultiVideoDownloadPlugin(config={"mock_mode": True})
    context["video_urls"] = []
    
    with pytest.raises(ValueError, match="video_urls cannot be empty"):
        await plugin.run(context) 