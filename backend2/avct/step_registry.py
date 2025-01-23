from typing import Dict, Type, Any
from .plugins.plugin_base import PluginBase

class StepRegistry:
    """Registry for plugin classes."""
    
    def __init__(self, container: Any):
        self._container = container
        self._plugins: Dict[str, Type[PluginBase]] = {}
        
    def register_plugin(self, name: str, plugin_class: Type[PluginBase]) -> None:
        """Register a plugin class with a name."""
        if not issubclass(plugin_class, PluginBase):
            raise TypeError(f"Plugin {name} must inherit from PluginBase")
            
        if name in self._plugins:
            raise ValueError(f"Plugin {name} is already registered")
            
        self._plugins[name] = plugin_class
        
    def getPlugin(self, name: str) -> PluginBase:
        """Get a new instance of a plugin by name."""
        if name not in self._plugins:
            raise ValueError(f"Plugin {name} not found")
            
        plugin_cls = self._plugins[name]
        # Pass in commonly needed dependencies
        return plugin_cls(
            openai_client=self._container.get_openai_client(),
            artifact_manager=self._container.get_artifact_manager(),
            config=self._container._config
        )
        
    def hasPlugin(self, name: str) -> bool:
        """Check if a plugin is registered."""
        return name in self._plugins
        
    def list_plugins(self) -> list[str]:
        """List all registered plugin names."""
        return list(self._plugins.keys())
