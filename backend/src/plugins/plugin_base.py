from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Set, TYPE_CHECKING, ClassVar, Type, get_type_hints
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
import logging
import asyncio
import inspect

# Pydantic compatibility helpers
def get_model_fields(model_class) -> Dict:
    """Get model fields in a way that works with both Pydantic v1 and v2."""
    if hasattr(model_class, "model_fields"):
        # Pydantic v2
        return model_class.model_fields
    elif hasattr(model_class, "__fields__"):
        # Pydantic v1
        return model_class.__fields__
    else:
        # Fallback
        return {}

def get_field_description(field) -> Optional[str]:
    """Get field description in a way that works with both Pydantic v1 and v2."""
    if hasattr(field, "description"):
        # Pydantic v2
        return field.description
    elif hasattr(field, "field_info") and hasattr(field.field_info, "description"):
        # Pydantic v1
        return field.field_info.description
    return None

def get_schema_extra(model_class) -> Dict:
    """Get schema extra information in a way that works with both Pydantic v1 and v2.
    
    Pydantic v2 uses model_config with json_schema_extra.
    Pydantic v1 uses Config class with schema_extra.
    
    This function will check for each version's approach in order and return the first found.
    """
    # First try Pydantic v2 style
    if hasattr(model_class, "model_config"):
        if isinstance(model_class.model_config, dict) and "json_schema_extra" in model_class.model_config:
            return model_class.model_config["json_schema_extra"]
    
    # Then try Pydantic v1 style
    if hasattr(model_class, "Config") and hasattr(model_class.Config, "schema_extra"):
        return model_class.Config.schema_extra
    
    return {}

try:
    from pydantic import BaseModel as PydanticBaseModel
    PYDANTIC_AVAILABLE = True
    # Use PydanticBaseModel for type hints
    BaseModel = PydanticBaseModel  # type: ignore
except ImportError:
    PYDANTIC_AVAILABLE = False
    # Create a stub BaseModel class for type hints to work
    class BaseModel:
        """Stub BaseModel class when Pydantic is not available."""
        __fields__ = {}
        __annotations__ = {}

if TYPE_CHECKING:
    from src.core.providers import ChatProvider

