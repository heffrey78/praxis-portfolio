import importlib
import pkgutil
import logging
import sys
from pathlib import Path
from typing import Dict, Type, List, Any, Optional, Set, get_type_hints, Tuple
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)
# Set logging level to debug
logger.setLevel(logging.DEBUG)

class PluginDiscovery:
    def __init__(self, plugin_root: Path) -> None:
        self.plugin_root = plugin_root
        logger.debug(f"Plugin root directory: {self.plugin_root}")

    def _extract_pydantic_fields(self, model_class) -> List[str]:
        """Extract field names from a Pydantic model class."""
        if not model_class:
            return []
        
        try:
            # Check if this looks like a Pydantic model
            is_pydantic_v2 = hasattr(model_class, "model_fields")
            is_pydantic_v1 = hasattr(model_class, "__fields__")
            
            if is_pydantic_v2:
                # Pydantic V2
                return list(model_class.model_fields.keys())
            elif is_pydantic_v1:
                # Pydantic V1
                return list(model_class.__fields__.keys())
            elif hasattr(model_class, "__annotations__"):
                # Fallback to annotations
                return list(model_class.__annotations__.keys())
                
        except Exception as e:
            logger.debug(f"Error extracting fields from model: {e}")
            
        return []
            
    def _extract_pydantic_descriptions(self, model_class) -> Dict[str, str]:
        """Extract field descriptions from a Pydantic model."""
        descriptions = {}
        if not model_class:
            return descriptions
            
        try:
            # Handle Pydantic V2
            if hasattr(model_class, "model_fields"):
                for field_name, field_info in model_class.model_fields.items():
                    if hasattr(field_info, "description") and field_info.description:
                        descriptions[field_name] = field_info.description
            
            # Handle Pydantic V1
            elif hasattr(model_class, "__fields__"):
                for field_name, field_info in model_class.__fields__.items():
                    if hasattr(field_info, "field_info") and hasattr(field_info.field_info, "description"):
                        descriptions[field_name] = field_info.field_info.description
        except Exception as e:
            logger.debug(f"Error extracting field descriptions: {e}")
            
        return descriptions

    def _process_plugin_class(self, plugin_class: Type[PluginBase]) -> None:
        """
        Process a plugin class to extract metadata from Pydantic models
        and ensure requirements and outputs are set correctly.
        """
        # First check if plugin already has explict requirements and outputs defined
        has_requirements = hasattr(plugin_class, 'requirements') and plugin_class.requirements
        has_outputs = hasattr(plugin_class, 'outputs') and plugin_class.outputs
        
        # Look for Pydantic models using both naming conventions
        input_model = None
        output_model = None
        
        # Check for InputModel/OutputModel (PascalCase)
        if hasattr(plugin_class, 'InputModel') and plugin_class.InputModel:
            input_model = plugin_class.InputModel
        # Check for input/output (lowercase)
        elif hasattr(plugin_class, 'input') and plugin_class.input:
            input_model = plugin_class.input
            
        if hasattr(plugin_class, 'OutputModel') and plugin_class.OutputModel:
            output_model = plugin_class.OutputModel
        elif hasattr(plugin_class, 'output') and plugin_class.output:
            output_model = plugin_class.output
            
        # Process models if found and requirements/outputs not already defined
        if input_model and not has_requirements:
            # Extract requirements from input model
            requirements = self._extract_pydantic_fields(input_model)
            if requirements:
                plugin_class.requirements = requirements
                # Set input types if not already defined
                if not hasattr(plugin_class, 'INPUT_TYPES') or not plugin_class.INPUT_TYPES:
                    plugin_class.INPUT_TYPES = set(requirements)
            
        if output_model and not has_outputs:
            # Extract outputs from output model
            outputs = self._extract_pydantic_fields(output_model)
            if outputs:
                plugin_class.outputs = outputs
                # Set output types if not already defined
                if not hasattr(plugin_class, 'OUTPUT_TYPES') or not plugin_class.OUTPUT_TYPES:
                    plugin_class.OUTPUT_TYPES = set(outputs)
            
        # Extract descriptions from models if needed
        if not hasattr(plugin_class, 'TYPE_DESCRIPTIONS') or not plugin_class.TYPE_DESCRIPTIONS:
            type_descriptions = {}
            
            # Get descriptions from input model
            if input_model:
                input_descriptions = self._extract_pydantic_descriptions(input_model)
                type_descriptions.update(input_descriptions)
            
            # Get descriptions from output model
            if output_model:
                output_descriptions = self._extract_pydantic_descriptions(output_model)
                type_descriptions.update(output_descriptions)
            
            if type_descriptions:
                plugin_class.TYPE_DESCRIPTIONS = type_descriptions
        
        # Ensure INPUT_TYPES and OUTPUT_TYPES are set (even if empty)
        if not hasattr(plugin_class, 'INPUT_TYPES'):
            plugin_class.INPUT_TYPES = set()
        if not hasattr(plugin_class, 'OUTPUT_TYPES'):
            plugin_class.OUTPUT_TYPES = set()
        if not hasattr(plugin_class, 'TYPE_DESCRIPTIONS'):
            plugin_class.TYPE_DESCRIPTIONS = {}

    def _find_plugins_in_module(self, module, modname: str) -> List[Tuple[str, Type[PluginBase]]]:
        """
        Find all plugin classes in a module and return them with generated plugin names.
        
        Args:
            module: The imported module
            modname: The module name
            
        Returns:
            List of (plugin_name, plugin_class) tuples
        """
        plugins = []
        
        parts = modname.split(".")
        if len(parts) < 4:  # src.plugins.[source/transform].name
            # Not enough parts for a valid plugin path
            return plugins
        
        category = parts[-2]  # source or transform
        name = parts[-1]
        
        if name == "plugin":
            # This is a plugin.py file inside a package
            # Use the package name as the plugin name
            name = parts[-2]
            
        elif name.endswith("_plugin"):
            # Remove _plugin suffix if present
            name = name[:-7]
        
        # Find plugin classes in the module
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (isinstance(attr, type) and 
                issubclass(attr, PluginBase) and 
                attr is not PluginBase):
                
                # Process the plugin class to extract metadata
                self._process_plugin_class(attr)
                
                # Add to list
                plugins.append((name, attr))
                
        return plugins

    def discover_plugins(self) -> Dict[str, Type[PluginBase]]:
        """
        Discover all plugins in the plugin directory.
        
        Supports both file-based plugins and package-based plugins:
        - File-based: src/plugins/transform/my_plugin.py (name = "my_plugin")
        - Package-based: src/plugins/transform/my_plugin/plugin.py (name = "my_plugin")
        
        Combines traditional attribute-based discovery with
        metadata extraction from Pydantic models if available.
        """
        plugins = {}
        visited_packages = set()
        
        # Phase 1: Discover standalone plugin files (.py) and plugin packages
        for finder, modname, ispkg in pkgutil.walk_packages(
            path=[str(self.plugin_root)],
            prefix="src.plugins."
        ):
            try:
                # Skip __init__ files
                if modname.endswith("__init__"):
                    continue
                
                # For packages, look for a plugin.py file inside
                if ispkg:
                    package_name = modname
                    plugin_module_name = f"{modname}.plugin"
                    
                    try:
                        # Try to import the plugin.py file
                        plugin_module = importlib.import_module(plugin_module_name)
                        logger.debug(f"Found plugin package: {package_name}")
                        
                        # Process the module
                        for plugin_name, plugin_class in self._find_plugins_in_module(plugin_module, plugin_module_name):
                            logger.debug(f"Registering package plugin: {plugin_name}")
                            plugins[plugin_name] = plugin_class
                            
                        # Mark this package as visited to avoid processing individual files
                        visited_packages.add(package_name)
                        
                    except ImportError:
                        # No plugin.py file in this package, skip
                        logger.debug(f"No plugin.py found in package: {package_name}")
                        continue
                
                # Skip files in packages we've already processed
                if any(modname.startswith(pkg) for pkg in visited_packages):
                    continue
                
                # Handle standalone plugin files
                logger.debug(f"Importing module: {modname}")
                module = importlib.import_module(modname)
                
                # Process the module
                for plugin_name, plugin_class in self._find_plugins_in_module(module, modname):
                    logger.debug(f"Registering file plugin: {plugin_name}")
                    plugins[plugin_name] = plugin_class
                
            except ImportError as e:
                logger.error(f"Failed to import {modname}: {str(e)}")
            except Exception as e:
                logger.error(f"Error processing module {modname}: {str(e)}")
                
        return plugins 