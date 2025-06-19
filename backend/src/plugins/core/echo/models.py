"""Pydantic models for echo plugin interface."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field


class EchoInput(BaseModel):
    """Input interface for echo plugin.

    This plugin accepts any input and echoes it back, making it ideal for testing.
    """

    # We don't require any specific inputs - the plugin works with config only
    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["*"],  # Accept any input type
            "input_descriptions": {
                "*": "Echo plugin accepts any input type for testing"
            },
        }
    )


class EchoConfig(BaseModel):
    """Configuration for echo plugin."""

    echo_value: Any = Field(
        None,
        description="Value to echo back. Can be any type. Supports ${} expressions.",
    )

    set_context: Optional[Dict[str, Any]] = Field(
        None,
        description="Dictionary of values to set in the context. Supports ${} expressions in values.",
    )

    delay: float = Field(
        0.0,
        description="Delay in seconds before returning (useful for testing async behavior)",
    )

    should_fail: bool = Field(
        False,
        description="If true, the plugin will raise an exception (for testing error handling)",
    )

    error_message: Optional[str] = Field(
        None, description="Custom error message when should_fail is true"
    )

    append_to_list: Optional[str] = Field(
        None, description="Name of a list in context to append the echo_value to"
    )


class EchoOutput(BaseModel):
    """Output interface for echo plugin."""

    echoed_value: Any = Field(..., description="The value that was echoed")

    context_updates: Dict[str, Any] = Field(
        default_factory=dict, description="Any context values that were set"
    )

    message: str = Field("Echo completed", description="Status message")

    # Output all common types to allow easy connection to other plugins
    model_config = ConfigDict(
        json_schema_extra={
            "output_types": ["echoed_value", "text", "data", "result", "output"],
            "output_descriptions": {
                "echoed_value": "The echoed value",
                "text": "Text representation of the echoed value",
                "data": "The echoed data",
                "result": "The echo result",
                "output": "Generic output",
            },
        }
    )
