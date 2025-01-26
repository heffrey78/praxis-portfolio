"""Plugin manager for the CLI."""
from pathlib import Path
from typing import Dict, Type
from avct.plugins.plugin_base import PluginBase
from avct.core.plugin_discovery import PluginDiscovery

def discover_plugins() -> Dict[str, Type[PluginBase]]:
    """Discover all available plugins."""
    plugins_dir = Path(__file__).parent.parent / "plugins"
    discovery = PluginDiscovery(plugins_dir)
    return discovery.discover_plugins()

# Discover plugins once at module import
plugins = discover_plugins() 