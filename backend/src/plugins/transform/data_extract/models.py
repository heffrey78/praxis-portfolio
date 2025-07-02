"""Pydantic models for data extraction plugin."""

import logging
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)


class DataExtractInput(BaseModel):
    """Input model for the Data Extractor plugin."""

    content: Optional[str] = Field(None, description="Text content for extraction")
    text: Optional[str] = Field(None, description="Alternative text input field")


class DataExtractConfig(BaseModel):
    """Configuration model for the Data Extractor plugin."""

    extraction_schema: Dict[str, Any] = Field(
        ..., description="JSON Schema defining the structure of the data to extract."
    )

    output_artifact_filename: str = Field(
        "extracted_data.json", description="Filename for the saved JSON artifact."
    )

    provider_config: Optional[Dict[str, Any]] = Field(
        None,
        description="Optional configuration for the AI provider (e.g., model name, temperature).",
    )

    mock_mode: bool = Field(
        False, description="If True, returns mock data without calling the AI provider."
    )

    @field_validator("extraction_schema")
    @classmethod
    def validate_extraction_schema(cls, v: Any) -> Dict[str, Any]:
        """Validate the extraction schema."""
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


class DataExtractOutput(BaseModel):
    """Output model for the Data Extractor plugin."""

    extracted_data: Dict[str, Any] = Field(
        ...,
        description="The structured data extracted from the text, conforming to the schema.",
    )

    artifact_path: str = Field(..., description="Path to the saved JSON artifact file.")
