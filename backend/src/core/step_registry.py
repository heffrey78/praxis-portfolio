from typing import Dict, Type, Any, Optional, Protocol
from pathlib import Path
from src.plugins.plugin_base import PluginBase
from src.core.plugin_discovery import PluginDiscovery

class ContainerProtocol(Protocol):
    """Protocol defining the required methods for a container."""
    def get_artifact_manager(self) -> Any: ...
    def get_service_registry(self) -> Any: ...

class StepRegistry:
    """Registry for plugin classes."""
    
    def __init__(self, container: ContainerProtocol) -> None:
        self._container = container
        self._plugins: Dict[str, Type[PluginBase]] = {}
        self.discover_and_register()
        
    def discover_and_register(self) -> None:
        """Discover and register all available plugins."""
        plugin_root = Path(__file__).parent.parent / "plugins"
        discovery = PluginDiscovery(plugin_root)
        plugins = discovery.discover_plugins()
        
        for name, plugin_class in plugins.items():
            self.register_plugin(name, plugin_class)
        
    def register_plugin(self, name: str, plugin_class: Type[PluginBase]) -> None:
        """Register a plugin with the registry."""
        if not issubclass(plugin_class, PluginBase):
            raise TypeError(f"Plugin {name} must inherit from PluginBase")
            
        if name in self._plugins:
            raise ValueError(f"Plugin '{name}' is already registered")
        self._plugins[name] = plugin_class
        
    def get_plugin(self, name: str, config: Optional[Dict[str, Any]] = None) -> PluginBase:
        """Get a plugin by name."""
        if name not in self._plugins:
            raise ValueError(f"Plugin {name} not found")
        plugin_class = self._plugins[name]
        
        # Get required services from container
        artifact_manager = self._container.get_artifact_manager()
        service_registry = self._container.get_service_registry()
        
        # Create plugin instance with services
        return plugin_class(
            artifact_manager=artifact_manager,
            config=config,
            provider_manager=service_registry
        )
        
    def create_plugin_instance(self, name: str, config: Dict[str, Any] = None) -> PluginBase:
        """Create an instance of a plugin with the given configuration."""
        return self.get_plugin(name, config)
        
    # Backward compatibility methods
    def getPlugin(self, name: str, config: Optional[Dict[str, Any]] = None) -> PluginBase:
        """Backward compatibility method for get_plugin."""
        return self.get_plugin(name, config)
        
    def hasPlugin(self, name: str) -> bool:
        """Backward compatibility method to check if a plugin exists."""
        return name in self._plugins

    def get_plugin_class(self, name: str) -> Type[PluginBase]:
        """Get the plugin CLASS by name without instantiating it."""
        if name not in self._plugins:
            raise ValueError(f"Plugin class '{name}' not found")
        return self._plugins[name]

    def register_or_override_plugin(self, name: str, plugin_class: Type[PluginBase]) -> None:
        """Register a plugin, overriding any existing registration. Used for testing."""
        if not issubclass(plugin_class, PluginBase):
            raise TypeError(f"Plugin {name} must inherit from PluginBase")
        self._plugins[name] = plugin_class
