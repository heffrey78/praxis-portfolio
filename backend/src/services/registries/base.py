"""Base registry for managing callable registrations."""
from abc import ABC, abstractmethod
from typing import Dict, Any, Callable, Optional, List


class BaseRegistry(ABC):
    """Abstract base class for registries."""
    
    def __init__(self):
        self._registry: Dict[str, Callable] = {}
    
    @abstractmethod
    def register(self, name: str, func: Callable) -> None:
        """Register a function with a name."""
        pass
    
    def get(self, name: str) -> Optional[Callable]:
        """Get a registered function by name."""
        return self._registry.get(name)
    
    def list_names(self) -> List[str]:
        """List all registered names."""
        return list(self._registry.keys())
    
    def clear(self) -> None:
        """Clear all registrations."""
        self._registry.clear() 