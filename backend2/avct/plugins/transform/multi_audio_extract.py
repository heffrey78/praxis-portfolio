# Standard library imports
from typing import Dict, Any, List, Protocol
from dataclasses import dataclass, field
import os
import json
import logging

# Local imports
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
from avct.plugins.transform.audio_extract import (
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
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol definitions
class MultiAudioExtractor(Protocol):
    """Protocol defining the interface for multi-video audio extraction."""
    def extract_all(self, config: MultiExtractConfig) -> MultiExtractResult:
        """Extract audio from multiple videos."""
        ...

# Pure functions
def process_multiple_videos(config: MultiExtractConfig, mock_mode: bool = False) -> MultiExtractResult:
    """Process multiple videos and extract audio from each.
    
    Pure function that handles the core logic of extracting audio from multiple videos.
    """
    audio_paths = []
    all_metadata = []
    
    for i, video_path in enumerate(config.video_paths):
        # Create a unique output directory for each video
        video_output_dir = os.path.join(config.output_dir, f"video_{i}")
        os.makedirs(video_output_dir, exist_ok=True)
        
        extract_config = ExtractConfig(
            video_path=video_path,
            output_dir=video_output_dir,
            format=config.format
        )
        
        try:
            result = (
                create_mock_audio(extract_config) if mock_mode
                else extract_audio_from_video(extract_config)
            )
            audio_paths.append(result.audio_path)
            all_metadata.append({
                "video_index": i,
                "video_path": video_path,
                **result.metadata
            })
        except Exception as e:
            logger.error(f"Failed to process video {i} ({video_path}): {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to extract audio from video {i}: {str(e)}")
    
    return MultiExtractResult(
        audio_paths=audio_paths,
        metadata={
            "processed_videos": len(audio_paths),
            "audio_files": all_metadata
        }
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
    
    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config: Dict[str, Any] = None
    ):
        super().__init__(openai_client, artifact_manager, config)
        config = config or {}
        self.cfg = MultiAudioExtractPluginConfig(
            format=config.get("format", "mp3"),
            mock_mode=config.get("mock_mode", False)
        )
    
    async def run(self, context: AVCTContext) -> None:
        """Run the multi-audio extraction plugin."""
        self.validate_requirements(context)
        
        # Validate video paths is not empty
        if not context["video_paths"]:
            raise ValueError("No video paths provided")
        
        try:
            logger.info(f"Starting audio extraction for {len(context['video_paths'])} videos")
            
            config = MultiExtractConfig(
                video_paths=context["video_paths"],
                output_dir=context.artifacts_dir,
                format=self.cfg.format
            )
            
            result = process_multiple_videos(config, self.cfg.mock_mode)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            context.save_artifact(
                "multi_audio_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Successfully extracted audio from {len(result.audio_paths)} videos")
            
        except Exception as e:
            logger.error(f"Failed to process videos: {str(e)}", exc_info=True)
            raise RuntimeError(f"Multi-audio extraction failed: {str(e)}") 