from typing import Dict, Any, Protocol
from dataclasses import dataclass, field
import os
import json
import yt_dlp
import logging
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
from pathlib import Path
import asyncio
import time

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class DownloadConfig:
    output_dir: str
    url: str
    format: str = 'best'
    filename: str | None = None  # If None, will use video ID
    
@dataclass
class DownloadResult:
    video_path: str
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for downloaders
class VideoDownloader(Protocol):
    def download(self, config: DownloadConfig) -> DownloadResult: 
        """Download video from source."""
        ...

# Pure functions for downloading
async def create_mock_video(config: DownloadConfig) -> DownloadResult:
    """Create a mock video file for testing."""
    # Create mock video file
    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    video_path = output_dir / f"mock_video_{int(time.time())}.mp4"
    video_path.touch()  # Create empty file
    
    # Create mock metadata
    metadata = {
        "title": "Mock Video",
        "duration": 120,
        "url": config.url,
        "format": config.format,
        "upload_date": "20240101",
        "uploader": "Mock Uploader",
        "view_count": 1000,
        "like_count": 100,
        "description": "This is a mock video for testing"
    }
    
    return DownloadResult(
        video_path=video_path,
        metadata=metadata
    )

def _get_video_id(url: str) -> str:
    """Extract video ID from URL."""
    if "youtube.com" in url or "youtu.be" in url:
        # Handle both youtube.com/watch?v=ID and youtu.be/ID formats
        if "v=" in url:
            return url.split("v=")[1].split("&")[0]
        else:
            return url.split("/")[-1].split("?")[0]
    return "video"  # Fallback for non-YouTube URLs

def download_youtube_video(config: DownloadConfig) -> DownloadResult:
    """Download a video from YouTube."""
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Use provided filename or generate one from video ID
    filename = config.filename or f"video_{_get_video_id(config.url)}.mp4"
    output_path = os.path.join(config.output_dir, filename)
    
    logger.info(f"Downloading video from {config.url} to {output_path}")
    
    ydl_opts = {
        'format': config.format,
        'outtmpl': output_path,
        'quiet': False,  # Enable output for debugging
        'progress_hooks': [lambda d: logger.info(f"Download progress: {d.get('status', 'unknown')}")],
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            logger.info("Extracting video info...")
            info = ydl.extract_info(config.url, download=True)
            logger.info("Video info extracted successfully")
            
            if not os.path.exists(output_path):
                raise RuntimeError(f"Video file not found at {output_path}")
            
            logger.info(f"Video downloaded successfully to {output_path}")
            
            return DownloadResult(
                video_path=output_path,
                metadata={
                    "format": config.format,
                    "source": config.url,
                    "title": info.get("title", ""),
                    "duration": info.get("duration", 0),
                    "view_count": info.get("view_count", 0),
                    "uploader": info.get("uploader", ""),
                    "video_id": _get_video_id(config.url)
                }
            )
    except Exception as e:
        logger.error(f"Failed to download video: {str(e)}")
        raise RuntimeError(f"Failed to download video: {str(e)}")

def update_context(result: DownloadResult) -> Dict[str, Any]:
    """Update context with download results."""
    return {
        "video_path": result.video_path,
        "video_metadata": result.metadata
    }

@dataclass
class VideoDownloadPluginConfig:
    mock_mode: bool = False
    video_format: str = "best"

class VideoDownloadPlugin(PluginBase):
    """Plugin for downloading videos from YouTube or other supported platforms.
    
    Requirements:
        - video_url: URL of the video to download
        
    Outputs:
        - video_path: Path to the downloaded video file
        - video_metadata: Dictionary containing video metadata (title, duration, etc)
        
    Config Options:
        - video_format: Format to download (default: "best")
        - mock_mode: If True, creates a mock video instead of downloading (default: False)
    """
    
    requirements = ["video_url"]
    outputs = ["video_path", "video_metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"video_url"}  # Accepts video URLs (YouTube, etc.)
    OUTPUT_TYPES = {"video_file", "video_metadata"}  # Produces video file and metadata
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "video_url": "Single video URL to process",
        "video_file": "Single video file to process",
        "video_metadata": "Metadata about the downloaded video"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = VideoDownloadPluginConfig(
            mock_mode=config.get("mock_mode", False),
            video_format=config.get("video_format", "best")
        )

    @property
    def downloader(self):
        """Get or create a yt-dlp downloader instance."""
        if not hasattr(self, '_downloader'):
            self._downloader = yt_dlp.YoutubeDL({'format': 'best'})
        return self._downloader

    async def download(self, config: DownloadConfig) -> DownloadResult:
        """Download a video from the given URL.
        
        Args:
            config: Download configuration
            
        Returns:
            DownloadResult with video path and metadata
        """
        if self.get_config("mock_mode", False):
            return await self.create_mock_video(config)
            
        return await self.download_youtube_video(config)

    async def create_mock_video(self, config: DownloadConfig) -> DownloadResult:
        """Create a mock video result for testing."""
        mock_path = Path(config.output_dir) / "mock_video.mp4"
        mock_path.write_text("Mock video content")
        
        return DownloadResult(
            video_path=str(mock_path),
            metadata={
                "title": "Mock Video",
                "duration": 120,
                "format": "mp4"
            }
        )

    async def download_youtube_video(self, config: DownloadConfig) -> DownloadResult:
        """Download a video from YouTube.
        
        Args:
            config: Download configuration
            
        Returns:
            DownloadResult with video path and metadata
        """
        try:
            # Extract info first
            info = await asyncio.to_thread(self.downloader.extract_info, config.url, download=False)
            
            # Prepare output path using video ID
            video_id = info['id']
            output_path = Path(config.output_dir) / f"{video_id}.mp4"
            
            # Configure downloader with specific output template
            ydl_opts = {
                'format': 'best',
                'outtmpl': str(output_path),
                'quiet': False
            }
            
            # Create new downloader with our options
            downloader = yt_dlp.YoutubeDL(ydl_opts)
            
            # Download with progress tracking
            self.logger.info(f"Downloading video from {config.url}")
            await asyncio.to_thread(
                downloader.download,
                [config.url]
            )
            
            return DownloadResult(
                video_path=str(output_path),
                metadata={
                    "title": info.get("title", "Unknown"),
                    "duration": info.get("duration"),
                    "format": info.get("format"),
                    "url": config.url,
                    "video_id": video_id
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to download video: {str(e)}")
            raise

    async def run(self, context: PraxisContext) -> None:
        """Run the video download plugin."""
        self.validate_requirements(context)

        download_config = DownloadConfig(
            url=context["video_url"],
            output_dir=context.artifacts_dir,
            format=self.cfg.video_format
        )

        try:
            logger.info(f"Starting video download from {download_config.url}")
            result = await self.download(download_config)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            await context.save_artifact(
                "video_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Video download completed successfully: {result.video_path}")
            
        except Exception as e:
            logger.error(f"Failed to download video: {str(e)}")
            raise
