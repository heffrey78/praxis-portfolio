from typing import Dict, Any, Protocol
from dataclasses import dataclass, field
import os
import json
import yt_dlp
import logging
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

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
def create_mock_video(config: DownloadConfig) -> DownloadResult:
    """Create a mock video file for testing."""
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Use provided filename or generate one from video ID
    filename = config.filename or f"video_{_get_video_id(config.url)}.mp4"
    output_path = os.path.join(config.output_dir, filename)
    
    # Create an empty file
    with open(output_path, 'wb') as f:
        f.write(b'mock video content')
    
    video_id = _get_video_id(config.url)
    return DownloadResult(
        video_path=output_path,
        metadata={
            "format": config.format,
            "source": "mock",
            "url": config.url,
            "title": f"Mock Video {video_id}",
            "duration": 120,
            "view_count": 1000,
            "uploader": "Mock User",
            "video_id": video_id
        }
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

    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config: Dict[str, Any] = None
    ):
        super().__init__(openai_client, artifact_manager, config)
        config = config or {}
        self.cfg = VideoDownloadPluginConfig(
            mock_mode=config.get("mock_mode", False),
            video_format=config.get("video_format", "best")
        )

    async def run(self, context: AVCTContext) -> None:
        """Run the video download plugin."""
        self.validate_requirements(context)

        download_config = DownloadConfig(
            url=context["video_url"],
            output_dir=context.artifacts_dir,
            format=self.cfg.video_format
        )

        try:
            logger.info(f"Starting video download from {download_config.url}")
            result = (
                create_mock_video(download_config) if self.cfg.mock_mode
                else download_youtube_video(download_config)
            )
            
            # Update context with results
            context.update(update_context(result))
            
            # Save metadata artifact
            context.save_artifact(
                "video_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"Video download completed successfully: {result.video_path}")
            
        except Exception as e:
            logger.error(f"Failed to download video: {str(e)}")
            raise
