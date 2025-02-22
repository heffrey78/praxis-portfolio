# Standard library imports
from typing import Dict, Any, List, Protocol
from dataclasses import dataclass, field
import os
import json
import logging
from pathlib import Path

# Local imports
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
from src.plugins.transform.audio_extract import (
    ExtractConfig,
    ExtractResult,
    create_mock_audio,
    extract_audio_from_video
)

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class MultiExtractConfig:
    video_paths: list[str]
    output_dir: str
    format: str = 'mp3'

@dataclass
class MultiExtractResult:
    audio_paths: list[str]
    metadata: Dict[str, Any] = field(default_factory=lambda: {
        "processed_videos": 0,
        "audio_files": [],  # Will contain dicts with path, video_index, and video_path
        "format": "mp3",
        "individual_metadata": []
    })

# Protocol definitions
class MultiAudioExtractor(Protocol):
    """Protocol defining the interface for multi-video audio extraction."""
    def extract_all(self, config: MultiExtractConfig) -> MultiExtractResult:
        """Extract audio from multiple videos."""
        ...

# Pure functions
async def process_multiple_videos(config: MultiExtractConfig, mock_mode: bool = False) -> MultiExtractResult:
    """Process multiple videos for audio extraction."""
    results = []
    output_dir = Path(config.output_dir)
    
    for i, video_path in enumerate(config.video_paths):
        logger.info(f"Processing video {i+1}/{len(config.video_paths)}: {video_path}")
        extract_config = ExtractConfig(
            video_path=video_path,
            output_dir=str(output_dir),
            format=config.format
        )
        
        if mock_mode:
            result = await create_mock_audio(extract_config)
        else:
            result = await extract_audio_from_video(extract_config)
            
        results.append(result)
    
    # Create aggregated metadata
    metadata = {
        "processed_videos": len(results),
        "audio_files": [
            {
                "path": str(r.audio_path),
                "video_index": i,
                "video_path": video_path
            } for i, (r, video_path) in enumerate(zip(results, config.video_paths))
        ],
        "format": config.format,
        "individual_metadata": [r.metadata for r in results]
    }
    
    return MultiExtractResult(
        audio_paths=[str(r.audio_path) for r in results],
        metadata=metadata
    )

def update_context(result: MultiExtractResult) -> Dict[str, Any]:
    """Create context updates from process result."""
    return {
        "audio_paths": result.audio_paths,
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
        - audio_paths: List of paths to the extracted audio files
        - audio_metadata: Dictionary containing metadata for all processed files
        
    Config Options:
        - format: Format of the extracted audio (default: "mp3")
        - mock_mode: If True, creates mock audio files instead of extracting (default: False)
    """
    
    requirements = ["video_paths"]
    outputs = ["audio_paths", "audio_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"video_files"}  # List of video files to process
    OUTPUT_TYPES = {"audio_files", "audio_metadata"}  # Produces audio files and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "video_files": "List of video files to process",
        "audio_files": "List of extracted audio files",
        "audio_metadata": "Metadata about the extracted audio files"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager = None
    ):
        super().__init__(artifact_manager, config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = MultiAudioExtractPluginConfig(
            format=config.get("format", "mp3"),
            mock_mode=config.get("mock_mode", False)
        )
    
    async def run(self, context: PraxisContext) -> None:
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
                format=self.cfg.format
            )
            result = await process_multiple_videos(config, self.cfg.mock_mode)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "multi_audio_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Successfully extracted audio from {len(result.audio_paths)} videos")
            
        except Exception as e:
            logger.error(f"Failed to extract audio: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to extract audio: {str(e)}") 