from typing import Dict, Any, Protocol, Optional, cast
from dataclasses import dataclass, field
import os
import json
import yt_dlp
import logging
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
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
    filename: Optional[str] = None  # If None, will use video ID
    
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
    
    video_path = str(output_dir / f"mock_video_{int(time.time())}.mp4")
    Path(video_path).touch()  # Create empty file
    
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
            
            if info is None:
                raise RuntimeError("Failed to extract video information")
            
            # Cast info to Dict to help type checking
            info_dict: Dict[str, Any] = dict(info)
                
            return DownloadResult(
                video_path=str(output_path),  # Ensure string path
                metadata={
                    "format": config.format,
                    "source": config.url,
                    "title": info_dict.get("title", ""),
                    "duration": info_dict.get("duration", 0),
                    "view_count": info_dict.get("view_count", 0),
                    "uploader": info_dict.get("uploader", ""),
                    "video_id": _get_video_id(config.url)
                }
            )
    except Exception as e:
        logger.error(f"Failed to download video: {str(e)}")
        raise RuntimeError(f"Failed to download video: {str(e)}")

@dataclass
class VideoDownloadPluginConfig:
    mock_mode: bool = False
    video_format: str = "bestvideo+bestaudio/best"

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'VideoDownloadPluginConfig':
        if config is None:
            config = {}
        return cls(
            mock_mode=config.get("mock_mode", False),
            video_format=config.get("video_format", "bestvideo+bestaudio/best")
        )

class VideoDownloadPlugin(PluginBase):
    """Plugin for downloading videos from YouTube or other supported platforms.
    
    Requirements:
        - video_url: URL of the video to download
        
    Outputs:
        - video_path: Path to the downloaded video file
        - video_metadata: Dictionary containing video metadata (title, duration, etc)
        
    Config Options:
        - video_format: Format to download (default: "bestvideo+bestaudio/best")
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
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        self.cfg = VideoDownloadPluginConfig.from_dict(config)
        # Initialize downloader with default options
        self._downloader = yt_dlp.YoutubeDL({'format': 'bestvideo+bestaudio/best'})

    async def download(self, config: DownloadConfig) -> DownloadResult:
        """Download a video from the given URL.
        
        Args:
            config: Download configuration
            
        Returns:
            DownloadResult with video path and metadata
        """
        if self.get_config("mock_mode", False):
            return await create_mock_video(config)
            
        return await self.download_youtube_video(config)

    async def create_mock_video(self, config: DownloadConfig) -> DownloadResult:
        """Create a mock video result for testing."""
        mock_path = str(Path(config.output_dir) / "mock_video.mp4")
        Path(mock_path).touch()  # Create empty file
        
        return DownloadResult(
            video_path=mock_path,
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
            info = await asyncio.to_thread(self._downloader.extract_info, config.url, download=False)
            if not info:
                raise ValueError(f"Failed to extract video info from {config.url}")
            
            # Prepare output path using video ID
            video_id = info.get('id')
            if not video_id:
                raise ValueError(f"Failed to get video ID from {config.url}")
                
            # Create base output path without extension to let yt-dlp add the appropriate one
            output_dir = Path(config.output_dir)
            output_template = str(output_dir / f"{video_id}")
            
            # Configure downloader with specific output template
            # Use a more flexible format selector with mp4 preference
            format_with_fallback = config.format if config.format != "best" else "bestvideo+bestaudio/best"
            
            ydl_opts = {
                'format': format_with_fallback,
                'outtmpl': output_template,
                'quiet': False,
                'merge_output_format': 'mp4',  # Force merged output to be mp4
                'postprocessors': [{
                    'key': 'FFmpegVideoConvertor',
                    'preferedformat': 'mp4',  # Ensure final output is mp4
                }]
            }
            
            # Create new downloader with our options
            downloader = yt_dlp.YoutubeDL(ydl_opts)
            
            # Download with progress tracking
            self.logger.info(f"Downloading video from {config.url} with format {format_with_fallback}")
            download_info = await asyncio.to_thread(
                downloader.extract_info,
                config.url,
                download=True
            )
            
            # Check if download was successful and find the output file
            if not download_info:
                raise ValueError(f"Failed to download video from {config.url}")
            
            # Determine actual output path
            # First check for the requested mp4 file
            expected_mp4_path = f"{output_template}.mp4"
            if os.path.exists(expected_mp4_path):
                actual_output_path = expected_mp4_path
            else:
                # Look for any file with the video_id as base name
                possible_files = list(output_dir.glob(f"{video_id}.*"))
                if not possible_files:
                    raise ValueError(f"Download completed but could not find output file for {video_id}")
                actual_output_path = str(possible_files[0])
            
            self.logger.info(f"Video downloaded to: {actual_output_path}")
            
            # Create metadata with safe dictionary access
            metadata: Dict[str, Any] = {
                "title": info.get("title", "Unknown"),
                "duration": info.get("duration", 0),
                "format": info.get("format", "unknown"),
                "url": config.url,
                "video_id": video_id,
                "original_filename": actual_output_path
            }
            
            return DownloadResult(
                video_path=actual_output_path,
                metadata=metadata
            )
            
        except Exception as e:
            # If format is not available, try again with a more general format
            if "Requested format is not available" in str(e) and config.format != "bestvideo+bestaudio/best":
                self.logger.warning(f"Format {config.format} not available, falling back to general best format")
                
                # Create a new config with a more flexible format
                fallback_config = DownloadConfig(
                    url=config.url,
                    output_dir=config.output_dir,
                    format="bestvideo+bestaudio/best",
                    filename=config.filename
                )
                
                # Retry with the fallback config
                return await self.download_youtube_video(fallback_config)
                
            self.logger.error(f"Failed to download video: {str(e)}")
            raise

    async def run(self, context: PipelineContext) -> None:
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
            context["video_path"] = result.video_path
            context["video_metadata"] = result.metadata
            
            # Save metadata artifact
            metadata_path = Path(context.artifacts_dir) / "video_metadata.json"
            metadata_path.write_text(json.dumps(result.metadata, indent=2))
            
            logger.info(f"Video download completed successfully: {result.video_path}")
            
        except Exception as e:
            logger.error(f"Failed to download video: {str(e)}")
            raise
