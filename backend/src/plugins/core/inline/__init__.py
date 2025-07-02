"""Inline plugin for dynamic code execution in pipelines."""

from .models import InlineConfig, InlineInput, InlineOutput
from .plugin import InlinePlugin
from .types import ExecutionMode

__all__ = [
    "InlinePlugin",
    "InlineConfig",
    "InlineInput",
    "InlineOutput",
    "ExecutionMode",
]
