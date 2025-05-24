"""Guardrail registry for managing agent guardrails."""
from typing import Callable
from .base import BaseRegistry


class GuardrailRegistry(BaseRegistry):
    """Registry for agent guardrails."""
    
    def register(self, name: str, func: Callable) -> None:
        """Register a guardrail function."""
        if not callable(func):
            raise ValueError(f"Guardrail '{name}' must be callable")
        self._registry[name] = func
    
    def register_from_module(self, module_path: str) -> None:
        """
        Dynamically import and register guardrails from a module.
        
        This is a stub for dynamic guardrail loading.
        """
        # TODO: Implement dynamic module loading
        # Similar to ToolRegistry.register_from_module
        pass 