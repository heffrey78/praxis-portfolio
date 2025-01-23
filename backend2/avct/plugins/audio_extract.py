from typing import Dict, Any, Optional
import os
import json
import logging
import yt_dlp
from pathlib import Path
from .plugin_base import PluginBase
from ..context import AVCTContext

logger = logging.getLogger(__name__)

class MockAudioExtractor:
    def extract(self, video_path: str, output_dir: str) -> str:
        # Create a mock audio file
        output_path = os.path.join(output_dir, "audio.mp3")
        with open(output_path, "wb") as f:
            f.write(b"mock audio content")
        return output_path

class AudioExtractPlugin(PluginBase):
    def __init__(self, mock_mode: bool = False):
        self.mock_mode = mock_mode
        
    async def run(self, context: AVCTContext) -> None:
        if "video_path" not in context:
            raise ValueError("No video path provided")
            
        video_path = context["video_path"]
        output_dir = context.artifacts_dir
        os.makedirs(output_dir, exist_ok=True)
        
        try:
            if self.mock_mode:
                extractor = MockAudioExtractor()
            else:
                from yt_dlp import YoutubeDL
                extractor = YoutubeDL({
                    'format': 'bestaudio/best',
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                    }],
                    'outtmpl': os.path.join(output_dir, '%(title)s.%(ext)s')
                })
                
            audio_path = extractor.extract(video_path, output_dir)
            context["audio_path"] = audio_path
            logger.info(f"Extracted audio to {audio_path}")
            
        except Exception as e:
            logger.error(f"Failed to extract audio: {str(e)}")
            raise
