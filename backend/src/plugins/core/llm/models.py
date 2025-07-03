"""Pydantic models for LLM plugin interface."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class LLMInput(BaseModel):
    """Input for LLM interactions."""

    messages: List[Dict[str, str]] = Field(
        ...,
        description="List of messages in the conversation. "
        "Each message should have 'role' and 'content' keys.",
    )

    system_prompt: Optional[str] = Field(
        None,
        description="System prompt to prepend to the conversation. "
        "Used to set context or persona for the LLM.",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["messages", "text"],
            "input_descriptions": {
                "messages": "List of chat messages",
                "text": "Single text input (converted to user message)",
            },
        }
    )


class LLMConfig(BaseModel):
    """Configuration for LLM plugin."""

    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Controls randomness in generation. "
        "0 = deterministic, 2 = very random.",
    )

    model: Optional[str] = Field(
        None,
        description="Specific model to use. If not specified, "
        "uses the provider's default model.",
    )

    max_tokens: Optional[int] = Field(
        None,
        gt=0,
        description="Maximum number of tokens to generate. "
        "If not specified, uses model's default.",
    )

    response_format: Optional[Dict[str, Any]] = Field(
        None,
        description="Response format specification. "
        "Used for structured outputs (e.g., JSON mode).",
    )

    provider: Optional[str] = Field(
        None,
        description="Specific provider to use (e.g., 'openai', 'anthropic'). "
        "If not specified, uses first available provider.",
    )

    timeout: int = Field(
        default=300,
        gt=0,
        description="Timeout in seconds for LLM API calls.",
    )

    retry_count: int = Field(
        default=3,
        ge=0,
        description="Number of retries for failed API calls.",
    )


class LLMOutput(BaseModel):
    """Output from LLM interactions."""

    response: str = Field(..., description="The generated response from the LLM")

    model_used: str = Field(
        ..., description="The actual model that was used for generation"
    )

    tokens_used: Optional[int] = Field(
        None, description="Number of tokens consumed (if available)"
    )

    finish_reason: Optional[str] = Field(
        None,
        description="Reason for completion (e.g., 'stop', 'length', 'tool_calls')",
    )

    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata from the LLM response",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "output_types": ["response", "text", "model_used"],
            "output_descriptions": {
                "response": "The LLM's generated response",
                "text": "Alias for response",
                "model_used": "The model that was actually used",
            },
        }
    )
