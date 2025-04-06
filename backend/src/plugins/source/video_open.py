from typing import Dict, Any, Protocol, Optional
from dataclasses import dataclass, field
import os
import json
import logging
from pathlib import Path
import asyncio
import shutil
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class VideoOpenConfig:
    file_path: str
    output_dir: str
    validate: bool = True  # Whether to validate the video file
    extract_audio: bool = False  # Whether to extract audio from video
    supported_formats: tuple = ('mp4', 'mov', 'avi', 'mkv', 'webm')

@dataclass
class VideoOpenResult:
    video_path: str
    audio_path: Optional[str]  # Path to extracted audio if requested
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for video openers
class VideoOpener(Protocol):
    async def open(self, config: VideoOpenConfig) -> VideoOpenResult:
        """Open and validate a video file."""
        ...

async def validate_video_file(file_path: str) -> Dict[str, Any]:
    """Validate video file and extract basic metadata using ffprobe."""
    try:
        # Use ffprobe to get video and audio metadata
        process = await asyncio.create_subprocess_exec(
            'ffprobe',
            '-v', 'error',
            '-show_entries', 'stream=codec_name,codec_type,width,height,r_frame_rate,duration,bit_rate,channels,sample_rate',
            '-of', 'json',
            file_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            raise RuntimeError(f"Failed to validate video: {stderr.decode()}")
            
        metadata = json.loads(stdout)
        streams = metadata.get('streams', [])
        
        # Initialize metadata for both video and audio
        video_info: Dict[str, Any] = {}
        audio_info: Dict[str, Any] = {}
        
        # Process each stream
        for stream in streams:
            if isinstance(stream, dict) and stream.get('codec_type') == 'video':
                # Parse frame rate fraction (e.g., "30000/1001" -> ~29.97)
                frame_rate = stream.get('r_frame_rate', '')
                if '/' in frame_rate:
                    num, den = map(float, frame_rate.split('/'))
                    frame_rate = num / den if den != 0 else 0
                
                video_info = {
                    'codec': stream.get('codec_name'),
                    'width': stream.get('width'),
                    'height': stream.get('height'),
                    'frame_rate': round(frame_rate, 2) if frame_rate else None,
                    'duration': float(stream.get('duration', 0)),
                    'bit_rate': stream.get('bit_rate'),
                }
            elif isinstance(stream, dict) and stream.get('codec_type') == 'audio':
                audio_info = {
                    'codec': stream.get('codec_name'),
                    'channels': stream.get('channels'),
                    'sample_rate': stream.get('sample_rate'),
                    'duration': float(stream.get('duration', 0)),
                    'bit_rate': stream.get('bit_rate'),
                }
        
        return {
            'video': video_info,
            'audio': audio_info,
            'valid': bool(video_info),  # Valid if we found a video stream
        }
        
    except Exception as e:
        logger.error(f"Video validation failed: {str(e)}")
        return {'valid': False, 'error': str(e)}

async def extract_audio(video_path: str, output_path: str) -> str:
    """Extract audio from video file using ffmpeg."""
    try:
        process = await asyncio.create_subprocess_exec(
            'ffmpeg',
            '-i', video_path,
            '-vn',  # Disable video
            '-acodec', 'pcm_s16le',  # Convert to WAV
            '-ar', '44100',  # 44.1kHz sample rate
            '-ac', '2',  # Stereo
            '-y',  # Overwrite output
            output_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        _, stderr = await process.communicate()
        
        if process.returncode != 0:
            raise RuntimeError(f"Failed to extract audio: {stderr.decode()}")
            
        return output_path
        
    except Exception as e:
        logger.error(f"Audio extraction failed: {str(e)}")
        raise

async def open_video_file(config: VideoOpenConfig) -> VideoOpenResult:
    """Pure function to open and validate a video file."""
    # Ensure input file exists
    if not os.path.exists(config.file_path):
        raise FileNotFoundError(f"Video file not found: {config.file_path}")
        
    # Check file extension
    input_path = Path(config.file_path)
    if input_path.suffix[1:].lower() not in config.supported_formats:
        raise ValueError(f"Unsupported video format: {input_path.suffix}. Supported formats: {config.supported_formats}")
        
    # Create output directory
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Copy file to artifacts directory
    output_path = Path(config.output_dir) / input_path.name
    
    try:
        shutil.copy2(input_path, output_path)
    except Exception as e:
        raise RuntimeError(f"Failed to copy video file: {str(e)}")
    
    # Initialize metadata
    metadata = {
        'source_path': str(input_path),
        'file_name': input_path.name,
        'file_size': input_path.stat().st_size,
        'format': input_path.suffix[1:].lower()
    }
    
    # Validate if requested
    if config.validate:
        validation_result = await validate_video_file(str(output_path))
        if not isinstance(validation_result, dict):
            raise RuntimeError("Invalid validation result format")
        metadata.update(validation_result)
        if not validation_result.get('valid', False):
            error_msg = str(validation_result.get('error', 'Unknown error'))
            raise RuntimeError(f"Invalid video file: {error_msg}")
    
    # Extract audio if requested
    audio_path = None
    if config.extract_audio:
        audio_info = metadata.get('audio', {})
        if isinstance(audio_info, dict) and audio_info.get('codec'):
            audio_output = output_path.with_suffix('.wav')
            audio_path = await extract_audio(str(output_path), str(audio_output))
    
    return VideoOpenResult(
        video_path=str(output_path),
        audio_path=audio_path,
        metadata=metadata
    )

def update_context(result: VideoOpenResult) -> Dict[str, Any]:
    """Update context with open results."""
    context_update = {
        "video_path": result.video_path,
        "video_metadata": result.metadata
    }
    
    if result.audio_path:
        context_update["audio_path"] = result.audio_path
        
    return context_update

@dataclass
class VideoOpenPluginConfig:
    validate: bool = True
    extract_audio: bool = False
    supported_formats: tuple = ('mp4', 'mov', 'avi', 'mkv', 'webm')

class VideoOpenPlugin(PluginBase):
    """Plugin for opening local video files.
    
    Requirements:
        - file_path: Path to the local video file
        
    Outputs:
        - video_path: Path to the copied video file in artifacts directory
        - audio_path: Path to the extracted audio file (if extraction requested)
        - video_metadata: Dictionary containing video metadata
        
    Config Options:
        - validate: Whether to validate the video file (default: True)
        - extract_audio: Whether to extract audio from video (default: False)
        - supported_formats: Tuple of supported video formats
    """
    
    requirements = ["file_path"]
    outputs = ["video_path", "video_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"file_path"}  # Local file path to open
    OUTPUT_TYPES = {"video_file", "audio_file", "video_metadata"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "file_path": "Path to local video file",
        "video_file": "Single video file to process",
        "audio_file": "Extracted audio file from video",
        "video_metadata": "Metadata about the video file"
    }

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        config = config or {}
        self.cfg = VideoOpenPluginConfig(
            validate=config.get("validate", True),
            extract_audio=config.get("extract_audio", False),
            supported_formats=config.get("supported_formats", ('mp4', 'mov', 'avi', 'mkv', 'webm'))
        )
        
    async def run(self, context: PipelineContext) -> None:
        """Run the video open plugin."""
        self.validate_requirements(context)

        config = VideoOpenConfig(
            file_path=context["file_path"],
            output_dir=context.artifacts_dir,
            validate=self.cfg.validate,
            extract_audio=self.cfg.extract_audio,
            supported_formats=self.cfg.supported_formats
        )

        try:
            logger.info(f"Opening video file: {config.file_path}")
            result = await open_video_file(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "video_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Video file opened successfully: {result.video_path}")
            if result.audio_path:
                logger.info(f"Audio extracted successfully: {result.audio_path}")
            
        except Exception as e:
            logger.error(f"Failed to open video file: {str(e)}")
            raise
