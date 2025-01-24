from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from avct.core.context import AVCTContext
from avct.core.openai_client import OpenAIClient
from avct.core.artifact_manager import ArtifactManager

class PluginBase(ABC):
    """Base class for all plugins.
    
    Configuration Hierarchy:
    1. Default values defined in plugin class
    2. Values passed to constructor
    3. Values from config dictionary (highest priority)
    
    This means that config values will override constructor parameters,
    which in turn override class defaults.

    Plugin Requirements and Outputs:
    - requirements: List of strings specifying required context keys that must be present
      before the plugin can run. These are validated before run() is called.
    - outputs: List of strings specifying the context keys this plugin will produce
      when run() completes successfully.

    Example:
        class MyPlugin(PluginBase):
            requirements = ["input_text"]  # Must exist in context before running
            outputs = ["processed_text"]   # Will be added to context after running

            async def run(self, context):
                text = context["input_text"]
                context["processed_text"] = process(text)
    """
    
    requirements: List[str] = []
    outputs: List[str] = []

    def __init__(
        self,
        openai_client: Optional[OpenAIClient] = None,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None
    ):
        """Initialize the plugin.
        
        Args:
            openai_client: OpenAI client for API calls
            artifact_manager: Manager for saving/loading artifacts
            config: Configuration dictionary that overrides constructor parameters
        """
        self.openai_client = openai_client
        self.artifact_manager = artifact_manager
        self._config = config or {}

    def get_config(self, key: str, default: Any = None) -> Any:
        """Get a configuration value, falling back to default if not found.
        
        Args:
            key: Configuration key to look up
            default: Default value if key is not found
            
        Returns:
            Configuration value or default
        """
        return self._config.get(key, default)

    @abstractmethod
    async def run(self, context: AVCTContext) -> None:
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
