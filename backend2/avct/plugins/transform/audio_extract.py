from typing import Dict, Any, Optional, Protocol
from dataclasses import dataclass, field
import os
import json
import logging
import yt_dlp
from pathlib import Path
from ..plugin_base import PluginBase
from avct.context import AVCTContext
from avct.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class ExtractConfig:
    video_path: str
    output_dir: str
    format: str = 'mp3'

@dataclass
class ExtractResult:
    audio_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for extractors
class AudioExtractor(Protocol):
    def extract(self, config: ExtractConfig) -> ExtractResult: 
        """Extract audio from video."""
        ...

# Pure functions for extraction
def create_mock_audio(config: ExtractConfig) -> ExtractResult:
    """Create a mock audio file for testing."""
    os.makedirs(config.output_dir, exist_ok=True)
    output_path = os.path.join(config.output_dir, "audio.mp3")
    
    # Create an empty file
    with open(output_path, "wb") as f:
        f.write(b"mock audio content")
    
    return ExtractResult(
        audio_path=output_path,
        metadata={"format": config.format, "source": "mock"}
    )

def extract_audio_from_video(config: ExtractConfig) -> ExtractResult:
    """Extract audio from video using yt-dlp."""
    os.makedirs(config.output_dir, exist_ok=True)
    output_path = os.path.join(config.output_dir, "audio.mp3")
    
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': config.format,
        }],
        'outtmpl': output_path
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(config.video_path, download=True)
        
    return ExtractResult(
        audio_path=output_path,
        metadata={
            "format": config.format,
            "source": config.video_path,
            "title": info.get("title", ""),
            "duration": info.get("duration", 0)
        }
    )

def update_context(result: ExtractResult) -> Dict[str, Any]:
    """Update context with extraction results."""
    return {
        "audio_path": result.audio_path,
        "audio_metadata": result.metadata
    }

class AudioExtractPlugin(PluginBase):
    """Plugin for extracting audio from video files.
    
    Requirements:
        - video_path: Path to the video file to extract audio from
        
    Outputs:
        - audio_path: Path to the extracted audio file
        - audio_metadata: Dictionary containing audio metadata (format, duration, etc)
        
    Config Options:
        - audio_format: Format of the extracted audio (default: "mp3")
        - mock_mode: If True, creates a mock audio file instead of extracting (default: False)
    """
    
    requirements = ["video_path"]
    outputs = ["audio_path", "audio_metadata"]

    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        audio_format: str = "mp3",
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.mock_mode = mock_mode
        self.audio_format = audio_format
        
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.audio_format = config.get("audio_format", self.audio_format)
        
    async def run(self, context: AVCTContext) -> None:
        """Run the audio extraction plugin."""
        if "video_path" not in context:
            raise ValueError("No video path provided")

        config = ExtractConfig(
            video_path=context["video_path"],
            output_dir=context.artifacts_dir,
            format=self.audio_format
        )

        try:
            logger.info(f"Starting audio extraction from {config.video_path}")
            result = (
                create_mock_audio(config) if self.mock_mode
                else extract_audio_from_video(config)
            )
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            context.save_artifact(
                "audio_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Audio extraction completed successfully: {result.audio_path}")
            
        except Exception as e:
            logger.error(f"Failed to extract audio: {str(e)}")
            raise
