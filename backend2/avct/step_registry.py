from typing import Dict, Type
from .plugin_base import PluginBase

class StepRegistry:
    def __init__(self):
        self.plugins: Dict[str, Type[PluginBase]] = {}

    def register_plugin(self, name: str, plugin_cls: Type[PluginBase]) -> None:
        if not issubclass(plugin_cls, PluginBase):
            raise TypeError(f"Plugin {name} must inherit from PluginBase")
        if name in self.plugins:
            raise ValueError(f"Plugin {name} is already registered")
        self.plugins[name] = plugin_cls

    def getPlugin(self, pluginName: str) -> PluginBase:
        cls = self.plugins.get(pluginName)
        if not cls:
            raise ValueError(f"Plugin not found: {pluginName}")
        return cls()

    def list_plugins(self) -> list[str]:
        return list(self.plugins.keys())
