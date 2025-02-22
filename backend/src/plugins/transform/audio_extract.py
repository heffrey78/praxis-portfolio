from typing import Dict, Any, Optional, Protocol
from dataclasses import dataclass, field
import os
import json
import logging
import yt_dlp
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
from pathlib import Path
import asyncio
import time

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
async def create_mock_audio(config: ExtractConfig) -> ExtractResult:
    """Create a mock audio file for testing."""
    # Create mock audio file
    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    audio_path = output_dir / f"mock_audio_{int(time.time())}.{config.format}"
    audio_path.touch()  # Create empty file
    
    # Create mock metadata
    metadata = {
        "duration": 120,
        "format": config.format,
        "sample_rate": 44100,
        "channels": 2,
        "source_video": config.video_path,
        "extraction_time": time.time()
    }
    
    return ExtractResult(
        audio_path=audio_path,
        metadata=metadata
    )

def extract_audio_from_video(config: ExtractConfig) -> ExtractResult:
    """Extract audio from video using ffmpeg."""
    os.makedirs(config.output_dir, exist_ok=True)
    output_path = os.path.join(config.output_dir, f"audio.{config.format}")
    
    import subprocess
    try:
        # Use ffmpeg to extract audio
        subprocess.run([
            'ffmpeg', '-i', config.video_path,
            '-vn',  # No video
            '-acodec', config.format,  # Audio codec
            '-y',  # Overwrite output file
            output_path
        ], check=True, capture_output=True)
        
        # Get duration using ffprobe
        duration = float(subprocess.run([
            'ffprobe', '-v', 'error', '-show_entries',
            'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1',
            config.video_path
        ], capture_output=True, text=True).stdout.strip())
        
        return ExtractResult(
            audio_path=output_path,
            metadata={
                "format": config.format,
                "source": config.video_path,
                "duration": duration
            }
        )
    except subprocess.CalledProcessError as e:
        logger.error(f"FFmpeg error: {e.stderr.decode()}")
        raise RuntimeError(f"Failed to extract audio: {e.stderr.decode()}")

def update_context(result: ExtractResult) -> Dict[str, Any]:
    """Update context with extraction results."""
    return {
        "audio_path": result.audio_path,
        "audio_metadata": result.metadata
    }

@dataclass
class AudioExtractPluginConfig:
    audio_format: str = "mp3"
    mock_mode: bool = False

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
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"video_file"}  # Video file to extract audio from
    OUTPUT_TYPES = {"audio_file", "audio_metadata"}  # Produces audio file and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "video_file": "Single video file to process",
        "audio_file": "Single audio file extracted from video",
        "audio_metadata": "Metadata about the extracted audio"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = AudioExtractPluginConfig(
            audio_format=config.get("audio_format", "mp3"),
            mock_mode=config.get("mock_mode", False)
        )
        
    async def run(self, context: PraxisContext) -> None:
        """Run the audio extraction plugin."""
        self.validate_requirements(context)

        config = ExtractConfig(
            video_path=context["video_path"],
            output_dir=context.artifacts_dir,
            format=self.cfg.audio_format
        )

        try:
            logger.info(f"Starting audio extraction from {config.video_path}")
            result = await self.extract(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "audio_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Audio extraction completed successfully: {result.audio_path}")
            
        except Exception as e:
            logger.error(f"Failed to extract audio: {str(e)}")
            raise

    async def extract(self, config: ExtractConfig) -> ExtractResult:
        """Extract audio from a video file.
        
        Args:
            config: Extract configuration
            
        Returns:
            ExtractResult with audio path and metadata
        """
        if self.get_config("mock_mode", False):
            return await self.create_mock_audio(config)
            
        return await self.extract_audio_from_video(config)

    async def create_mock_audio(self, config: ExtractConfig) -> ExtractResult:
        """Create mock audio result for testing."""
        mock_path = Path(config.output_dir) / "mock_audio.mp3"
        mock_path.write_text("Mock audio content")
        
        return ExtractResult(
            audio_path=str(mock_path),
            metadata={
                "duration": 120,
                "format": "mp3",
                "source_video": config.video_path
            }
        )

    async def extract_audio_from_video(self, config: ExtractConfig) -> ExtractResult:
        """Extract audio from a video file using ffmpeg.
        
        Args:
            config: Extract configuration
            
        Returns:
            ExtractResult with audio path and metadata
        """
        try:
            video_path = Path(config.video_path)
            output_path = Path(config.output_dir) / f"{video_path.stem}.mp3"
            
            # Build ffmpeg command
            cmd = [
                'ffmpeg', '-i', str(video_path),
                '-vn',  # Disable video output
                '-acodec', 'libmp3lame',  # Use MP3 codec
                '-q:a', '0',  # Highest quality
                str(output_path)
            ]
            
            # Run ffmpeg
            self.logger.info(f"Extracting audio from {video_path}")
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"ffmpeg failed: {stderr.decode()}")
            
            return ExtractResult(
                audio_path=str(output_path),
                metadata={
                    "duration": None,  # Could get this from ffprobe
                    "format": "mp3",
                    "source_video": str(video_path)
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to extract audio: {str(e)}")
            raise
