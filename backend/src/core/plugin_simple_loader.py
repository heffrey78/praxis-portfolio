"""Simplified plugin loader for external plugins."""

import importlib.util
import sys
from pathlib import Path
from typing import Type, Optional
import logging

logger = logging.getLogger(__name__)


def load_plugin_from_file(file_path: Path) -> Optional[Type]:
    """Load a plugin class from a Python file.
    
    Args:
        file_path: Path to the plugin Python file
        
    Returns:
        Plugin class or None if not found
    """
    try:
        # Generate a unique module name based on file path
        module_name = f"external_plugin_{file_path.stem}_{hash(str(file_path))}"
        
        # Create module spec
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if not spec or not spec.loader:
            return None
            
        # Create and load module
        module = importlib.util.module_from_spec(spec)
        
        # Add to sys.modules to support relative imports within the file
        sys.modules[module_name] = module
        
        # Execute module
        spec.loader.exec_module(module)
        
        # Find plugin class (looks for classes ending with 'Plugin')
        plugin_class = None
        for attr_name in dir(module):
            if attr_name.endswith('Plugin'):
                attr = getattr(module, attr_name)
                if isinstance(attr, type) and hasattr(attr, 'run'):
                    plugin_class = attr
                    break
                    
        return plugin_class
        
    except Exception as e:
        logger.error(f"Failed to load plugin from {file_path}: {e}")
        return None