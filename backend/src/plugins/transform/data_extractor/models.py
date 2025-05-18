# Applying Directives: 3.1 Type Safety
import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

logger = logging.getLogger(__name__)


class DataExtractorInput(BaseModel):
    """Input model for the Data Extractor plugin."""

    content: str | None = Field(None, description="Primary text content for extraction")
    transcript: str | None = Field(None, description="Transcript text for extraction")
    article_text: str | None = Field(None, description="Article text for extraction")

    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["content", "transcript", "article_text"],
            "input_descriptions": {
                "content": "Generic text content",
                "transcript": "Transcript from audio or video",
                "article_text": "Text scraped from an article",
            },
        }
    )


class DataExtractorConfig(BaseModel):
    """Configuration model for the Data Extractor plugin."""

    model_config = ConfigDict(extra='allow') 

    input_context_key: str | None = Field(
        None,
        description=(
            "Specific key in the context containing the input text. "
            "If None, uses the first key found from DataExtractorInput types."
        ),
    )
    extraction_schema: dict[str, Any] = Field(
        ..., description="JSON Schema defining the structure of the data to extract."
    )
    output_context_key: str = Field(
        "extracted_data", description="Key in the context to store the extracted data dictionary."
    )
    output_artifact_filename: str = Field(
        "extracted_data.json", description="Filename for the saved JSON artifact."
    )
    provider_config: dict[str, Any] | None = Field(
        None,
        description="Optional configuration for the AI provider (e.g., model name, temperature).",
    )
    mock_mode: bool = Field(
        False, description="If True, returns mock data without calling the AI provider."
    )

    @field_validator("extraction_schema")
    def validate_extraction_schema(cls, v):
        # Basic validation: ensure it's a dictionary and has 'type': 'object'
        if not isinstance(v, dict):
            raise ValueError("extraction_schema must be a dictionary.") 
        if v.get("type") != "object":
            logger.warning(
                "extraction_schema does not have root 'type': 'object'. " 
                "This might cause issues with validation or LLM interpretation."
            )
        if "properties" not in v:
            logger.warning("extraction_schema is missing the 'properties' field.") 
        return v


class DataExtractorOutput(BaseModel):
    """Output model for the Data Extractor plugin."""

    extracted_data: dict[str, Any] = Field(
        ..., description="The structured data extracted from the text, conforming to the schema."
    )
    artifact_path: str = Field(..., description="Path to the saved JSON artifact file.")


# Helper function to find available context keys based on input model types
def find_available_input_keys(context_keys: set[str], input_types: list[str]) -> list[str]:
    """Finds keys present in the context that match the plugin's input types."""
    return [key for key in input_types if key in context_keys]
