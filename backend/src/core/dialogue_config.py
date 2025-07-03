"""Type-safe configuration for dialogue providers."""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Union


class DialogueMode(Enum):
    """Mode of dialogue provider."""

    DIRECT = "direct"  # Direct responses from list/file
    LLM = "llm"  # LLM-based responses


@dataclass(frozen=True)
class DialogueConfiguration:
    """Type-safe configuration for dialogue providers.

    This replaces dictionary-based parameter passing with a structured
    configuration object that provides type safety and validation.
    """

    mode: DialogueMode
    responses: Optional[Union[str, List[str]]] = None  # For direct mode
    model: Optional[str] = None  # For LLM mode
    system_prompt: Optional[str] = None  # For LLM mode
    temperature: float = 0.7  # For LLM mode
    max_tokens: Optional[int] = None  # For LLM mode
    greeting: Optional[str] = None  # For LLM mode
    context: Optional[Dict[str, Any]] = None  # Additional context

    def __post_init__(self) -> None:
        """Validate configuration based on mode."""
        if self.mode == DialogueMode.DIRECT:
            if self.responses is None:
                raise ValueError("Direct mode requires 'responses' parameter")
        elif self.mode == DialogueMode.LLM:
            if self.model is None:
                raise ValueError("LLM mode requires 'model' parameter")
            if self.system_prompt is None:
                raise ValueError("LLM mode requires 'system_prompt' parameter")

        # Set default context if not provided
        if self.context is None:
            object.__setattr__(self, "context", {})

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DialogueConfiguration":
        """Create configuration from dictionary.

        This provides backward compatibility with existing dictionary-based code.
        """
        # Extract mode
        mode_str = data.get("dialogue_mode", "direct")
        if mode_str == "llm":
            mode = DialogueMode.LLM
        else:
            mode = DialogueMode.DIRECT

        # Extract dialogue parameter
        dialogue = data.get("dialogue")

        # Build configuration based on mode
        if mode == DialogueMode.LLM:
            return cls(
                mode=mode,
                model=data.get("model"),
                system_prompt=data.get("system_prompt"),
                temperature=float(data.get("temperature", 0.7)),
                max_tokens=data.get("max_tokens"),
                greeting=data.get("greeting"),
                context=data,
            )
        return cls(mode=mode, responses=dialogue, context=data)

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary for serialization."""
        result = dict(self.context) if self.context else {}

        result["dialogue_mode"] = self.mode.value

        if self.mode == DialogueMode.DIRECT:
            if self.responses is not None:
                result["dialogue"] = self.responses
        else:  # LLM mode
            if self.model is not None:
                result["model"] = self.model
            if self.system_prompt is not None:
                result["system_prompt"] = self.system_prompt
            result["temperature"] = self.temperature
            if self.max_tokens is not None:
                result["max_tokens"] = self.max_tokens
            if self.greeting is not None:
                result["greeting"] = self.greeting

        return result
