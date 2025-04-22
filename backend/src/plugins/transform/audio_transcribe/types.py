from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class TranscribeConfig:
    audio_path: Union[str, Path]
    output_dir: Union[str, Path]
    model: str = "tiny"
    language: Optional[str] = None

@dataclass
class Segment:
    start: float
    end: float
    text: str

@dataclass
class TranscribeResult:
    text: str  # Plain text without timestamps
    timestamped_transcript: str  # Text with timestamps
    segments: List[Dict[str, Any]]
    transcript_path: str
    segments_path: str
    metadata: Dict[str, Any] = field(default_factory=dict) 