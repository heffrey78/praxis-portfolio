from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any

@dataclass
class PipelineContext:
    output_dir: str
    chapters: Optional[List[Dict[str, Any]]] = None
    transcript: Optional[str] = None
    summary: Optional[str] = None
    chapter_summaries: Optional[List[str]] = None
    qa_pairs: Optional[List[Dict[str, Any]]] = field(default_factory=list)
    transcript_path: Optional[str] = None
    chapters_path: Optional[str] = None 