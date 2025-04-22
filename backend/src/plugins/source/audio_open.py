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
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class AudioOpenConfig:
    file_path: str
    output_dir: str
    validate: bool = True  # Whether to validate the audio file
    supported_formats: tuple = ('mp3', 'wav', 'aac', 'm4a', 'flac', 'ogg')

@dataclass
class AudioOpenResult:
    audio_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for audio openers
class AudioOpener(Protocol):
    async def open(self, config: AudioOpenConfig) -> AudioOpenResult:
        """Open and validate an audio file."""
        ...

async def validate_audio_file(file_path: str) -> Dict[str, Any]:
    """Validate audio file and extract basic metadata using ffprobe."""
    try:
        # Use ffprobe to get audio metadata
        process = await asyncio.create_subprocess_exec(
            'ffprobe',
            '-v', 'error',
            '-select_streams', 'a:0',
            '-show_entries', 'stream=codec_name,channels,sample_rate,duration,bit_rate',
            '-of', 'json',
            file_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            raise RuntimeError(f"Failed to validate audio: {stderr.decode()}")
            
        metadata = json.loads(stdout)
        stream_info = metadata.get('streams', [{}])[0]
        
        return {
            'codec': stream_info.get('codec_name'),
            'channels': stream_info.get('channels'),
            'sample_rate': stream_info.get('sample_rate'),
            'duration': float(stream_info.get('duration', 0)),
            'bit_rate': stream_info.get('bit_rate'),
            'valid': True
        }
        
    except Exception as e:
        logger.error(f"Audio validation failed: {str(e)}")
        return {'valid': False, 'error': str(e)}

async def open_audio_file(config: AudioOpenConfig) -> AudioOpenResult:
    """Pure function to open and validate an audio file."""
    # Ensure input file exists
    if not os.path.exists(config.file_path):
        raise FileNotFoundError(f"Audio file not found: {config.file_path}")
        
    # Check file extension
    input_path = Path(config.file_path)
    if input_path.suffix[1:].lower() not in config.supported_formats:
        raise ValueError(f"Unsupported audio format: {input_path.suffix}. Supported formats: {config.supported_formats}")
        
    # Create output directory
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Copy file to artifacts directory
    output_path = Path(config.output_dir) / input_path.name
    
    try:
        shutil.copy2(input_path, output_path)
    except Exception as e:
        raise RuntimeError(f"Failed to copy audio file: {str(e)}")
    
    # Initialize metadata
    metadata = {
        'source_path': str(input_path),
        'file_name': input_path.name,
        'file_size': input_path.stat().st_size,
        'format': input_path.suffix[1:].lower()
    }
    
    # Validate if requested
    if config.validate:
        validation_result = await validate_audio_file(str(output_path))
        metadata.update(validation_result)
        
        if not validation_result.get('valid', False):
            raise RuntimeError(f"Invalid audio file: {validation_result.get('error', 'Unknown error')}")
    
    return AudioOpenResult(
        audio_path=str(output_path),
        metadata=metadata
    )

def update_context(result: AudioOpenResult) -> Dict[str, Any]:
    """Update context with open results."""
    return {
        "audio_path": result.audio_path,
        "audio_metadata": result.metadata
    }

@dataclass
class AudioOpenPluginConfig:
    validate: bool = True
    supported_formats: tuple = ('mp3', 'wav', 'aac', 'm4a', 'flac', 'ogg')

class AudioOpenPlugin(PluginBase):
    """Plugin for opening local audio files.
    
    Requirements:
        - file_path: Path to the local audio file
        
    Outputs:
        - audio_path: Path to the copied audio file in artifacts directory
        - audio_metadata: Dictionary containing audio metadata (codec, sample rate, etc)
        
    Config Options:
        - validate: Whether to validate the audio file (default: True)
        - supported_formats: Tuple of supported audio formats (default: mp3, wav, aac, m4a, flac, ogg)
    """
    
    requirements = ["file_path"]
    outputs = ["audio_path", "audio_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"file_path"}  # Local file path to open
    OUTPUT_TYPES = {"audio_file", "audio_metadata"}  # Produces validated audio file and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "file_path": "Path to local audio file",
        "audio_file": "Single audio file to process",
        "audio_metadata": "Metadata about the audio file"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        config_dict = config or {}
        self.cfg = AudioOpenPluginConfig(
            validate=config_dict.get("validate", True),
            supported_formats=config_dict.get("supported_formats", ('mp3', 'wav', 'ogg', 'm4a', 'flac'))
        )
        
    async def run(self, context: PipelineContext) -> None:
        """Run the audio open plugin."""
        self.validate_requirements(context)

        config = AudioOpenConfig(
            file_path=context["file_path"],
            output_dir=context.artifacts_dir,
            validate=self.cfg.validate,
            supported_formats=self.cfg.supported_formats
        )

        try:
            logger.info(f"Opening audio file: {config.file_path}")
            result = await open_audio_file(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata as JSON
            await context.save_artifact(
                "audio_metadata.json",
                json.dumps(result.metadata, indent=2),
                subdir="json"
            )
            
            logger.info(f"Opened audio file successfully: {result.audio_path}")
            
        except Exception as e:
            logger.error(f"Failed to open audio file: {str(e)}")
            raise