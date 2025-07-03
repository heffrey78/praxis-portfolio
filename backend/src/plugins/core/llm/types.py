"""Internal data types for LLM plugin."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Message:
    """Represents a single message in the conversation."""

    role: str  # 'system', 'user', 'assistant'
    content: str
    name: Optional[str] = None


@dataclass(frozen=True)
class ChatRequest:
    """Internal representation of a chat request."""

    messages: List[Message]
    temperature: float = 0.7
    model: Optional[str] = None
    response_format: Optional[Dict[str, Any]] = None
    max_tokens: Optional[int] = None
    system_prompt: Optional[str] = None


@dataclass(frozen=True)
class ChatResponse:
    """Internal representation of a chat response."""

    content: str
    model_used: str
    tokens_used: Optional[int] = None
    finish_reason: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
