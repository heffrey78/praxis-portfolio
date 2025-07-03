"""Data schema models for structured agent data collection.

This module provides Pydantic models and utilities for defining structured
data schemas that agents can use with OpenAI's structured outputs feature.
"""

from typing import Any, Dict, Optional, Type

from pydantic import BaseModel, ConfigDict, Field, create_model

# Configuration for data schema behavior
DataSchemaConfig = ConfigDict(
    # Don't allow extra fields for OpenAI structured outputs compatibility
    extra="forbid",
    # Use enum values in JSON schema
    use_enum_values=True,
)


def create_data_schema_from_dict(
    schema_dict: Dict[str, Any], name: str = "DataCollectionSchema"
) -> Type[BaseModel]:
    """Create a Pydantic model from a schema dictionary.

    This allows pipeline configurations to define schemas in YAML
    and have them converted to proper Pydantic models.

    Args:
        schema_dict: Dictionary containing schema definition with:
            - properties: Dict of field definitions
            - required: List of required field names
        name: Name for the generated model class

    Returns:
        A Pydantic model class
    """
    properties = schema_dict.get("properties", {})
    required_fields = set(schema_dict.get("required", []))

    # Build field definitions for Pydantic with proper typing
    field_definitions: Dict[str, Any] = {}
    for field_name, field_info in properties.items():
        field_type = _get_python_type(field_info.get("type", "string"))
        description = field_info.get("description", "")

        if field_name in required_fields:
            field_definitions[field_name] = (field_type, Field(description=description))
        else:
            # Use default parameter instead of positional argument for Optional fields
            field_definitions[field_name] = (
                Optional[field_type],
                Field(default=None, description=description),
            )

    # Create the model dynamically
    return create_model(name, __config__=DataSchemaConfig, **field_definitions)


def _get_python_type(json_type: str) -> Type:
    """Convert JSON schema type to Python type."""
    type_mapping = {
        "string": str,
        "number": float,
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    return type_mapping.get(json_type, str)


# Example pre-defined schemas that pipelines can reference
class BasicUserInfoSchema(BaseModel):
    """Basic user information collection schema."""

    model_config = DataSchemaConfig

    name: str = Field(description="User's full name")
    email: str = Field(description="User's email address")


class DeveloperSurveySchema(BaseModel):
    """Developer survey data collection schema."""

    model_config = DataSchemaConfig

    name: str = Field(description="Developer's name")
    email: str = Field(description="Developer's email address")
    favorite_language: str = Field(description="Favorite programming language")
    years_experience: Optional[int] = Field(
        default=None, description="Years of programming experience"
    )


# Schema registry for named schemas
SCHEMA_REGISTRY: Dict[str, Type[BaseModel]] = {
    "basic_user_info": BasicUserInfoSchema,
    "developer_survey": DeveloperSurveySchema,
}


def get_schema_by_name(name: str) -> Optional[Type[BaseModel]]:
    """Get a pre-defined schema by name."""
    return SCHEMA_REGISTRY.get(name)
