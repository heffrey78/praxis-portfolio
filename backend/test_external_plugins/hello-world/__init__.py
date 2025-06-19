"""Plugin package for hello-world."""

# Use the simple plugin that doesn't have import issues
from .plugin_simple import HelloWorldPlugin

__all__ = ["HelloWorldPlugin"]