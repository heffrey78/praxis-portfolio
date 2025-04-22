from typing import Dict, Any
import json
from pathlib import Path
import asyncio
import logging

from src.plugins.transform.audio_transcribe.types import TranscribeConfig, TranscribeResult

logger = logging.getLogger(__name__)

def format_timestamp(seconds: float) -> str:
    """Format timestamp in HH:MM:SS format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

async def create_mock_transcript(config: TranscribeConfig) -> TranscribeResult:
    """Create a mock transcript for testing."""
    text = f"This is a mock transcript for {Path(config.audio_path).name}"
    segments = [
        {"start": 0, "end": 10, "text": "This is a mock segment"},
        {"start": 10, "end": 20, "text": "This is another mock segment"}
    ]
    
    transcript_path = str(Path(config.output_dir) / "transcript.txt")
    segments_path = str(Path(config.output_dir) / "segments.json")
    
    metadata = {
        "source": "mock",
        "model": config.model,
        "language": config.language,
        "duration": 20.0
    }
    
    return TranscribeResult(
        text=text,
        timestamped_transcript=text,
        segments=segments,
        transcript_path=transcript_path,
        segments_path=segments_path,
        metadata=metadata
    )

def transcribe_audio_data(config: TranscribeConfig, model: Any) -> TranscribeResult:
    """Transcribe audio using Whisper model."""
    # Removed output_dir and path generation - saving is handled by the plugin
    # output_dir = Path(config.output_dir)
    # output_dir.mkdir(parents=True, exist_ok=True)
    # transcript_path = output_dir / "transcript.txt"
    # segments_path = output_dir / "segments.json"

    # Run transcription
    result = model.transcribe(str(config.audio_path))
    
    # Convert Whisper segments to our format
    segments = [
        {
            "start": segment["start"],
            "end": segment["end"],
            "text": segment["text"].strip() # Ensure text is stripped
        }
        for segment in result["segments"]
    ]
    
    # Format transcript with timestamps
    transcript_lines = []
    plain_lines = []
    for segment in segments:
        # Use integer start time for timestamp consistency
        start_seconds = int(segment["start"])
        timestamp = format_timestamp(start_seconds)
        transcript_lines.append(f"[{timestamp}] {segment['text']}")
        plain_lines.append(segment["text"])
    
    timestamped_transcript = "\n".join(transcript_lines)
    plain_text = "\n".join(plain_lines)
    
    # Remove direct file writing
    # transcript_path.write_text(timestamped_transcript)
    # segments_path.write_text(json.dumps(segments, indent=2))
    
    return TranscribeResult(
        text=plain_text,
        timestamped_transcript=timestamped_transcript,
        segments=segments,
        # Remove paths from result - they are determined by save_artifact
        transcript_path="", 
        segments_path="",
        metadata={
            "source": "whisper",
            "model": config.model,
            "language": result.get("language", config.language), # Get detected language
            "duration": result.get("duration", 0.0)
        }
    )

def update_context(result: TranscribeResult) -> Dict[str, Any]:
    """Update context with transcription results."""
    return {
        "transcript": result.text,
        "timestamped_transcript": result.timestamped_transcript,
        "segments": result.segments,
        "transcript_path": result.transcript_path,
        "segments_path": result.segments_path,
        "metadata": result.metadata
    } 