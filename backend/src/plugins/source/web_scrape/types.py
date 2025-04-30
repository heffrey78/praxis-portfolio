from typing import Dict, Any, Tuple
from dataclasses import dataclass

@dataclass
class ScrapeConfig:
    """Internal configuration for scraping logic."""
    url: str
    base_url: str = 'https://r.jina.ai'
    mock_mode: bool = False

@dataclass
class ScrapeResult:
    """Internal result structure for scraping logic."""
    text: str
    metadata: Dict[str, Any]
    sanitized_url: str 