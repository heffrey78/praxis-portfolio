import pytest
from pathlib import Path
import json
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.transform.transcripts_merge import TranscriptsMergePlugin

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with partial transcripts."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
    context["partial_transcripts"] = [
        {
            "text": "This is part one.",
            "audio_file": "/path/to/audio1.mp3",
            "index": 0,
            "transcript_path": "/path/to/transcript1.txt"
        },
        {
            "text": "This is part two.",
            "audio_file": "/path/to/audio2.mp3",
            "index": 1,
            "transcript_path": "/path/to/transcript2.txt"
        }
    ]
    return context

@pytest.mark.asyncio
async def test_transcripts_merge_basic(artifact_manager, context):
    """Test basic transcript merging functionality."""
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    await plugin.run(context)
    
    assert "transcript" in context
    assert "transcript_path" in context
    assert "merge_metadata" in context
    
    # Check combined transcript content
    assert "[Part 1]" in context["transcript"]
    assert "[Part 2]" in context["transcript"]
    assert "This is part one." in context["transcript"]
    assert "This is part two." in context["transcript"]
    
    # Verify file was created
    assert Path(context["transcript_path"]).exists()
    with open(context["transcript_path"]) as f:
        content = f.read()
        assert "[Part 1]" in content
        assert "[Part 2]" in content

@pytest.mark.asyncio
async def test_transcripts_merge_single_transcript(artifact_manager, context):
    """Test merging a single transcript."""
    context["partial_transcripts"] = [context["partial_transcripts"][0]]
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    await plugin.run(context)
    
    assert "transcript" in context
    assert "[Part 1]" in context["transcript"]
    assert "This is part one." in context["transcript"]
    assert context["merge_metadata"]["num_transcripts"] == 1

@pytest.mark.asyncio
async def test_transcripts_merge_custom_separator(artifact_manager, context):
    """Test merging with custom separator."""
    custom_separator = "\n=====\n"
    plugin = TranscriptsMergePlugin(
        artifact_manager=artifact_manager,
        config={"separator": custom_separator}
    )
    await plugin.run(context)
    
    assert custom_separator in context["transcript"]
    assert context["transcript"].count(custom_separator) == 1

@pytest.mark.asyncio
async def test_transcripts_merge_missing_transcripts(artifact_manager):
    """Test handling missing partial_transcripts in context."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    
    with pytest.raises(ValueError, match="Missing required inputs: \\['partial_transcripts'\\]"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_transcripts_merge_empty_transcripts(artifact_manager, context):
    """Test handling empty partial_transcripts list."""
    context["partial_transcripts"] = []
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    
    with pytest.raises(ValueError, match="No partial transcripts provided"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_transcripts_merge_metadata_file(artifact_manager, context):
    """Test that metadata is saved as a JSON file."""
    # Mock the save_artifact method
    async def mock_save_artifact(task_id, filename, content, content_type=None, subdir=None, metadata=None):
        metadata_path = Path(context.artifacts_dir) / filename
        metadata_path.write_text(content)
        return metadata_path
    
    artifact_manager.save_artifact = mock_save_artifact
    
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    await plugin.run(context)
    
    metadata_path = Path(context.artifacts_dir) / "merge_metadata.json"
    assert metadata_path.exists()
    
    with open(metadata_path) as f:
        metadata = json.load(f)
    
    assert "num_transcripts" in metadata
    assert "sources" in metadata
    assert len(metadata["sources"]) == len(context["partial_transcripts"])

@pytest.mark.asyncio
async def test_transcripts_merge_out_of_order(artifact_manager, context):
    """Test merging transcripts that are out of order."""
    # Reverse the order of transcripts
    context["partial_transcripts"].reverse()
    
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    await plugin.run(context)
    
    # Should still be in correct order based on index
    lines = context["transcript"].split("\n")
    assert "[Part 1]" in lines[0]
    assert "This is part one." in context["transcript"].split("[Part 2]")[0]

@pytest.mark.asyncio
async def test_transcripts_merge_missing_optional_fields(artifact_manager):
    """Test merging transcripts with missing optional fields."""
    context = PipelineContext("test_task", artifact_manager=artifact_manager)
    context["partial_transcripts"] = [
        {"text": "First part."},
        {"text": "Second part."}
    ]
    
    plugin = TranscriptsMergePlugin(artifact_manager=artifact_manager)
    await plugin.run(context)
    
    assert "transcript" in context
    assert "[Part 1]" in context["transcript"]
    assert "[Part 2]" in context["transcript"]
    assert "First part." in context["transcript"]
    assert "Second part." in context["transcript"] 