from typing import Dict, Type, Any, Optional, Protocol, Set
from pathlib import Path
from dataclasses import dataclass
from src.plugins.plugin_base import PluginBase
from src.core.plugin_discovery import PluginDiscovery
from pydantic import BaseModel, create_model
from src.core.legacy_plugin_adapter import LegacyPluginAdapter
import logging

logger = logging.getLogger(__name__)

class ContainerProtocol(Protocol):
    """Protocol defining the required methods for a container."""
    def get_artifact_manager(self) -> Any: ...
    def get_service_registry(self) -> Any: ...

@dataclass
class PluginInfo:
    """Stores information about a registered plugin."""
    plugin_class: Type[PluginBase]
    input_model: Optional[Type[BaseModel]] = None
    output_model: Optional[Type[BaseModel]] = None
    is_legacy: bool = False

class StepRegistry:
    """Registry for plugin classes and their resolved interfaces."""
    
    def __init__(self, container: ContainerProtocol) -> None:
        self._container = container
        self._plugin_info: Dict[str, PluginInfo] = {}
        self.discover_and_register()
        
    def discover_and_register(self) -> None:
        """Discover and register all available plugins."""
        plugin_root = Path(__file__).parent.parent / "plugins"
        discovery = PluginDiscovery(plugin_root)
        plugins = discovery.discover_plugins()
        
        for name, plugin_class in plugins.items():
            self.register_plugin(name, plugin_class)
        
    def register_plugin(self, name: str, plugin_class: Type[PluginBase]) -> None:
        """Register a plugin, analyze its interface, and store PluginInfo."""
        if not issubclass(plugin_class, PluginBase):
            raise TypeError(f"Plugin {name} must inherit from PluginBase")
            
        if name in self._plugin_info:
            raise ValueError(f"Plugin '{name}' is already registered")
        
        input_model: Optional[Type[BaseModel]] = None
        output_model: Optional[Type[BaseModel]] = None
        is_legacy = False
        
        # Check for PascalCase attributes FIRST
        input_attr = getattr(plugin_class, 'InputModel', None)
        output_attr = getattr(plugin_class, 'OutputModel', None)

        is_modern_input = isinstance(input_attr, type) and issubclass(input_attr, BaseModel)
        is_modern_output = isinstance(output_attr, type) and issubclass(output_attr, BaseModel)

        if is_modern_input and is_modern_output:
            input_model = input_attr
            output_model = output_attr
            logger.debug(f"Registered MODERN plugin '{name}' (using PascalCase attrs)")
        else:
            # Fallback check for lowercase 'input'/'output' attributes
            input_attr_lower = getattr(plugin_class, 'input', None)
            output_attr_lower = getattr(plugin_class, 'output', None)
            
            is_modern_input_lower = isinstance(input_attr_lower, type) and issubclass(input_attr_lower, BaseModel)
            is_modern_output_lower = isinstance(output_attr_lower, type) and issubclass(output_attr_lower, BaseModel)
            
            if is_modern_input_lower and is_modern_output_lower:
                input_model = input_attr_lower
                output_model = output_attr_lower
                logger.debug(f"Registered MODERN plugin '{name}' (using lowercase attrs)")
            else:
                # Only if NEITHER PascalCase NOR lowercase models are found, treat as legacy
                is_legacy = True
                logger.debug(f"Registering LEGACY plugin '{name}', creating dynamic models.")
                input_model = self._create_dynamic_input_model(name, plugin_class)
                output_model = self._create_dynamic_output_model(name, plugin_class)

        self._plugin_info[name] = PluginInfo(
            plugin_class=plugin_class,
            input_model=input_model,
            output_model=output_model,
            is_legacy=is_legacy
        )
        
    def _create_dynamic_input_model(self, plugin_name: str, plugin_class: Type[PluginBase]) -> Optional[Type[BaseModel]]:
        """Dynamically create a Pydantic input model from legacy requirements."""
        requirements: Set[str] = getattr(plugin_class, 'requirements', set())
        if not requirements:
            return None
            
        fields: Dict[str, Any] = {}
        for req_name in requirements:
            fields[req_name] = (Any, ...)
            
        model_name = f"{plugin_name}_DynamicInput"
        try:
            DynamicInputModel: Type[BaseModel] = create_model(model_name, **fields)
            return DynamicInputModel
        except Exception as e:
            logger.error(f"Failed to create dynamic input model for legacy plugin '{plugin_name}': {e}")
            return None

    def _create_dynamic_output_model(self, plugin_name: str, plugin_class: Type[PluginBase]) -> Optional[Type[BaseModel]]:
        """Dynamically create a Pydantic output model from legacy outputs."""
        outputs_list: Set[str] = getattr(plugin_class, 'outputs', set())
        if not outputs_list:
            return None

        fields: Dict[str, Any] = {}
        for out_name in outputs_list:
            fields[out_name] = (Optional[Any], None)
            
        model_name = f"{plugin_name}_DynamicOutput"
        try:
            DynamicOutputModel: Type[BaseModel] = create_model(model_name, **fields)
            return DynamicOutputModel
        except Exception as e:
            logger.error(f"Failed to create dynamic output model for legacy plugin '{plugin_name}': {e}")
            return None
        
    def get_plugin(self, name: str, config: Optional[Dict[str, Any]] = None) -> PluginBase:
        """Get an instantiated plugin by name, adapting legacy plugins if necessary."""
        plugin_info = self._plugin_info.get(name)
        if not plugin_info:
            raise ValueError(f"Plugin '{name}' not found")
        
        artifact_manager = self._container.get_artifact_manager()
        service_registry = self._container.get_service_registry()
        
        try:
            plugin_instance = plugin_info.plugin_class(
                artifact_manager=artifact_manager,
                config=config,
                provider_manager=service_registry
            )
        except Exception as e:
             logger.error(f"Failed to instantiate plugin class '{name}': {e}", exc_info=True)
             raise ValueError(f"Failed to instantiate plugin class '{name}': {e}") from e
        
        if plugin_info.is_legacy:
            logger.debug(f"Adapting legacy plugin instance for '{name}'")
            try:
                adapter = LegacyPluginAdapter(
                    legacy_plugin_instance=plugin_instance,
                    artifact_manager=artifact_manager,
                    config=config, 
                    provider_manager=service_registry
                )
                return adapter
            except Exception as e:
                 logger.error(f"Failed to create LegacyPluginAdapter for '{name}': {e}", exc_info=True)
                 raise ValueError(f"Failed to adapt legacy plugin '{name}': {e}") from e
        else:
            return plugin_instance
        
    def create_plugin_instance(self, name: str, config: Optional[Dict[str, Any]] = None) -> PluginBase:
        """Create an instance of a plugin with the given configuration."""
        config = config or {}
        return self.get_plugin(name, config)
        
    def getPlugin(self, name: str, config: Optional[Dict[str, Any]] = None) -> PluginBase:
        """Backward compatibility method for get_plugin."""
        return self.get_plugin(name, config)
        
    def hasPlugin(self, name: str) -> bool:
        """Check if a plugin exists."""
        return name in self._plugin_info

    def get_plugin_class(self, name: str) -> Type[PluginBase]:
        """Get the original plugin CLASS by name."""
        plugin_info = self._plugin_info.get(name)
        if not plugin_info:
            raise ValueError(f"Plugin class '{name}' not found")
        return plugin_info.plugin_class
        
    def get_input_model(self, name: str) -> Optional[Type[BaseModel]]:
        """Get the resolved input model (Pydantic) for a plugin."""
        plugin_info = self._plugin_info.get(name)
        return plugin_info.input_model if plugin_info else None
        
    def get_output_model(self, name: str) -> Optional[Type[BaseModel]]:
        """Get the resolved output model (Pydantic) for a plugin."""
        plugin_info = self._plugin_info.get(name)
        return plugin_info.output_model if plugin_info else None

    def register_or_override_plugin(self, name: str, plugin_class: Type[PluginBase]) -> None:
        """Register a plugin, overriding any existing registration. Used for testing."""
        if not issubclass(plugin_class, PluginBase):
            raise TypeError(f"Plugin {name} must inherit from PluginBase")

        if name in self._plugin_info:
             logger.info(f"Overriding existing registration for plugin '{name}'")
        else:
             logger.info(f"Registering new plugin '{name}' via override method.")

        input_model: Optional[Type[BaseModel]] = None
        output_model: Optional[Type[BaseModel]] = None
        is_legacy = False
        
        input_attr = getattr(plugin_class, 'InputModel', None)
        output_attr = getattr(plugin_class, 'OutputModel', None)

        is_modern_input = isinstance(input_attr, type) and issubclass(input_attr, BaseModel)
        is_modern_output = isinstance(output_attr, type) and issubclass(output_attr, BaseModel)

        if is_modern_input and is_modern_output:
            input_model = input_attr
            output_model = output_attr
        else:
            is_legacy = True
            input_model = self._create_dynamic_input_model(name, plugin_class)
            output_model = self._create_dynamic_output_model(name, plugin_class)

        self._plugin_info[name] = PluginInfo(
            plugin_class=plugin_class,
            input_model=input_model,
            output_model=output_model,
            is_legacy=is_legacy
        )
