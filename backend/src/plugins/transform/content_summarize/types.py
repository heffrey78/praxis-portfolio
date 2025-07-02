from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Import the Pydantic model
from src.plugins.transform.content_summarize.models import Theme as ThemeModel


@dataclass
class SummarizeConfig:
    """Configuration for summarization."""

    text: str
    output_dir: str
    temperature: float = 0.3
    max_themes: int = 5
    model: Optional[str] = None


@dataclass
class SummarizeResult:
    """Result of summarization."""

    summary: str
    key_points: List[str]
    themes: List[ThemeModel]  # Use the imported Pydantic model
    metadata: Dict[str, Any] = field(default_factory=dict)
