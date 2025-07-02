"""Pydantic models for inline plugin interface."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class InlineConfig(BaseModel):
    """Configuration for inline plugin execution."""

    mode: Literal["expression", "script"] = Field(
        default="expression",
        description="Execution mode: 'expression' for one-liners, 'script' for multi-line code",
    )

    expression: Optional[str] = Field(
        default=None, description="Python expression to evaluate (for expression mode)"
    )

    script: Optional[str] = Field(
        default=None, description="Python script to execute (for script mode)"
    )

    timeout: float = Field(
        default=5.0, ge=0.1, le=60.0, description="Maximum execution time in seconds"
    )

    @model_validator(mode="after")
    def validate_mode_fields(self) -> "InlineConfig":
        """Validate that the appropriate field is provided for the mode."""
        if self.mode == "expression" and not self.expression:
            raise ValueError("Expression is required when mode is 'expression'")
        if self.mode == "script" and not self.script:
            raise ValueError("Script is required when mode is 'script'")
        return self

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "mode": "expression",
                "expression": "sum(values) / len(values) if values else 0",
                "timeout": 5.0,
            }
        }
    )


class InlineInput(BaseModel):
    """Input model for inline plugin.

    The inline plugin is flexible and accepts any inputs through
    the pipeline context. Specific inputs can be defined in the
    pipeline connections.
    """

    # Flexible inputs via context


class InlineOutput(BaseModel):
    """Output model for inline plugin."""

    result: Any = Field(
        description="Direct result from expression mode or main result from script mode"
    )

    outputs: Dict[str, Any] = Field(
        default_factory=dict,
        description="All outputs set by the script (script mode only)",
    )

    execution_time: float = Field(
        description="Time taken to execute the code in seconds"
    )

    logs: List[str] = Field(
        default_factory=list, description="Log messages generated during execution"
    )
