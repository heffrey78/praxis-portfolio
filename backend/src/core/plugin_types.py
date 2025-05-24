"""Plugin type definitions for the Praxis system."""

from enum import Enum

class PluginType(Enum):
    """Enumeration of supported plugin types."""
    
    DEFAULT = "default"
    """Standard plugin implementation - the current default behavior."""
    
    PIPELINE = "pipeline" 
    """Pipeline as plugin - allows reusing pipelines as steps in other pipelines."""
    
    AGENT = "agent"
    """Agent plugin - for agentic framework integration (future implementation)."""
    
    def __str__(self) -> str:
        """Return the string representation of the plugin type."""
        return self.value 