logger = logging.getLogger(__name__)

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
    
    Declarative Models (Pydantic):
    - InputModel: Pydantic model defining the required input fields
    - OutputModel: Pydantic model defining the produced output fields
    - ConfigModel: Pydantic model for plugin configuration

    Example:
        class MyPlugin(PluginBase):
            requirements = ["input_text"]  # Must exist in context before running
            outputs = ["processed_text"]   # Will be added to context after running
            INPUT_TYPES = {"text"}        # Plugin accepts text data
            OUTPUT_TYPES = {"processed_text"}  # Plugin produces processed text

            async def run(self, context):
                text = context["input_text"]
                context["processed_text"] = process(text)
                
        # Or with declarative models:
        class MyInput(BaseModel):
            input_text: str
            
        class MyOutput(BaseModel):
            processed_text: str
            
        class MyPlugin(PluginBase):
            InputModel = MyInput
            OutputModel = MyOutput
            
            async def run(self, context):
                # Input validation is automatic
                text = context["input_text"]
                context["processed_text"] = process(text)
    """
    
    requirements: ClassVar[List[str]] = []
    outputs: ClassVar[List[str]] = []
    INPUT_TYPES: ClassVar[Set[str]] = set()   # Plugin can accept these data types
    OUTPUT_TYPES: ClassVar[Set[str]] = set()  # Plugin produces these data types
    TYPE_DESCRIPTIONS: ClassVar[Dict[str, str]] = {}  # Descriptions for input/output types
    
    # New declarative model attributes
    InputModel: ClassVar[Optional[Type[BaseModel]]] = None
    OutputModel: ClassVar[Optional[Type[BaseModel]]] = None
    ConfigModel: ClassVar[Optional[Type[BaseModel]]] = None
    
    # Class-level provider registry to track active providers
    _providers: Set['ChatProvider'] = set()
    _cleanup_lock = asyncio.Lock()
    _is_shutting_down = False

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
        self.logger = logging.getLogger(f"praxis.plugins.{self.__class__.__name__}")
        
        # Parse config with pydantic if ConfigModel is defined
        if PYDANTIC_AVAILABLE and hasattr(self.__class__, 'ConfigModel') and self.__class__.ConfigModel is not None:
            try:
                self.cfg = self.__class__.ConfigModel(**self._config)
            except Exception as e:
                # Log as DEBUG because this might happen during initial discovery
                # with an empty config, which isn't a true error in that phase.
                # The real validation happens when the DAGExecutor instantiates.
                # Add exc_info=True to log the full traceback
                self.logger.debug(f"Failed to parse config with {self.__class__.ConfigModel.__name__}: {e}", exc_info=True)
                self.cfg = self._config
        else:
            self.cfg = self._config
        
        # Initialize provider tracking
        self._active_provider: Optional['ChatProvider'] = None
        self._provider_tasks: Set[asyncio.Task] = set()
        
        # Register cleanup on interpreter shutdown
        self._register_cleanup()
        
        # Validate type descriptions
        self._validate_type_descriptions()
        
        # Derive requirements and outputs from models if defined
        self._derive_from_models()

    def _derive_from_models(self) -> None:
        """Derive requirements, outputs, and type information from Pydantic models."""
        if not PYDANTIC_AVAILABLE:
            return
            
        cls = self.__class__
        
        # Skip if models aren't defined
        has_input_model = hasattr(cls, 'InputModel') and cls.InputModel is not None
        has_output_model = hasattr(cls, 'OutputModel') and cls.OutputModel is not None
        
        if not (has_input_model or has_output_model):
            return
            
        try:
            # Register models with type registry
            from src.core.type_registry import get_type_registry
            registry = get_type_registry()
            
            # Process InputModel
            if has_input_model and hasattr(cls.InputModel, '__annotations__'):
                registry.register_model_class(cls.InputModel)
                
                # Update requirements based on InputModel
                model_fields = set(cls.InputModel.__annotations__.keys())
                if not cls.requirements:
                    cls.requirements = list(model_fields)
                if not cls.INPUT_TYPES:
                    cls.INPUT_TYPES = model_fields
                    
                # Get field descriptions
                fields_dict = get_model_fields(cls.InputModel)
                for field_name, field in fields_dict.items():
                    try:
                        description = get_field_description(field)
                        if description:
                            cls.TYPE_DESCRIPTIONS[field_name] = description
                    except (AttributeError, TypeError):
                        pass
            
            # Process OutputModel
            if has_output_model and hasattr(cls.OutputModel, '__annotations__'):
                registry.register_model_class(cls.OutputModel)
                
                # Update outputs based on OutputModel
                model_fields = set(cls.OutputModel.__annotations__.keys())
                if not cls.outputs:
                    cls.outputs = list(model_fields)
                if not cls.OUTPUT_TYPES:
                    cls.OUTPUT_TYPES = model_fields
                    
                # Get field descriptions
                fields_dict = get_model_fields(cls.OutputModel)
                for field_name, field in fields_dict.items():
                    try:
                        description = get_field_description(field)
                        if description:
                            cls.TYPE_DESCRIPTIONS[field_name] = description
                    except (AttributeError, TypeError):
                        pass
                            
        except (ImportError, AttributeError) as e:
            self.logger.debug(f"Could not derive from models: {str(e)}")

    def _register_cleanup(self) -> None:
        """Register cleanup handlers for interpreter shutdown."""
        # import atexit # No longer needed here
        
        # Cleanup is now triggered by PipelineExecutor.close()
        pass

        # Original atexit logic:
        # def cleanup():
        #     # Set shutdown flag
        #     PluginBase._is_shutting_down = True
        #     
        #     # Cancel any pending tasks
        #     for task in self._provider_tasks:
        #         if not task.done():
        #             task.cancel()
        #     
        #     # Clean up provider if active
        #     if self._active_provider:
        #         try:
        #             # Remove from registry
        #             PluginBase._providers.discard(self._active_provider)
        #         except Exception as e:
        #             logger.error(f"Error cleaning up provider: {e}")
        # 
        # atexit.register(cleanup)

    @classmethod
    async def cleanup_all_providers(cls) -> None:
        """Clean up all active providers."""
        async with cls._cleanup_lock:
            if cls._is_shutting_down:
                return
                
            cls._is_shutting_down = True
            
            # Copy set to avoid modification during iteration
            providers = set(cls._providers)
            for provider in providers:
                try:
                    if hasattr(provider, '_cleanup'):
                        await provider._cleanup()  # type: ignore
                except Exception as e:
                    logger.error(f"Error cleaning up provider: {e}")
            
            cls._providers.clear()

    async def get_provider(self, context: PipelineContext) -> 'ChatProvider':
        """Get the AI provider from context or provider manager.
        
        Args:
            context: The shared context object
            
        Returns:
            ChatProvider instance
            
        Raises:
            ValueError: If no provider is available
        """
        if PluginBase._is_shutting_down:
            raise ValueError("Cannot get provider during shutdown")
            
        # First try getting provider from context
        provider = context.get_provider()
        if provider is not None:
            self._active_provider = provider
            PluginBase._providers.add(provider)
            return provider
            
        # If no provider in context and we have a provider manager, try getting default provider
        if self.provider_manager is not None:
            try:
                provider = self.provider_manager.get_chat_provider()
                self._active_provider = provider
                PluginBase._providers.add(provider)
                return provider
            except Exception as e:
                self.logger.warning(f"Failed to get provider from manager: {e}")
                
        raise ValueError("No AI provider configured in context or available from provider manager")

    async def chat(self, context: PipelineContext, messages: List[Dict], **params) -> Dict:
        """Execute a chat completion using the context's provider.
        
        Args:
            context: The shared context object
            messages: List of message dictionaries
            **params: Additional parameters for the chat completion
            
        Returns:
            Chat completion response
        """
        if PluginBase._is_shutting_down:
            raise ValueError("Cannot execute chat during shutdown")
            
        provider = await self.get_provider(context)
        model = context.get_model()
        if model:
            params["model"] = model
            
        # Create and track the chat task
        task = asyncio.create_task(provider.chat(messages, **params))
        self._provider_tasks.add(task)
        
        try:
            return await task
        finally:
            self._provider_tasks.discard(task)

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
    async def run(self, context: PipelineContext) -> None:
        """Execute the plugin's main functionality.
        
        Args:
            context: The shared context object containing input/output data
        """
        pass

    def validate_requirements(self, context: PipelineContext) -> None:
        """Validates that all plugin requirements are met by the given context.

        This method performs two main checks:
        1. Legacy Requirements: Checks if all string keys listed in the plugin's
           `requirements` attribute are present in the context. The context's
           `__contains__` method may handle type compatibility.
        2. Pydantic InputModel: If the plugin defines an `InputModel` (Pydantic model),
           this method gathers corresponding data from the context (respecting field
           aliases) and attempts to instantiate the `InputModel`. This triggers
           Pydantic's built-in validation.

        Args:
            context: The `PipelineContext` to validate against.

        Raises:
            ValueError: If any legacy requirements (string keys) are missing from the context.
            PluginInputError: If Pydantic `InputModel` validation fails (e.g., type errors,
                              missing required fields not caught by the legacy check).
        """
        missing = []
        for req in self.requirements:
            if req not in context:  # PipelineContext.__contains__ checks compatibility
                missing.append(req)
        
        if missing:
            raise ValueError(f"Missing required inputs: {missing}")
            
        # If pydantic is available and we have an InputModel, perform validation
        if (PYDANTIC_AVAILABLE and 
            hasattr(self.__class__, 'InputModel') and 
            self.__class__.InputModel is not None):
            try:
                # Gather available inputs from context
                input_data = {}
                # Ensure we use model_fields for alias awareness if possible
                model_fields_dict = get_model_fields(self.__class__.InputModel)
                for field_name, field_info in model_fields_dict.items():
                    # Determine the key to use for context lookup (alias or name)
                    context_key = getattr(field_info, 'alias', field_name)
                    if hasattr(field_info, 'name'): # Pydantic v1 specific
                        context_key = getattr(field_info, 'alias', field_info.name)
                    
                    if context_key in context:
                        input_data[field_name] = context[context_key]
                    elif field_name in context: # Fallback to field_name if alias not found
                        input_data[field_name] = context[field_name]
                
                # Try to validate using the model
                self.__class__.InputModel(**input_data)
            except Exception as e: # Catch Pydantic ValidationError specifically if possible
                from pydantic import ValidationError
                from src.core.errors import PluginInputError # Import centralized error
                if isinstance(e, ValidationError):
                    self.logger.error(f"Pydantic Input validation error for {self.__class__.__name__}: {e}", exc_info=True)
                    raise PluginInputError(f"Input validation failed for {self.__class__.__name__}: {e}") from e
                self.logger.warning(f"Input validation warning for {self.__class__.__name__}: {str(e)}")
                # For other errors during this process, we might reconsider if they should also be PluginInputError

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

    def __del__(self):
        """Clean up resources on deletion."""
        if self._active_provider:
            PluginBase._providers.discard(self._active_provider)