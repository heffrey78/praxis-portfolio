"""Base classes and interfaces for the AudioVideo Compression Toolkit Optimizer."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from datetime import timedelta
import os
import logging

from avct.core.processing_options import ProcessingOptions
from avct.core.video_segment import VideoSegment

# Configure logger
logger = logging.getLogger(__name__)

class ContentExtractor(ABC):
    """Base class for content extractors."""

class ContentProcessor(ABC):
    """Base class for content processors."""
    
    @abstractmethod
    def process(self, segments: List[VideoSegment]) -> List[VideoSegment]:
        """Process video segments."""
        pass

class BaseProcessor:
    """Base class for video and audio processors."""
    
    def __init__(self, openai_api_key: Optional[str] = None, model: str = 'gpt-4o'):
        self.openai_api_key = openai_api_key
        self.model = model
        self.logger = logging.getLogger(self.__class__.__name__)

    def _validate_options(self, options: ProcessingOptions) -> None:
        """Validate processing options."""
        if not isinstance(options, ProcessingOptions):
            raise ValueError("Options must be a ProcessingOptions instance")

    def _create_output_files(self, output_dir: str, prefix: str, options: ProcessingOptions) -> Dict[str, str]:
        """Create output files based on selected options."""
        results = {}
        
        if options.transcript:
            results['transcript_path'] = os.path.join(output_dir, f"{prefix}_transcript.txt")
        if options.transcript_errors:
            results['transcript_errors_path'] = os.path.join(output_dir, f"{prefix}_transcript_errors.json")
        if options.transcript_summary:
            results['summary_path'] = os.path.join(output_dir, f"{prefix}_summary.txt")
        if options.chapters:
            results['chapters_path'] = os.path.join(output_dir, f"{prefix}_chapters.txt")
        if options.chapter_summary:
            results['chapter_summary_path'] = os.path.join(output_dir, f"{prefix}_chapter_summary.txt")
        return results
