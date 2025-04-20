import pytest
from pathlib import Path
import json
from unittest.mock import patch, AsyncMock
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.transform.multi_audio_extract import MultiAudioExtractPlugin, MultiExtractResult

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with video paths."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
    
    # Create mock video files
    video_paths = []
    for i in range(2):
        video_path = Path(artifact_manager.base_dir) / f"video{i+1}.mp4"
        video_path.touch()  # Create an empty file
        video_paths.append(str(video_path))
    
    context["video_paths"] = video_paths
    return context

@pytest.fixture
def mock_extract_result(context):
    """Create mock extraction results."""
    artifacts_dir = context.artifacts_dir
    
    # Create mock audio files
    audio_paths = []
    for i, video_path in enumerate(context["video_paths"]):
        audio_path = Path(artifacts_dir) / f"audio{i+1}.mp3"
        audio_path.touch()  # Create empty audio file
        audio_paths.append(str(audio_path))
    
    return MultiExtractResult(
        audio_paths=audio_paths,
        metadata={
            "total_videos": len(context["video_paths"]),
            "successful_extractions": len(audio_paths),
            "failed_extractions": [],
            "processing_time": 0.1,
            "timestamp": "2023-01-01T00:00:00.000000"
        }
    )

@pytest.mark.asyncio
async def test_multi_audio_extract_single_video(artifact_manager, context, mock_extract_result):
    """Test extracting audio from a single video."""
    context["video_paths"] = [context["video_paths"][0]]  # Just use first video
    mock_extract_result.audio_paths = [mock_extract_result.audio_paths[0]]  # Just use first audio
    mock_extract_result.metadata["total_videos"] = 1
    mock_extract_result.metadata["successful_extractions"] = 1
    
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    # Mock the extract_multiple_audio function
    with patch('src.plugins.transform.multi_audio_extract.extract_multiple_audio', 
               new=AsyncMock(return_value=mock_extract_result)):
        await plugin.run(context)
    
    # Assert that the output context contains the expected keys
    assert "audio_files" in context
    assert "audio_metadata" in context
    
    # Assert the number of extracted audio files
    assert len(context["audio_files"]) == 1
    
    # Assert specific metadata (optional)
    assert context["audio_metadata"]["total_videos"] == 1
    assert context["audio_metadata"]["successful_extractions"] == 1

@pytest.mark.asyncio
async def test_multi_audio_extract_multiple_videos(artifact_manager, context, mock_extract_result):
    """Test extracting audio from multiple videos."""
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    # Mock the extract_multiple_audio function
    with patch('src.plugins.transform.multi_audio_extract.extract_multiple_audio', 
               new=AsyncMock(return_value=mock_extract_result)):
        await plugin.run(context)
    
    # Assert that the output context contains the expected keys
    assert "audio_files" in context
    assert "audio_metadata" in context
    
    # Assert the number of extracted audio files
    assert len(context["audio_files"]) == 2
    
    # Assert specific metadata (optional)
    assert context["audio_metadata"]["total_videos"] == 2
    assert context["audio_metadata"]["successful_extractions"] == 2

@pytest.mark.asyncio
async def test_multi_audio_extract_missing_videos(artifact_manager):
    """Test handling missing video_paths in context."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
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
async def test_multi_audio_extract_custom_format(artifact_manager, context, mock_extract_result):
    """Test extracting audio with custom format."""
    # Update mock result to use wav format
    mock_extract_result.audio_paths = [
        path.replace('.mp3', '.wav') for path in mock_extract_result.audio_paths
    ]
    
    # Create the actual wav files
    for path in mock_extract_result.audio_paths:
        Path(path).touch()
    
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={
            "mock_mode": True,
            "format": "wav"
        }
    )
    
    # Mock the extract_multiple_audio function
    with patch('src.plugins.transform.multi_audio_extract.extract_multiple_audio', 
               new=AsyncMock(return_value=mock_extract_result)):
        await plugin.run(context)
    
    # Assert that the output context contains the expected keys
    assert "audio_files" in context
    assert "audio_metadata" in context
    
    # Assert the number of extracted audio files
    assert len(context["audio_files"]) == 2
    
    # Assert file extension matches custom format
    assert all(Path(f).suffix == ".wav" for f in context["audio_files"])

@pytest.mark.asyncio
async def test_multi_audio_extract_metadata_file(artifact_manager, context, mock_extract_result):
    """Test that metadata is saved as a JSON file."""
    plugin = MultiAudioExtractPlugin(
        artifact_manager=artifact_manager,
        config={"mock_mode": True}
    )
    
    # Mock the save_artifact method
    async def mock_save_artifact(task_id, filename, content, content_type=None, subdir=None, metadata=None):
        metadata_path = Path(context.artifacts_dir) / filename
        metadata_path.write_text(content)
        return metadata_path
    
    artifact_manager.save_artifact = mock_save_artifact
    
    # Mock the extract_multiple_audio function
    with patch('src.plugins.transform.multi_audio_extract.extract_multiple_audio', 
               new=AsyncMock(return_value=mock_extract_result)):
        await plugin.run(context)
    
        metadata_path = Path(context.artifacts_dir) / "multi_audio_metadata.json"
        assert metadata_path.exists()
    
        with open(metadata_path) as f:
            metadata = json.load(f)
    
        assert metadata["successful_extractions"] == 2
        assert metadata["total_videos"] == 2
        assert len(metadata["failed_extractions"]) == 0
        assert "processing_time" in metadata
        assert "timestamp" in metadata 