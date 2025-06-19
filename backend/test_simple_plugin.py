"""Test if we can load a simple external plugin."""
import sys
sys.path.insert(0, '.')

from src.core.plugin_simple_loader import load_plugin_from_file
from pathlib import Path

# Load the simple plugin
plugin_path = Path("test_external_plugins/hello-world/plugin_simple.py")
plugin_class = load_plugin_from_file(plugin_path)

if plugin_class:
    print(f"✓ Successfully loaded plugin: {plugin_class.NAME}")
    print(f"  Version: {plugin_class.VERSION}")
    print(f"  Description: {plugin_class.DESCRIPTION}")
    
    # Test instantiation
    plugin = plugin_class()
    print("✓ Plugin instantiated successfully")
    
    # Test run method
    import asyncio
    result = asyncio.run(plugin.run({"message": "Hi", "name": "Praxis"}))
    print(f"✓ Plugin executed: {result.greeting}")
else:
    print("✗ Failed to load plugin")
