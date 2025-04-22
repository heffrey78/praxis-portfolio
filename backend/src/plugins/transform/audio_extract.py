from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
import os
import json
import logging
from pydantic import BaseModel, Field
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from pathlib import Path
import asyncio
import time
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Domain types
@dataclass
class ExtractConfig:
    video_path: Union[str, Path]
    output_dir: Union[str, Path]
    format: str = "mp3"

@dataclass
class ExtractResult:
    audio_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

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
        audio_path=str(audio_path),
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

# NEW: Pydantic models for Input/Output/Config
class AudioExtractInput(BaseModel):
    """Input model for AudioExtractPlugin."""
    video_path: Union[str, Path] = Field(..., description="Path to the video file to extract audio from.")

class AudioExtractOutput(BaseModel):
    """Output model for AudioExtractPlugin."""
    audio_path: str = Field(..., description="Path to the extracted audio file.")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata about the extracted audio.")
    
    # Optional: Add model_config for semantic types if needed later
    # model_config = ConfigDict(...)

class AudioExtractConfig(BaseModel):
    """Configuration model for AudioExtractPlugin."""
    format: str = Field("mp3", description="Audio format to extract (e.g., 'mp3', 'wav').")
    mock_mode: bool = Field(False, description="If True, creates a mock audio file instead of extracting.")

class AudioExtractPlugin(PluginBase):
    """Plugin for extracting audio from video files.
    
    Requirements:
        - video_path: Path to the video file
        
    Outputs:
        - audio_path: Path to the extracted audio file
        - metadata: Additional metadata about the extraction
        
    Config Options:
        - format: Audio format to extract (default: "mp3")
        - mock_mode: If True, returns mock audio file (default: False)
    """
    
    # Use declarative Pydantic models
    input = AudioExtractInput
    output = AudioExtractOutput
    config = AudioExtractConfig

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        # Pass the raw config dict to super if it needs it, but we'll override self.cfg
        super().__init__(artifact_manager, config, provider_manager)

        # Explicitly create the Pydantic config model instance
        # Use the 'config' dict passed to the constructor
        # Ensure config is not None before unpacking
        self.cfg = AudioExtractConfig(**(config or {}))
        # Remove the simple type hint as we are assigning the instance now
        # self.cfg: AudioExtractConfig 

    async def run(self, context: PipelineContext) -> AudioExtractOutput:
        """Run the audio extract plugin."""
        self.validate_requirements(context)

        # Get video path from validated context (using input model field name)
        video_path_field_name = self.input.model_fields['video_path'].alias or 'video_path'
        video_path = context[video_path_field_name]
        
        # Use self.cfg directly (populated by PluginBase)
        internal_config = ExtractConfig(
            video_path=video_path,
            output_dir=context.artifacts_dir,
            format=self.cfg.format 
        )

        try:
            logger.info(f"Extracting audio from: {internal_config.video_path}")
            
            if self.cfg.mock_mode:
                result = await self.create_mock_audio(internal_config)
            else:
                # Pass context if needed by underlying functions, or remove if not
                result = await self.extract_audio(context, internal_config) 
            
            # Save metadata artifact separately (as run doesn't update context directly)
            await context.save_artifact(
                "audio_metadata.json",
                json.dumps(result.metadata, indent=2),
                subdir="json"
            )
            
            logger.info(f"Audio extracted successfully: {result.audio_path}")
            
            # Create the Pydantic output model instance
            output_model = AudioExtractOutput(
                audio_path=str(result.audio_path),
                metadata=result.metadata
            )
            
            # Return the model instance
            return output_model
            
        except Exception as e:
            logger.error(f"Audio extraction failed: {str(e)}")
            raise

    async def create_mock_audio(self, config: ExtractConfig) -> ExtractResult:
        """Create a mock audio file for testing."""
        audio_path = Path(config.output_dir) / f"mock_audio.{config.format}"
        audio_path.touch()  # Create empty file
        
        metadata = {
            "source": "mock",
            "format": config.format,
            "duration": 120.0,
            "video_path": config.video_path
        }
        
        return ExtractResult(
            audio_path=str(audio_path),
            metadata=metadata
        )

    async def extract_audio(self, context: PipelineContext, config: ExtractConfig) -> ExtractResult:
        """Extract audio from video file."""
        try:
            # Generate output path
            video_name = Path(config.video_path).stem
            audio_path = Path(config.output_dir) / f"{video_name}.{config.format}"
            
            # Use ffmpeg to extract audio
            await self.run_ffmpeg(str(config.video_path), str(audio_path))
            
            # Get audio metadata
            metadata = await self.get_audio_metadata(str(audio_path))
            metadata.update({
                "source": str(config.video_path),
                "format": config.format,
                "video_path": str(config.video_path)
            })
            
            return ExtractResult(
                audio_path=str(audio_path),
                metadata=metadata
            )
            
        except Exception as e:
            logger.error(f"Failed to extract audio: {e}")
            raise

    async def run_ffmpeg(self, input_path: str, output_path: str) -> None:
        """Run ffmpeg command to extract audio."""
        try:
            process = await asyncio.create_subprocess_exec(
                'ffmpeg',
                '-i', input_path,
                '-vn',  # No video
                '-acodec', 'libmp3lame',  # Use MP3 codec
                '-ar', '44100',  # 44.1kHz sample rate
                '-ac', '2',  # Stereo
                '-b:a', '128k',  # 128kbps bitrate
                '-y',  # Overwrite output
                output_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"Failed to extract audio: {stderr.decode()}")
                
        except Exception as e:
            logger.error(f"Failed to run ffmpeg: {str(e)}")
            raise RuntimeError(f"Failed to extract audio: {str(e)}")

    async def get_audio_metadata(self, audio_path: str) -> Dict[str, Any]:
        """Get metadata from audio file."""
        try:
            # Use ffprobe to get audio metadata
            process = await asyncio.create_subprocess_exec(
                'ffprobe',
                '-v', 'error',
                '-select_streams', 'a:0',
                '-show_entries', 'stream=codec_name,channels,sample_rate,duration,bit_rate',
                '-of', 'json',
                audio_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                raise RuntimeError(f"Failed to get audio metadata: {stderr.decode()}")
                
            metadata = json.loads(stdout)
            stream_info = metadata.get('streams', [{}])[0]
            
            return {
                "codec": stream_info.get('codec_name'),
                "channels": stream_info.get('channels'),
                "sample_rate": stream_info.get('sample_rate'),
                "duration": float(stream_info.get('duration', 0)),
                "bit_rate": stream_info.get('bit_rate')
            }
            
        except Exception as e:
            logger.error(f"Failed to get audio metadata: {e}")
            return {}
