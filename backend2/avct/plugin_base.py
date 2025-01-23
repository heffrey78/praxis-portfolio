from abc import ABC, abstractmethod
from typing import List
from .context import AVCTContext

class PluginBase(ABC):
    requirements: List[str] = []
    outputs: List[str] = []

    @abstractmethod
    def run(self, context: AVCTContext) -> None:
        """Execute the plugin's main functionality.
        
        Args:
            context: The shared context object containing input/output data
        """
        pass

    def validate_requirements(self, context: AVCTContext) -> None:
        """Validate that all required inputs are present in the context."""
        missing = [req for req in self.requirements if req not in context]
        if missing:
            raise ValueError(f"Missing required inputs: {missing}")
