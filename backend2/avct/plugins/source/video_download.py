from typing import Dict, Any, Optional, Tuple, Protocol
from dataclasses import dataclass, field
import os
import json
import yt_dlp
import logging
from pathlib import Path
from ..plugin_base import PluginBase
from avct.context import AVCTContext

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class DownloadConfig:
    output_dir: str
    url: str
    format: str = 'best'
    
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
    output_path = os.path.join(config.output_dir, "video.mp4")
    
    # Create an empty file
    with open(output_path, 'wb') as f:
        f.write(b'mock video content')
    
    return DownloadResult(
        video_path=output_path,
        metadata={
            "format": config.format,
            "source": "mock",
            "url": config.url
        }
    )

def download_youtube_video(config: DownloadConfig) -> DownloadResult:
    """Download a video from YouTube."""
    os.makedirs(config.output_dir, exist_ok=True)
    output_path = os.path.join(config.output_dir, "video.mp4")
    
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
                    "uploader": info.get("uploader", "")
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
        config=None,
        video_format: str = "best",
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.mock_mode = mock_mode
        self.video_format = video_format
        
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.video_format = config.get("video_format", self.video_format)

    async def run(self, context: AVCTContext) -> None:
        """Run the video download plugin."""
        if "video_url" not in context:
            raise ValueError("No video URL provided")

        download_config = DownloadConfig(
            url=context["video_url"],
            output_dir=context.artifacts_dir,
            format=self.video_format
        )

        try:
            logger.info(f"Starting video download from {download_config.url}")
            result = (
                create_mock_video(download_config) if self.mock_mode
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
