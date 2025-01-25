import pytest
from pathlib import Path
import json
from unittest.mock import Mock, patch
from avct.core.context import AVCTContext
from avct.core.artifact_manager import ArtifactManager
from avct.plugins.transform.multi_audio_transcribe import MultiAudioTranscribePlugin

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with audio paths."""
    context = AVCTContext("test_task", artifact_manager=artifact_manager)
    context["audio_paths"] = [
        str(Path(artifact_manager.base_dir) / "audio1.mp3"),
        str(Path(artifact_manager.base_dir) / "audio2.mp3")
    ]
    return context

@pytest.fixture
def mock_whisper_result():
    """Create a mock whisper transcription result."""
    return {
        "text": "This is a test transcription.",
        "segments": [
            {"start": 0, "end": 2, "text": "This is"},
            {"start": 2, "end": 4, "text": "a test transcription."}
        ]
    }

@pytest.mark.asyncio
async def test_multi_audio_transcribe_single_file(artifact_manager, context, mock_whisper_result):
    """Test transcribing a single audio file."""
    context["audio_paths"] = [context["audio_paths"][0]]  # Just use first audio file
    
    with patch("whisper.load_model") as mock_load_model:
        mock_model = Mock()
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
        await plugin.run(context)
        
        assert "partial_transcripts" in context
        assert len(context["partial_transcripts"]) == 1
        assert context["partial_transcripts"][0]["text"] == mock_whisper_result["text"]
        assert "transcript_path" in context["partial_transcripts"][0]
        assert Path(context["partial_transcripts"][0]["transcript_path"]).exists()

@pytest.mark.asyncio
async def test_multi_audio_transcribe_multiple_files(artifact_manager, context, mock_whisper_result):
    """Test transcribing multiple audio files."""
    with patch("whisper.load_model") as mock_load_model:
        mock_model = Mock()
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
        await plugin.run(context)
        
        assert "partial_transcripts" in context
        assert len(context["partial_transcripts"]) == 2
        for transcript in context["partial_transcripts"]:
            assert transcript["text"] == mock_whisper_result["text"]
            assert "transcript_path" in transcript
            assert Path(transcript["transcript_path"]).exists()

@pytest.mark.asyncio
async def test_multi_audio_transcribe_missing_audio_paths(artifact_manager):
    """Test handling missing audio_paths in context."""
    context = AVCTContext("test_task", artifact_manager=artifact_manager)
    plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
    
    with pytest.raises(ValueError, match="Missing required inputs: \\['audio_paths'\\]"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_audio_transcribe_empty_audio_paths(artifact_manager, context):
    """Test handling empty audio_paths list."""
    context["audio_paths"] = []
    plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
    
    with pytest.raises(ValueError, match="No audio paths provided"):
        await plugin.run(context)

@pytest.mark.asyncio
async def test_multi_audio_transcribe_custom_model(artifact_manager, context, mock_whisper_result):
    """Test transcribing with custom Whisper model."""
    with patch("whisper.load_model") as mock_load_model:
        mock_model = Mock()
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        plugin = MultiAudioTranscribePlugin(
            artifact_manager=artifact_manager,
            config={"model_name": "large"}
        )
        await plugin.run(context)
        
        mock_load_model.assert_called_once_with("large")
        assert "transcription_metadata" in context
        assert context["transcription_metadata"]["model"] == "large"

@pytest.mark.asyncio
async def test_multi_audio_transcribe_metadata_file(artifact_manager, context, mock_whisper_result):
    """Test that metadata is saved as a JSON file."""
    with patch("whisper.load_model") as mock_load_model:
        mock_model = Mock()
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model
        
        plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
        await plugin.run(context)
        
        metadata_path = Path(context.artifacts_dir) / "multi_transcription_metadata.json"
        assert metadata_path.exists()
        
        with open(metadata_path) as f:
            metadata = json.load(f)
        
        assert metadata["processed_files"] == 2
        assert metadata["model"] == "base"
        assert len(metadata["transcripts"]) == 2
        for transcript in metadata["transcripts"]:
            assert "text" in transcript
            assert "audio_file" in transcript
            assert "segments" in transcript
            assert "index" in transcript
            assert "transcript_path" in transcript

@pytest.mark.asyncio
async def test_multi_audio_transcribe_whisper_error(artifact_manager, context):
    """Test handling Whisper transcription errors."""
    with patch("whisper.load_model") as mock_load_model:
        mock_model = Mock()
        mock_model.transcribe.side_effect = Exception("Whisper error")
        mock_load_model.return_value = mock_model
        
        plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
        
        with pytest.raises(RuntimeError, match="Multi-audio transcription failed"):
            await plugin.run(context) 