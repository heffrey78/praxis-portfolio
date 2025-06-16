from pathlib import Path
from typing import Any, Dict

from pydantic import BaseModel, ConfigDict, Field


class WebScrapeInput(BaseModel):
    """Input model for WebScrapePlugin."""

    url: str = Field(..., description="URL of the webpage to scrape")

    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "web_url",
            "compatible_with": ["url", "web_url"],
        }
    )


class WebScrapeConfig(BaseModel):
    """Configuration model for WebScrapePlugin."""

    base_url: str = Field(
        "https://r.jina.ai", description="Base URL for scraping service"
    )
    mock_mode: bool = Field(False, description="Enable mock mode for testing")


class WebScrapeOutput(BaseModel):
    """Output model for WebScrapePlugin."""

    text: str = Field(..., description="Raw text content from the webpage")
    metadata: Dict[str, Any] = Field(
        ..., description="Metadata extracted from the webpage"
    )
    transcript: str = Field(
        ..., description="Alias for text content, for compatibility"
    )
    text_file_path: Path = Field(..., description="Path to the saved text file")
    metadata_file_path: Path = Field(..., description="Path to the saved metadata file")
    output_dir: Path = Field(..., description="Directory where artifacts are saved")

    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "web_content",
            "compatible_with": [
                "text",
                "content",
                "transcript",
                "metadata",
                "web_content",
            ],
        }
    )
