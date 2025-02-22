import pytest
from pathlib import Path
import json
from unittest.mock import Mock, patch, mock_open
from src.core.context import PraxisContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.transform.multi_audio_transcribe import MultiAudioTranscribePlugin
from src.plugins.transform.multi_audio_transcribe import process_multiple_audio_files, TranscribeResult

@pytest.fixture
def artifact_manager(tmp_path):
    """Create a test artifact manager."""
    return ArtifactManager(tmp_path)

@pytest.fixture
def context(artifact_manager):
    """Create a test context with audio paths."""
    context = PraxisContext("test_task", artifact_manager=artifact_manager)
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
    context = PraxisContext("test_task", artifact_manager=artifact_manager)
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
    with patch("whisper.load_model") as mock_load_model, \
         patch("src.plugins.transform.multi_audio_transcribe.process_multiple_audio_files") as mock_process, \
         patch.object(artifact_manager, "save_artifact") as mock_save:
        mock_model = Mock()
        mock_model.transcribe.return_value = mock_whisper_result
        mock_load_model.return_value = mock_model

        # Set up mock save_artifact to return a path
        mock_save.return_value = Path(context.artifacts_dir) / "multi_transcription_metadata.json"

        # Set up mock process function
        mock_process.return_value = TranscribeResult(
            partial_transcripts=[
                {
                    "text": "Test transcript 1",
                    "audio_file": "test_audio_1.mp3",
                    "segments": mock_whisper_result["segments"],
                    "index": 0,
                    "transcript_path": "transcript_0.txt"
                },
                {
                    "text": "Test transcript 2",
                    "audio_file": "test_audio_2.mp3",
                    "segments": mock_whisper_result["segments"],
                    "index": 1,
                    "transcript_path": "transcript_1.txt"
                }
            ],
            metadata={
                "processed_files": 2,
                "model": "test-model",
                "transcripts": [
                    {"text": "Test transcript 1", "audio_file": "test_audio_1.mp3"},
                    {"text": "Test transcript 2", "audio_file": "test_audio_2.mp3"}
                ]
            }
        )

        # Set up required audio paths in context
        context["audio_paths"] = ["test_audio_1.mp3", "test_audio_2.mp3"]

        plugin = MultiAudioTranscribePlugin(artifact_manager=artifact_manager)
        await plugin.run(context)

        # Verify save_artifact was called with correct arguments
        mock_save.assert_called_once()
        args = mock_save.call_args[0]
        assert args[0] == context.task_id  # task_id
        assert args[1] == "multi_transcription_metadata.json"  # filename
        metadata = json.loads(args[2])  # content
        assert metadata["processed_files"] == 2
        assert metadata["model"] == "test-model"
        assert len(metadata["transcripts"]) == 2
        for transcript in metadata["transcripts"]:
            assert "text" in transcript
            assert "audio_file" in transcript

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