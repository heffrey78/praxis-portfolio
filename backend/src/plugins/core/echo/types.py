"""Internal types for the echo test plugin."""

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class EchoConfig:
    """Configuration for echo plugin."""

    # What to echo back
    echo_value: Optional[Any] = None

    # Values to set in context
    set_context: Optional[Dict[str, Any]] = None

    # Simulate processing delay (seconds)
    delay: float = 0.0

    # Simulate error
    should_fail: bool = False
    error_message: Optional[str] = None

    # For testing loops - can modify values based on iteration
    modify_on_iteration: Optional[Dict[str, Any]] = None


@dataclass
class EchoResult:
    """Result from echo plugin."""

    echoed_value: Any
    context_updates: Dict[str, Any]
    iteration_info: Optional[Dict[str, Any]] = None
    message: str = "Echo completed"
