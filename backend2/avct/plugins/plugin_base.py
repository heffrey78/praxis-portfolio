from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Set
from avct.core.context import AVCTContext
from avct.core.openai_client import OpenAIClient
from avct.core.artifact_manager import ArtifactManager
import logging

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
    - INPUT_TYPES: Set of data types this plugin can accept as input
    - OUTPUT_TYPES: Set of data types this plugin produces as output

    Example:
        class MyPlugin(PluginBase):
            requirements = ["input_text"]  # Must exist in context before running
            outputs = ["processed_text"]   # Will be added to context after running
            INPUT_TYPES = {"text"}        # Plugin accepts text data
            OUTPUT_TYPES = {"processed_text"}  # Plugin produces processed text

            async def run(self, context):
                text = context["input_text"]
                context["processed_text"] = process(text)
    """
    
    requirements: List[str] = []
    outputs: List[str] = []
    INPUT_TYPES: Set[str] = set()   # Plugin can accept these data types
    OUTPUT_TYPES: Set[str] = set()  # Plugin produces these data types
    TYPE_DESCRIPTIONS: Dict[str, str] = {}  # Descriptions for input/output types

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
        self.logger = logging.getLogger(f"avct.plugins.{self.__class__.__name__}")
        
        # Validate type descriptions
        self._validate_type_descriptions()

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

    def _validate_type_descriptions(self) -> None:
        """Validate that all input and output types have meaningful descriptions."""
        input_types = getattr(self.__class__, 'INPUT_TYPES', set())
        output_types = getattr(self.__class__, 'OUTPUT_TYPES', set())
        type_descriptions = getattr(self.__class__, 'TYPE_DESCRIPTIONS', {})
        
        # Check all types have descriptions
        missing_descriptions = []
        for type_name in input_types | output_types:
            if type_name not in type_descriptions:
                missing_descriptions.append(type_name)
            elif not type_descriptions[type_name].strip():
                missing_descriptions.append(f"{type_name} (empty description)")
        
        if missing_descriptions:
            raise ValueError(
                f"Plugin {self.__class__.__name__} missing or empty descriptions for types: "
                f"{', '.join(missing_descriptions)}"
            )
        
        # Check for unused descriptions
        unused_descriptions = []
        for type_name in type_descriptions:
            if type_name not in (input_types | output_types):
                unused_descriptions.append(type_name)
        
        if unused_descriptions:
            self.logger.warning(
                f"Plugin {self.__class__.__name__} has unused type descriptions: "
                f"{', '.join(unused_descriptions)}"
            )
