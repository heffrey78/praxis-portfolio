from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict

# Pydantic models for declarative type definitions
class AudioTranscribeInput(BaseModel):
    """Input for audio transcription."""
    audio_path: Union[str, Path] = Field(
        ..., 
        description="Path to audio file",
        examples=["/path/to/audio.mp3"]
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "audio",
            "compatible_with": ["audio_file", "media_path"]
        }
    )

class AudioTranscribeOutput(BaseModel):
    """Output from audio transcription."""
    transcript: str = Field(
        ..., 
        description="Plain transcribed text without timestamps",
        examples=["This is a transcript of the audio."]
    )
    timestamped_transcript: str = Field(
        ..., 
        description="Transcribed text with timestamps",
        examples=["[00:00:01] This is a transcript with timestamps."]
    )
    segments: List[Dict[str, Any]] = Field(
        ..., 
        description="List of timed segments",
        examples=[[{"start": 0, "end": 10, "text": "This is a segment."}]]
    )
    transcript_path: str = Field(
        ..., 
        description="Path to the transcript file"
    )
    segments_path: str = Field(
        ..., 
        description="Path to the segments JSON file"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict, 
        description="Additional metadata about the transcription"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "text_content",
            "compatible_with": ["text", "content"]
        }
    )

class AudioTranscribeConfig(BaseModel):
    """Configuration for the audio transcribe plugin."""
    model: str = Field("tiny", description="Whisper model to use")
    language: Optional[str] = Field(None, description="Optional language code")
    mock_mode: bool = Field(False, description="Use mock data instead of real transcription") 