from dataclasses import dataclass
from datetime import timedelta
from typing import Optional


@dataclass
class VideoSegment:
    """Represents a segment of video content."""
    start_time: timedelta
    end_time: timedelta
    transcript: str
    summary: Optional[str] = None
    screenshot_path: Optional[str] = None
    ocr_text: Optional[str] = None 