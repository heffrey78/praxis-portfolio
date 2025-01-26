import importlib
import pkgutil
import logging
from pathlib import Path
from typing import Dict, Type
from avct.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)

class PluginDiscovery:
    def __init__(self, plugin_root: Path) -> None:
        self.plugin_root = plugin_root
        logger.debug(f"Plugin root directory: {self.plugin_root}")

    def discover_plugins(self) -> Dict[str, Type[PluginBase]]:
        plugins = {}
        
        logger.debug(f"Starting plugin discovery in {self.plugin_root}")
        logger.debug(f"Plugin root exists: {self.plugin_root.exists()}")
        logger.debug(f"Plugin root is directory: {self.plugin_root.is_dir()}")
        
        # Walk through all packages in the plugins directory
        for finder, modname, ispkg in pkgutil.walk_packages(
            path=[str(self.plugin_root)],
            prefix="avct.plugins."
        ):
            try:
                # Skip __init__ files
                if modname.endswith("__init__"):
                    logger.debug(f"Skipping __init__ module: {modname}")
                    continue
                    
                logger.debug(f"Attempting to import module: {modname}")
                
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
                                
                            logger.debug(f"Registering plugin: {plugin_name} from {modname}")
                            plugins[plugin_name] = attr
                            
            except ImportError as e:
                logger.error(f"Failed to import {modname}: {str(e)}", exc_info=True)
                
        logger.debug(f"Discovered {len(plugins)} plugins: {list(plugins.keys())}")
        return plugins 