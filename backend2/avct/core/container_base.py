from typing import Dict, Type, Any, Optional

class ContainerBase:
    """Base class for dependency injection containers."""
    
    def __init__(self) -> None:
        self._instances: Dict[Type, Any] = {}
        self._config: Dict[str, Any] = {}
        
    def register_instance(self, cls: Type, instance: Any) -> None:
        """Register an instance for a class."""
        self._instances[cls] = instance
        
    def get_instance(self, cls: Type) -> Optional[Any]:
        """Get an instance for a class."""
        return self._instances.get(cls)
        
    def set_config(self, config: Dict[str, Any]) -> None:
        """Set configuration values."""
        self._config = config or {} 