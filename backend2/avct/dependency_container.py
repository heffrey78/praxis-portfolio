from typing import Dict, Type, Optional, Any
from .artifact_manager import ArtifactManager
from .openai_client import OpenAIClient
from .step_registry import StepRegistry
import os

class DependencyContainer:
    """Container for managing dependencies."""
    
    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        self._instances: Dict[Type, object] = {}
        
        # Initialize core dependencies with relative path
        artifacts_dir = self._config.get('artifacts_dir', os.path.join(os.getcwd(), 'artifacts'))
        self._artifact_manager = ArtifactManager(artifacts_dir)
        self._openai_client = OpenAIClient(api_key=self._config.get('openai_api_key', 'mock-key'))
        self._step_registry = StepRegistry(self)
        
    def get_artifact_manager(self) -> ArtifactManager:
        """Get the artifact manager instance."""
        return self._artifact_manager
        
    def get_openai_client(self) -> OpenAIClient:
        """Get the OpenAI client instance."""
        return self._openai_client
        
    def get_step_registry(self) -> StepRegistry:
        """Get the step registry instance."""
        return self._step_registry
        
    def register_instance(self, cls: Type, instance: Any) -> None:
        """Register a custom instance for a type."""
        self._instances[cls] = instance
        
    def get_instance(self, cls: Type) -> Any:
        """Get a registered instance for a type."""
        return self._instances.get(cls) 