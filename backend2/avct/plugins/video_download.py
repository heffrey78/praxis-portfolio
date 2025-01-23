from typing import Dict, Any, Optional
import os
import json
import yt_dlp
import logging
from pathlib import Path
from .plugin_base import PluginBase
from ..context import AVCTContext

logger = logging.getLogger(__name__)

class MockDownloader:
    def download(self, url: str, output_dir: str) -> str:
        # Create a mock video file
        output_path = os.path.join(output_dir, "video.mp4")
        with open(output_path, "wb") as f:
            f.write(b"mock video content")
        return output_path

class VideoDownloadPlugin(PluginBase):
    def __init__(self, mock_mode: bool = False):
        self.mock_mode = mock_mode
        
    async def run(self, context: AVCTContext) -> None:
        if "video_url" not in context:
            raise ValueError("No video URL provided")
            
        video_url = context["video_url"]
        output_dir = context.artifacts_dir
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            if self.mock_mode:
                downloader = MockDownloader()
            else:
                from yt_dlp import YoutubeDL
                downloader = YoutubeDL({
                    'format': 'best',
                    'outtmpl': os.path.join(output_dir, '%(title)s.%(ext)s')
                })
                
            video_path = downloader.download(video_url, output_dir)
            context["video_path"] = video_path
            logger.info(f"Downloaded video to {video_path}")
            
        except Exception as e:
            logger.error(f"Failed to download video: {str(e)}")
            raise
