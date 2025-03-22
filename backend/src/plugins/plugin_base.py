from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Set, TYPE_CHECKING, TypeVar, Union, Awaitable
from src.core.context import PraxisContext
from src.core.artifact_manager import ArtifactManager
import logging

if TYPE_CHECKING:
    from src.core.providers import ChatProvider

T = TypeVar('T')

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
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        """Initialize the plugin.
        
        Args:
            artifact_manager: Manager for saving/loading artifacts
            config: Configuration dictionary that overrides constructor parameters
            provider_manager: Optional provider manager for AI services
        """
        self.artifact_manager = artifact_manager
        self._config = config or {}
        self.provider_manager = provider_manager
        self.logger = logging.getLogger(f"src.plugins.{self.__class__.__name__}")
        
        # Validate type descriptions
        self._validate_type_descriptions()

    async def get_provider(self, context: PraxisContext) -> 'ChatProvider':
        """Get the AI provider from context or provider manager.
        
        Args:
            context: The shared context object
            
        Returns:
            ChatProvider instance
            
        Raises:
            ValueError: If no provider is available
        """
        # First try getting provider from context
        provider = context.get_provider()
        if provider is not None:
            return provider
            
        # If no provider in context and we have a provider manager, try getting default provider
        if self.provider_manager is not None:
            try:
                return self.provider_manager.get_chat_provider()
            except Exception as e:
                self.logger.warning(f"Failed to get provider from manager: {e}")
                
        raise ValueError("No AI provider configured in context or available from provider manager")

    async def chat(self, context: PraxisContext, messages: List[Dict[str, str]], **params: Any) -> Dict[str, Any]:
        """Execute a chat completion using the context's provider.
        
        Args:
            context: The shared context object
            messages: List of message dictionaries
            **params: Additional parameters for the chat completion
            
        Returns:
            Chat completion response
        """
        provider = await self.get_provider(context)
        model = context.get_model()
        if model:
            params["model"] = model
        return await provider.chat(messages, **params)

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
    async def run(self, context: PraxisContext) -> None:
        """Execute the plugin's main functionality.
        
        Args:
            context: The shared context object containing input/output data
        """
        pass

    def validate_requirements(self, context: PraxisContext) -> None:
        """Validate that all required inputs are present in the context."""
        missing = [req for req in self.requirements if req not in context]
        if missing:
            raise ValueError(f"Missing required inputs: {missing}")

    def _validate_type_descriptions(self) -> None:
        """Validate that all input and output types have meaningful descriptions."""
        input_types: Set[str] = getattr(self.__class__, 'INPUT_TYPES', set())
        output_types: Set[str] = getattr(self.__class__, 'OUTPUT_TYPES', set())
        type_descriptions: Dict[str, str] = getattr(self.__class__, 'TYPE_DESCRIPTIONS', {})
        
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
