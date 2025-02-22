from typing import Dict, Any, List, Protocol
from pathlib import Path
import logging
from dataclasses import dataclass
import json

from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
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
    urls: list[str]
    output_dir: str
    format: str = "best"
    mock_mode: bool = False

@dataclass
class MultiDownloadResult:
    video_paths: list[str]
    metadata: list[Dict[str, Any]]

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
        return await download_youtube_video(config)

async def process_multiple_videos(config: MultiDownloadConfig) -> MultiDownloadResult:
    """Process multiple video URLs."""
    results = []
    output_dir = Path(config.output_dir)
    
    for i, url in enumerate(config.urls):
        logger.info(f"Processing video {i+1}/{len(config.urls)} from {url}")
        result = await process_single_video(
            url=url,
            output_dir=output_dir,
            video_format=config.format,
            mock_mode=config.mock_mode
        )
        results.append(result)
    
    return MultiDownloadResult(
        video_paths=[str(r.video_path) for r in results],
        metadata=[r.metadata for r in results]
    )

def update_context(result: MultiDownloadResult) -> Dict[str, Any]:
    """Update context with download results."""
    return {
        "video_paths": result.video_paths,
        "video_metadata": result.metadata
    }

@dataclass
class MultiVideoDownloadPluginConfig:
    mock_mode: bool = False
    video_format: str = "best"

class MultiVideoDownloadPlugin(PluginBase):
    """Plugin for downloading multiple videos from YouTube or other supported platforms.
    
    Requirements:
        - video_urls: List of video URLs to download
        
    Outputs:
        - video_paths: List of paths to the downloaded video files
        - video_metadata: List of dictionaries containing video metadata
        
    Config Options:
        - video_format: Format to download (default: "best")
        - mock_mode: If True, creates mock videos instead of downloading (default: False)
    """
    
    requirements = ["video_urls"]
    outputs = ["video_paths", "video_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"video_urls"}  # List of video URLs to process
    OUTPUT_TYPES = {"video_files", "video_metadata"}  # Produces list of video files and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "video_urls": "List of video URLs to process",
        "video_files": "List of video files to process",
        "video_metadata": "Metadata about the downloaded videos"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = MultiVideoDownloadPluginConfig(
            mock_mode=config.get("mock_mode", False),
            video_format=config.get("video_format", "best")
        )
    
    async def run(self, context: PraxisContext) -> None:
        """Run the plugin to download multiple videos."""
        self.validate_requirements(context)
        
        # Get URLs from context, handling both list and comma-separated string
        urls = context["video_urls"]
        if isinstance(urls, str):
            urls = [url.strip() for url in urls.split(",")]
        elif not isinstance(urls, list):
            raise ValueError("video_urls must be a list or comma-separated string")
            
        if not urls:
            raise ValueError("video_urls cannot be empty")
            
        try:
            logger.info(f"Starting download of {len(urls)} videos")
            
            # Process videos using pure function
            config = MultiDownloadConfig(
                urls=urls,
                output_dir=str(context.artifacts_dir),
                format=self.cfg.video_format,
                mock_mode=self.cfg.mock_mode
            )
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
            return create_mock_videos(config)
            
        return await process_multiple_videos(config)
