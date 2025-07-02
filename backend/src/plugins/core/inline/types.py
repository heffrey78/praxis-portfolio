"""Internal types for the inline plugin."""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional


class ExecutionMode(Enum):
    """Execution mode for inline code."""

    EXPRESSION = "expression"
    SCRIPT = "script"


@dataclass(frozen=True)
class InlineExecutionResult:
    """Result of inline code execution."""

    value: Any
    outputs: Dict[str, Any]
    context_updates: Dict[str, Any]
    logs: List[str]
    execution_time: float


@dataclass(frozen=True)
class SecurityContext:
    """Security constraints for code execution."""

    max_execution_time: float = 5.0
    max_memory_mb: int = 100
    allowed_modules: frozenset = frozenset()


@dataclass(frozen=True)
class UtilityFunction:
    """Definition of a utility function available in inline code."""

    name: str
    func: Any  # callable type
    description: str
    example: Optional[str] = None
