import importlib
import pkgutil
from pathlib import Path
from typing import Dict, Type
from avct.plugins.plugin_base import PluginBase

class PluginDiscovery:
    def __init__(self, plugin_root: Path) -> None:
        self.plugin_root = plugin_root

    def discover_plugins(self) -> Dict[str, Type[PluginBase]]:
        plugins = {}
        
        # Walk through all packages in the plugins directory
        for finder, modname, ispkg in pkgutil.walk_packages(
            path=[str(self.plugin_root)],
            prefix="avct.plugins."
        ):
            try:
                # Skip __init__ files
                if modname.endswith("__init__"):
                    continue
                    
                # Import the module
                module = importlib.import_module(modname)
                
                # Find plugin classes in the module
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (isinstance(attr, type) and 
                        issubclass(attr, PluginBase) and 
                        attr is not PluginBase):
                        
                        # Generate plugin name based on directory structure
                        parts = modname.split(".")
                        if len(parts) >= 4:  # avct.plugins.[source/transform].name
                            category = parts[-2]  # source or transform
                            name = parts[-1]
                            if name.endswith("_plugin"):
                                name = name[:-7]  # Remove _plugin suffix
                            
                            # For source plugins, use just the name
                            # For transform plugins, use the full name
                            if category == "source":
                                plugin_name = name
                            else:
                                plugin_name = name
                                
                            plugins[plugin_name] = attr
                            
            except ImportError as e:
                print(f"Warning: Failed to import {modname}: {e}")
                
        return plugins 