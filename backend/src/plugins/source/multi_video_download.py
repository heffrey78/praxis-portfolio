from typing import Dict, Any, List, Protocol, Optional
from pathlib import Path
import logging
from dataclasses import dataclass
import json
import os
from datetime import datetime
import asyncio

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.source.video_download import (
    DownloadConfig,
    DownloadResult,
    create_mock_video,
    download_youtube_video
)

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class MultiDownloadConfig:
    urls: List[str]
    output_dir: str
    video_format: str = "bestvideo+bestaudio/best"
    supported_formats: tuple = ('mp4', 'mov', 'avi', 'mkv', 'webm')

@dataclass
class MultiDownloadResult:
    video_paths: List[str]
    metadata: Dict[str, Any]

# Protocol for downloaders
class MultiVideoDownloader(Protocol):
    async def download(self, config: MultiDownloadConfig) -> MultiDownloadResult:
        """Download multiple videos from sources."""
        ...

# Pure functions for downloading
async def process_single_video(url: str, output_dir: Path, video_format: str, mock_mode: bool) -> DownloadResult:
    """Process a single video URL."""
    config = DownloadConfig(
        url=url,
        output_dir=str(output_dir),
        format=video_format,
        filename=None  # Let the download function handle the filename
    )
    
    if mock_mode:
        return await create_mock_video(config)
    else:
        return await asyncio.to_thread(download_youtube_video, config)

async def process_multiple_videos(config: MultiDownloadConfig) -> MultiDownloadResult:
    """Process multiple videos for downloading."""
    results = []
    output_dir = Path(config.output_dir)
    
    for url in config.urls:
        logger.info(f"Processing video URL: {url}")
        download_config = DownloadConfig(
            url=url,
            output_dir=str(output_dir),
            format=config.video_format
        )
        
        try:
            result = await asyncio.to_thread(download_youtube_video, download_config)
            results.append(result)
        except Exception as e:
            logger.error(f"Failed to download video from {url}: {str(e)}")
            continue
    
    return MultiDownloadResult(
        video_paths=[str(r.video_path) for r in results],
        metadata={
            "source": "youtube",
            "urls": config.urls,
            "timestamp": datetime.now().isoformat(),
            "successful_downloads": len(results),
            "total_urls": len(config.urls)
        }
    )

def update_context(result: MultiDownloadResult) -> Dict[str, Any]:
    """Update context with download results."""
    # If metadata is a dictionary, convert it to a list of one item per video for compatibility
    if isinstance(result.metadata, dict) and "urls" in result.metadata:
        # Create one metadata entry per video for backward compatibility
        video_metadata = []
        for i, url in enumerate(result.metadata["urls"]):
            # Create a metadata entry for each video
            video_metadata.append({
                "url": url,
                "source": result.metadata.get("source", "unknown"),
                "timestamp": result.metadata.get("timestamp", ""),
                "index": i
            })
    else:
        video_metadata = result.metadata
    
    return {
        "video_paths": result.video_paths,
        "video_metadata": video_metadata
    }

@dataclass
class MultiVideoDownloadPluginConfig:
    mock_mode: bool = False
    video_format: str = "bestvideo+bestaudio/best"
    supported_formats: tuple = ('mp4', 'mov', 'avi', 'mkv', 'webm')

class MultiVideoDownloadPlugin(PluginBase):
    """Plugin for downloading multiple videos from URLs.
    
    Requirements:
        - urls: List of video URLs to download
        
    Outputs:
        - video_paths: List of paths to downloaded videos
        - video_metadata: Dictionary containing download metadata
        
    Config Options:
        - mock_mode: If True, creates mock video files instead of downloading (default: False)
        - video_format: Format to download (default: "best")
        - supported_formats: Tuple of supported video formats
    """
    
    requirements = ["urls"]
    outputs = ["video_paths", "video_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"urls"}  # URLs to download
    OUTPUT_TYPES = {"video_files", "video_metadata"}  # Produces video files and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "urls": "List of video URLs to download",
        "video_files": "List of downloaded video files",
        "video_metadata": "Metadata about the downloaded videos"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        config_dict = config or {}
        self.cfg = MultiVideoDownloadPluginConfig(
            mock_mode=config_dict.get("mock_mode", False),
            video_format=config_dict.get("video_format", "bestvideo+bestaudio/best"),
            supported_formats=config_dict.get("supported_formats", ('mp4', 'mov', 'avi', 'mkv', 'webm'))
        )

    async def run(self, context: PipelineContext) -> None:
        """Run the plugin to download multiple videos."""
        # Check for required inputs - handle both 'urls' and 'video_urls' for backward compatibility
        if "urls" in context:
            urls = context["urls"]
            param_name = "urls"
        elif "video_urls" in context:
            # Support the video_urls parameter for backward compatibility
            logger.debug("Using 'video_urls' parameter (deprecated). Please use 'urls' in the future.")
            urls = context["video_urls"]
            param_name = "video_urls"
        else:
            # Neither parameter exists, use standard validation to raise appropriate error
            self.validate_requirements(context)
            # This line should never be reached due to the validation error
            urls = None
            param_name = "urls"
        
        # Get URLs from context, handling both list and comma-separated string
        if isinstance(urls, str):
            urls = [url.strip() for url in urls.split(",")]
        elif not isinstance(urls, list):
            raise ValueError(f"{param_name} must be a list or comma-separated string")
            
        if not urls:
            raise ValueError(f"{param_name} cannot be empty")
            
        try:
            logger.info(f"Starting download of {len(urls)} videos")
            
            # Process videos using pure function
            config = MultiDownloadConfig(
                urls=urls,
                output_dir=str(context.artifacts_dir),
                video_format=self.cfg.video_format,
                supported_formats=self.cfg.supported_formats
            )
            
            # Use mock mode if configured
            if self.cfg.mock_mode:
                result = await self.create_mock_videos(config)
            else:
                result = await process_multiple_videos(config)
                
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "multi_video_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Successfully downloaded {len(result.video_paths)} videos")
            
        except Exception as e:
            logger.error(f"Failed to download videos: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to download videos: {str(e)}")

    async def download(self, config: MultiDownloadConfig) -> MultiDownloadResult:
        """Download multiple videos."""
        if self.get_config("mock_mode", False):
            return await self.create_mock_videos(config)
            
        return await process_multiple_videos(config)

    async def create_mock_videos(self, config: MultiDownloadConfig) -> MultiDownloadResult:
        """Create mock video files for testing."""
        video_paths = []
        video_metadata = []
        
        for i, url in enumerate(config.urls):
            # Create a mock video file
            filename = f"mock_video_{hash(url)}.mp4"
            video_path = os.path.join(config.output_dir, filename)
            
            # Create an empty file
            with open(video_path, 'w') as f:
                f.write("Mock video content")
                
            video_paths.append(video_path)
            
            # Create metadata for this video
            video_metadata.append({
                "url": url,
                "title": f"Mock Video {i+1}",
                "duration": 120,
                "view_count": 1000,
                "uploader": "Test User"
            })
        
        return MultiDownloadResult(
            video_paths=video_paths,
            metadata=video_metadata
        )
