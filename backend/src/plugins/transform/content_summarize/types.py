from typing import Dict, Any, List
from dataclasses import dataclass, field

@dataclass
class Theme:
    """Theme identified in content."""
    name: str
    description: str
    relevance: float = 0.0

@dataclass
class SummarizeConfig:
    """Configuration for summarization."""
    text: str
    output_dir: str
    temperature: float = 0.3
    max_themes: int = 5

@dataclass
class SummarizeResult:
    """Result of summarization."""
    summary: str
    key_points: List[str]
    themes: List[Theme]
    metadata: Dict[str, Any] = field(default_factory=dict) 