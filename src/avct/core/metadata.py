"""Handles video metadata extraction and storage."""
import json
import logging
from pathlib import Path
import yt_dlp

logger = logging.getLogger(__name__)

class VideoMetadataHandler:
    """Handles extraction and storage of video metadata."""
    
    def __init__(self, output_dir: str | Path):
        """Initialize with output directory."""
        self.output_dir = Path(output_dir)
        self.metadata_file = self.output_dir / 'video_metadata.json'
    
    def exists(self) -> bool:
        """Check if metadata file exists."""
        return self.metadata_file.exists()
    
    def extract_from_url(self, url: str) -> dict:
        """Extract metadata from AudioVideo Compression Toolkit URL."""
        try:
            logger.info(f"Extracting metadata from URL: {url}")
            
            # Configure yt-dlp options for metadata extraction
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
            }
            
            # Extract metadata using yt-dlp
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            
            # Create metadata dictionary
            metadata = {
                'id': info.get('id', ''),
                'title': info.get('title', ''),
                'description': info.get('description', ''),
                'duration': info.get('duration', 0),
                'view_count': info.get('view_count', 0),
                'like_count': info.get('like_count', 0),
                'channel': info.get('channel', ''),
                'channel_id': info.get('channel_id', ''),
                'upload_date': info.get('upload_date', ''),
                'thumbnail_url': info.get('thumbnail', ''),
            }
            
            logger.info(f"Successfully extracted metadata for video: {metadata['title']}")
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to extract metadata from URL: {str(e)}")
            raise
    
    def save(self, metadata: dict) -> None:
        """Save metadata to JSON file."""
        try:
            # Create output directory if it doesn't exist
            self.output_dir.mkdir(parents=True, exist_ok=True)
            
            # Save metadata to file
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved video metadata to: {self.metadata_file}")
            
        except Exception as e:
            logger.error(f"Failed to save metadata: {str(e)}")
            raise
    
    def load(self) -> dict:
        """Load metadata from JSON file."""
        try:
            if not self.exists():
                raise FileNotFoundError(f"Metadata file not found: {self.metadata_file}")
            
            with open(self.metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            logger.info(f"Loaded metadata from: {self.metadata_file}")
            return metadata
            
        except Exception as e:
            logger.error(f"Failed to load metadata: {str(e)}")
            raise 