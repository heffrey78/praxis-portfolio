from abc import ABC, abstractmethod
from ..context import AVCTContext

class PluginBase(ABC):
    """Base class for all plugins."""
    
    @abstractmethod
    async def run(self, context: AVCTContext) -> None:
        """Run the plugin with the given context."""
        pass 