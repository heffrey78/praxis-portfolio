"""Core pipeline classes for processing different types of content."""
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, TypeVar, Generic
from abc import ABC, abstractmethod
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

@dataclass
class PipelineContext:
    """Base context for all pipeline stages."""
    output_dir: str = field(default='backend/downloads')
    transcript: Optional[str] = None
    summary: Optional[str] = None
    transcript_path: Optional[str] = None
    metadata_path: Optional[str] = None
    chapters_path: Optional[str] = None
    chapters: Optional[List[Dict[str, Any]]] = None
    chapter_summaries: Optional[List[Dict[str, Any]]] = None
    qa_pairs: Optional[List[Dict[str, Any]]] = field(default_factory=list)
    encoding: Optional[Any] = None
    overview: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        """Initialize lists and ensure output_dir is a string."""
        if isinstance(self.output_dir, Path):
            self.output_dir = str(self.output_dir)
        if self.chapters is None:
            self.chapters = []
        if self.chapter_summaries is None:
            self.chapter_summaries = []
        if self.qa_pairs is None:
            self.qa_pairs = []

@dataclass
class WebContext:
    """Context for web content processing."""
    source: str  # URL to process
    base: PipelineContext = field(default_factory=lambda: PipelineContext())
    chapters: Optional[List[Dict[str, Any]]] = None
    chapter_summaries: Optional[List[Dict[str, Any]]] = None
    qa_pairs: Optional[List[Dict[str, Any]]] = field(default_factory=list)
    encoding: Optional[Any] = None
    overview: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Initialize lists."""
        if self.chapters is None:
            self.chapters = []
        if self.chapter_summaries is None:
            self.chapter_summaries = []
        if self.qa_pairs is None:
            self.qa_pairs = []

@dataclass
class AudioContext:
    """Context for audio content processing."""
    source: str  # URL or file path
    base: PipelineContext = field(default_factory=lambda: PipelineContext())
    is_video: bool = True
    audio_path: Optional[Path] = None
    transcript_segments: Optional[List[Dict[str, Any]]] = None
    whisper_model_name: str = "tiny"
    segment_duration: int = 300

    def __post_init__(self):
        """Initialize lists."""
        if self.transcript_segments is None:
            self.transcript_segments = []

@dataclass
class VideoContext:
    """Context for video content processing."""
    video_url: str
    base: PipelineContext = field(default_factory=lambda: PipelineContext())
    video_path: Optional[Path] = None
    fps: Optional[float] = None
    total_frames: int = 0
    scenes: List[Any] = field(default_factory=list)
    main_speaker_id: Optional[int] = None
    screenshots: List[Dict[str, Any]] = field(default_factory=list)
    face_embeddings: List[Any] = field(default_factory=list)
    face_counts: Dict[int, int] = field(default_factory=dict)
    min_scene_length: float = 2.0
    threshold: float = 20.0
    min_segment_duration: float = 10.0
    enable_ocr: bool = False
    video_title: Optional[str] = None
    video_description: Optional[str] = None
    video_keywords: Optional[List[str]] = None

# Type variable for generic pipeline stages
T = TypeVar('T')

class PipelineStage(Generic[T], ABC):
    """Abstract base class for pipeline stages that can specify their context type."""
    
    @abstractmethod
    def process(self, context: T) -> T:
        """Process the current stage and update context."""
        pass

    def validate_dependencies(self, context: T) -> bool:
        """Validate that required dependencies are present in context."""
        return True

    def log_stage_start(self):
        """Log stage start with stage name."""
        logger.info(f"Starting {self.__class__.__name__}")

    def log_stage_complete(self):
        """Log stage completion with stage name."""
        logger.info(f"Completed {self.__class__.__name__}")

# For backward compatibility
PipelineContext = PipelineContext 