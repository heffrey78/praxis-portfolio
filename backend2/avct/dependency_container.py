from typing import Dict, Optional, Type, TypeVar
from .artifact_manager import ArtifactManager
from .openai_client import OpenAIClient
from .step_registry import StepRegistry

T = TypeVar('T')

class DependencyContainer:
    def __init__(self, config: Optional[Dict] = None):
        self._config = config or {}
        self._instances: Dict[Type, object] = {}
        
        # Initialize core dependencies
        self._artifact_manager = ArtifactManager(self._config.get('artifacts_dir', '/artifacts'))
        self._openai_client = OpenAIClient(api_key=self._config.get('openai_api_key', 'mock-key'))
        self._step_registry = StepRegistry()
        
    def get_artifact_manager(self) -> ArtifactManager:
        return self._artifact_manager
        
    def get_openai_client(self) -> OpenAIClient:
        return self._openai_client
        
    def get_step_registry(self) -> StepRegistry:
        return self._step_registry
        
    def register_instance(self, cls: Type[T], instance: T) -> None:
        """Register a custom instance for a given type."""
        self._instances[cls] = instance
        
    def get_instance(self, cls: Type[T]) -> Optional[T]:
        """Get a registered instance for a given type."""
        return self._instances.get(cls) 