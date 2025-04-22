from typing import List, Dict, Any, Optional, Union, Set
from pydantic import BaseModel, Field, model_validator, ConfigDict

class TextContent(BaseModel):
    """Base model for text content."""
    content: str = Field(..., description="The text content")
    
    # Use ConfigDict for Pydantic v2
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "text_content",
            "compatible_with": ["text", "transcript", "content"]
        }
    )

class TranscriptContent(TextContent):
    """Specialized text content with optional timestamps and segments."""
    timestamps: Optional[List[float]] = Field(None, description="Timestamps for segments")
    segments: Optional[List[Dict[str, Any]]] = Field(None, description="Timed segments of content")
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "text_content",
            "compatible_with": ["transcript", "text", "content", "timestamped_transcript"]
        }
    )

class AudioPath(BaseModel):
    """Path to an audio file."""
    path: str = Field(..., description="Filesystem path to an audio file")
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "audio",
            "compatible_with": ["audio_path", "audio_file"]
        }
    )

class MediaPath(BaseModel):
    """Path to a media file."""
    path: str = Field(..., description="Filesystem path to a media file")
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "media",
            "compatible_with": ["media_path", "file_path", "video_path", "audio_path", "image_path"]
        }
    )

class Segments(BaseModel):
    """Segments or chunks of content."""
    items: List[Dict[str, Any]] = Field(..., description="List of segments or chunks")
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "segments",
            "compatible_with": ["segments", "chunks"]
        }
    ) 