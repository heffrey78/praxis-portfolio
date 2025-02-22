import pytest
from pathlib import Path
import json
from src.core.context import PraxisContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.transform.multi_audio_extract import MultiAudioExtractPlugin

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with video paths."""
    context = PraxisContext("test_task", artifact_manager=artifact_manager)
    context["video_paths"] = [
        str(Path(artifact_manager.base_dir) / "video1.mp4"),
        str(Path(artifact_manager.base_dir) / "video2.mp4")
    ]
    return context

@pytest.mark.asyncio
async def test_multi_audio_extract_single_video(artifact_manager, context):
    """Test extracting audio from a single video."""
    context["video_paths"] = [context["video_paths"][0]]  # Just use first video
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    await plugin.run(context)
    
    assert "audio_paths" in context
    assert len(context["audio_paths"]) == 1
    assert Path(context["audio_paths"][0]).exists()
    
    assert "audio_metadata" in context
    assert context["audio_metadata"]["processed_videos"] == 1
    assert len(context["audio_metadata"]["audio_files"]) == 1

@pytest.mark.asyncio
async def test_multi_audio_extract_multiple_videos(artifact_manager, context):
    """Test extracting audio from multiple videos."""
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    await plugin.run(context)
    
    assert "audio_paths" in context
    assert len(context["audio_paths"]) == 2
    for path in context["audio_paths"]:
        assert Path(path).exists()
    
    assert "audio_metadata" in context
    assert context["audio_metadata"]["processed_videos"] == 2
    assert len(context["audio_metadata"]["audio_files"]) == 2

@pytest.mark.asyncio
async def test_multi_audio_extract_missing_videos(artifact_manager):
    """Test handling missing video_paths in context."""
    context = PraxisContext("test_task", artifact_manager=artifact_manager)
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    with pytest.raises(ValueError, match="Missing required inputs: \\['video_paths'\\]"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_audio_extract_empty_videos(artifact_manager, context):
    """Test handling empty video_paths list."""
    context["video_paths"] = []
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    with pytest.raises(ValueError, match="No video paths provided"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_audio_extract_custom_format(artifact_manager, context):
    """Test extracting audio with custom format."""
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={
            "mock_mode": True,
            "format": "wav"
        }
    )
    
    await plugin.run(context)
    
    assert "audio_paths" in context
    assert len(context["audio_paths"]) == 2
    assert all(path.endswith(".wav") for path in context["audio_paths"])

@pytest.mark.asyncio
async def test_multi_audio_extract_metadata_file(artifact_manager, context):
    """Test that metadata is saved as a JSON file."""
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    # Mock the save_artifact method
    async def mock_save_artifact(task_id, filename, content, content_type=None, subdir=None):
        metadata_path = Path(context.artifacts_dir) / filename
        metadata_path.write_text(content)
        return metadata_path
    
    artifact_manager.save_artifact = mock_save_artifact
    
    await plugin.run(context)
    
    metadata_path = Path(context.artifacts_dir) / "multi_audio_metadata.json"
    assert metadata_path.exists()
    
    with open(metadata_path) as f:
        metadata = json.load(f)
    
    assert metadata["processed_videos"] == 2
    assert len(metadata["audio_files"]) == 2
    for file_meta in metadata["audio_files"]:
        assert "video_index" in file_meta
        assert "video_path" in file_meta 