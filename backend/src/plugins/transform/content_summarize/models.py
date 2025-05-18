from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, ConfigDict

class ContentSummarizeInput(BaseModel):
    """Input for content summarization."""
    text: str = Field(
        ...,
        description="Text content to summarize"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "text_content",
            "compatible_with": ["text", "content", "transcript"]
        }
    )

class Theme(BaseModel):
    """Theme identified in content."""
    name: str = Field(..., description="Theme name")
    description: str = Field(..., description="Description of the theme")
    relevance: float = Field(0.0, description="Relevance score (0-1)")

class ContentSummarizeOutput(BaseModel):
    """Output from content summarization."""
    summary: str = Field(
        ...,
        description="High-level summary of the content"
    )
    key_points: List[str] = Field(
        ...,
        description="List of key points from the content"
    )
    themes: List[Theme] = Field(
        ...,
        description="List of identified themes"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata about the summarization"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "summary_content",
            "compatible_with": ["summary", "analysis"]
        }
    )

class ContentSummarizeConfig(BaseModel):
    """Configuration for content summarization plugin."""
    temperature: float = Field(0.3, description="Temperature for AI API calls")
    max_themes: int = Field(5, description="Maximum number of themes to identify")
    mock_mode: bool = Field(False, description="Use mock data instead of real processing")
    model: Optional[str] = Field(None, description="The specific LLM model to use (e.g., 'gpt-4o-mini', 'claude-3-opus-20240229'). If None, uses a default model for the task.") 