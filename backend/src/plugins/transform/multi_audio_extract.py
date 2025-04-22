# Standard library imports
from typing import Dict, Any, List, Protocol, Optional, Awaitable
from dataclasses import dataclass, field
import os
import json
import logging
from pathlib import Path
import asyncio
from datetime import datetime

# Local imports
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.transform.audio_extract import (
    ExtractConfig as AudioExtractConfig,
    ExtractResult,
    create_mock_audio,
    extract_audio_from_video
)

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class MultiExtractConfig:
    video_paths: List[str]
    output_dir: str
    format: str = 'mp3'
    supported_formats: tuple = ('mp4', 'mov', 'avi', 'mkv', 'webm')
    mock_mode: bool = False

@dataclass
class MultiExtractResult:
    audio_paths: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol definitions
class MultiAudioExtractor(Protocol):
    """Protocol defining the interface for multi-video audio extraction."""
    def extract_all(self, config: MultiExtractConfig) -> MultiExtractResult:
        """Extract audio from multiple videos."""
        ...

# Pure functions
async def extract_multiple_audio(config: MultiExtractConfig) -> MultiExtractResult:
    """Extract audio from multiple video files."""
    audio_paths = []
    failed_extractions = []
    start_time = datetime.now()
    
    for video_path in config.video_paths:
        try:
            if config.mock_mode:
                result = await create_mock_audio(AudioExtractConfig(
                    video_path=video_path,
                    output_dir=config.output_dir,
                    format=config.format
                ))
                if result.audio_path:
                    audio_paths.append(result.audio_path)
            else:
                # Use asyncio.to_thread for the CPU/IO-bound ffmpeg operation
                extract_config = AudioExtractConfig(
                    video_path=video_path,
                    output_dir=config.output_dir,
                    format=config.format
                )
                result = await asyncio.to_thread(extract_audio_from_video, extract_config)
                if result.audio_path:
                    audio_paths.append(result.audio_path)
        except Exception as e:
            logger.error(f"Failed to extract audio from {video_path}: {str(e)}")
            failed_extractions.append({"path": video_path, "error": str(e)})
    
    end_time = datetime.now()
    processing_time = (end_time - start_time).total_seconds()
    
    metadata = {
        "total_videos": len(config.video_paths),
        "successful_extractions": len(audio_paths),
        "failed_extractions": failed_extractions,
        "processing_time": processing_time,
        "timestamp": end_time.isoformat()
    }
    
    return MultiExtractResult(audio_paths=audio_paths, metadata=metadata)

def update_context(result: MultiExtractResult) -> Dict[str, Any]:
    """Create context updates from process result."""
    return {
        "audio_files": result.audio_paths,
        "audio_metadata": result.metadata
    }

@dataclass
class MultiAudioExtractPluginConfig:
    format: str = "mp3"
    mock_mode: bool = False

class MultiAudioExtractPlugin(PluginBase):
    """Plugin for extracting audio from multiple video files.
    
    Requirements:
        - video_paths: List of paths to video files to extract audio from
        
    Outputs:
        - audio_files: List of paths to the extracted audio files
        - audio_metadata: Dictionary containing metadata for all processed files
        
    Config Options:
        - format: Format of the extracted audio (default: "mp3")
        - mock_mode: If True, creates mock audio files instead of extracting (default: False)
    """
    
    requirements = ["video_paths"]
    outputs = ["audio_files", "audio_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"video_files"}  # List of video files to process
    OUTPUT_TYPES = {"audio_files", "audio_metadata"}  # Produces audio files and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "video_files": "List of video files to process",
        "audio_files": "List of extracted audio file paths",
        "audio_metadata": "Metadata about the extracted audio files"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        config_dict = config or {}
        self.cfg = MultiAudioExtractPluginConfig(
            format=config_dict.get("format", "mp3"),
            mock_mode=config_dict.get("mock_mode", False)
        )
    
    async def run(self, context: PipelineContext) -> None:
        """Run the plugin to extract audio from multiple videos."""
        self.validate_requirements(context)
        
        # Get video paths from context
        video_paths = context["video_paths"]
        if not video_paths:
            raise ValueError("No video paths provided")
        
        try:
            logger.info(f"Starting audio extraction for {len(video_paths)} videos")
            
            # Process videos using pure function
            config = MultiExtractConfig(
                video_paths=video_paths,
                output_dir=str(context.artifacts_dir),
                format=self.cfg.format,
                mock_mode=self.cfg.mock_mode
            )
            result = await extract_multiple_audio(config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "multi_audio_metadata.json",
                json.dumps(result.metadata, indent=2),
                subdir="json"
            )
            
            logger.info(f"Audio extraction completed for {len(result.audio_paths)} files")
            
        except Exception as e:
            logger.error(f"Failed to extract audio: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to extract audio: {str(e)}") 