"""Pydantic models for shell command plugin interface."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .types import DANGEROUS_PATTERNS


class ShellCommandInput(BaseModel):
    """Input interface for shell command plugin."""

    # No required inputs - command comes from config
    # But accept any inputs for use in environment variables
    model_config = ConfigDict(
        extra="allow",  # Allow any additional fields
        json_schema_extra={
            "input_types": ["*"],  # Accept any input type
            "input_descriptions": {
                "*": "Shell command plugin accepts any inputs for use in environment variables"
            },
        },
    )


class ShellCommandConfig(BaseModel):
    """Configuration for shell command execution."""

    command: str = Field(
        ...,
        description="Shell command to execute",
        examples=["kubectl get pods -n production -o json", "echo 'Hello, World!'"],
    )

    timeout: int = Field(
        default=600,  # 10 minutes
        ge=1,
        le=3600,  # 1 hour max
        description="Command timeout in seconds",
    )

    working_dir: Optional[str] = Field(
        default=None, description="Working directory for command execution"
    )

    env: Dict[str, str] = Field(
        default_factory=dict, description="Additional environment variables"
    )

    parse_mode: Literal["text", "json"] = Field(
        default="text", description="How to parse stdout"
    )

    success_exit_codes: List[int] = Field(
        default=[0], description="Exit codes that indicate success"
    )

    capture_stderr: bool = Field(
        default=True, description="Whether to capture stderr separately"
    )

    @field_validator("command")
    @classmethod
    def validate_command_safety(cls, v: str) -> str:
        """Validate command against dangerous patterns."""
        for pattern_info in DANGEROUS_PATTERNS:
            if pattern_info.pattern.search(v):
                raise ValueError(
                    f"Command blocked: {pattern_info.description} "
                    f"(severity: {pattern_info.severity})"
                )
        return v

    @field_validator("working_dir")
    @classmethod
    def validate_working_dir(cls, v: Optional[str]) -> Optional[str]:
        """Validate working directory if provided."""
        if v is None:
            return v

        # Basic path validation
        if ".." in v:
            raise ValueError("Working directory cannot contain '..'")

        return v


class ShellCommandOutput(BaseModel):
    """Output interface for shell command plugin."""

    stdout: str = Field(..., description="Standard output from the command")

    stderr: str = Field(default="", description="Standard error from the command")

    exit_code: int = Field(..., description="Command exit code")

    parsed_data: Optional[Dict[str, Any]] = Field(
        default=None, description="Parsed JSON data if parse_mode is 'json'"
    )

    command_executed: str = Field(
        ..., description="The actual command that was executed"
    )

    execution_time: float = Field(
        ..., description="Time taken to execute command in seconds"
    )

    # Aliases for compatibility
    @property
    def text(self) -> str:
        """Alias for stdout for compatibility."""
        return self.stdout

    @property
    def data(self) -> Optional[Dict[str, Any]]:
        """Alias for parsed_data for compatibility."""
        return self.parsed_data

    model_config = ConfigDict(
        json_schema_extra={
            "output_types": [
                "stdout",
                "stderr",
                "exit_code",
                "parsed_data",
                "text",
                "data",
            ],
            "output_descriptions": {
                "stdout": "Raw standard output",
                "stderr": "Raw standard error",
                "exit_code": "Command exit code",
                "parsed_data": "Parsed JSON data (if applicable)",
                "text": "Alias for stdout for compatibility",
                "data": "Alias for parsed_data for compatibility",
            },
        }
    )
