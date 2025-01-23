from abc import ABC, abstractmethod
import logging
from typing import Dict, Any
from ..context import AVCTContext
from ..artifact_manager import ArtifactManager

class PluginBase(ABC):
    """Base class for all plugins."""
    
    def __init__(self, openai_client=None, artifact_manager=None, config=None):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.openai_client = openai_client
        self.artifact_manager = artifact_manager
        self.config = config
    
    @abstractmethod
    async def run(self, context: AVCTContext) -> None:
        """Run the plugin."""
        pass 