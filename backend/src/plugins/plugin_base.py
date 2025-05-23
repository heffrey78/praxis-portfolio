from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Set, TYPE_CHECKING, ClassVar, Type, get_type_hints, Union
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.core.plugin_types import PluginType
import logging
import asyncio
import inspect
import json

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
    
    # Plugin type classification
    plugin_type: ClassVar[PluginType] = PluginType.DEFAULT
    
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
        # DIAGNOSTIC: Log the raw 'config' parameter upon entry to __init__
        raw_config_at_init_entry = config
        # Use a different logger to ensure it stands out or is not filtered by plugin's own logger level
        init_entry_logger = logging.getLogger("PluginBaseInitEntry") 
        init_entry_logger.debug(f"DIAGNOSTIC (PluginBase.__init__ ENTRY for {self.__class__.__name__}): RAW config param TYPE: {type(raw_config_at_init_entry)}, IS NONE: {raw_config_at_init_entry is None}")
        # Avoid logging the full content of raw_config_at_init_entry directly if it could be large or sensitive in some contexts
        # Instead, log its type and if it's None. The file dump will have the content.

        try:
            # Attempt to save this raw config as well
            if self.__class__.__name__ == "DataExtractorPlugin": # Only for the problematic plugin
                import json # Ensure json is available
                diag_raw_path = f"/tmp/{self.__class__.__name__}_INIT_RAW_config.json"
                with open(diag_raw_path, "w") as f_diag_raw:
                    # Handle if raw_config_at_init_entry is None before dumping, ensure fallback is an empty dict for json.dump
                    json.dump(raw_config_at_init_entry if raw_config_at_init_entry is not None else {}, f_diag_raw, indent=2)
                init_entry_logger.debug(f"DIAGNOSTIC (PluginBase.__init__ ENTRY for {self.__class__.__name__}): Saved RAW config to {diag_raw_path}")
        except Exception as e_diag_raw:
            init_entry_logger.debug(f"DIAGNOSTIC (PluginBase.__init__ ENTRY for {self.__class__.__name__}): Error saving RAW config: {e_diag_raw}")
        # END DIAGNOSTIC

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
                # DIAGNOSTIC START
                try:
                    # Ensure the /tmp directory exists or use a known writable path
                    # For simplicity, assuming /tmp is writable.
                    # Consider making the path more robust if /tmp isn't guaranteed.
                    diag_file_path = f"/tmp/{self.__class__.__name__}_received_config.json"
                    with open(diag_file_path, "w") as f_diag:
                        json.dump(self._config, f_diag)
                    self.logger.debug(f"DIAGNOSTIC: Saved received self._config to {diag_file_path}. Keys: {list(self._config.keys()) if isinstance(self._config, dict) else 'Not a dict'}") # Safely get keys
                except Exception as diag_e:
                    self.logger.debug(f"DIAGNOSTIC: Error saving/logging self._config: {diag_e}")
                # DIAGNOSTIC END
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
        
        actual_input_model_class: Optional[Type[BaseModel]] = None # Ensure it's always defined
        input_model_on_class = getattr(cls, 'InputModel', None)
        input_attr_on_class = getattr(cls, 'input', None)

        if input_model_on_class and isinstance(input_model_on_class, type) and issubclass(input_model_on_class, BaseModel):
            actual_input_model_class = input_model_on_class
        elif input_attr_on_class and isinstance(input_attr_on_class, type) and issubclass(input_attr_on_class, BaseModel):
            actual_input_model_class = input_attr_on_class

        output_model_on_class = getattr(cls, 'OutputModel', None)
        has_output_model = output_model_on_class and isinstance(output_model_on_class, type) and issubclass(output_model_on_class, BaseModel)
        
        if not (actual_input_model_class or has_output_model):
            return
            
        try:
            from src.core.type_registry import get_type_registry
            registry = get_type_registry()
            
            if actual_input_model_class:
                registry.register_model_class(actual_input_model_class)
                model_fields_info = get_model_fields(actual_input_model_class)
                
                if not cls.requirements: # Only if not explicitly set
                    required_model_fields = []
                    for field_name, field_info in model_fields_info.items():
                        is_required = False
                        if hasattr(field_info, 'is_required') and callable(field_info.is_required):
                            is_required = field_info.is_required()
                        elif field_info.default is inspect.Parameter.empty and field_info.default_factory is None:
                            from typing import Union, get_origin, get_args # Ensure Union is imported for get_origin
                            outer_type = field_info.annotation
                            if get_origin(outer_type) is Union and type(None) in get_args(outer_type):
                                pass 
                            else:
                                is_required = True
                        
                        if is_required:
                             required_model_fields.append(field_name)
                    cls.requirements = required_model_fields
                    self.logger.debug(f"Derived requirements for {cls.__name__} from InputModel: {cls.requirements}")

                if not cls.INPUT_TYPES:
                    cls.INPUT_TYPES = set(model_fields_info.keys())
                    
                for field_name, field_info in model_fields_info.items():
                    try:
                        description = get_field_description(field_info)
                        if description:
                            cls.TYPE_DESCRIPTIONS[field_name] = description
                    except (AttributeError, TypeError):
                        pass
            
            if has_output_model and output_model_on_class: # Use the fetched attribute
                registry.register_model_class(output_model_on_class)
                model_fields_info = get_model_fields(output_model_on_class)
                if not cls.outputs:
                    cls.outputs = list(model_fields_info.keys())
                if not cls.OUTPUT_TYPES:
                    cls.OUTPUT_TYPES = set(model_fields_info.keys())
                    
                for field_name, field_info in model_fields_info.items():
                    try:
                        description = get_field_description(field_info)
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
        
        # Handle model_name parameter:
        # If 'model_name' is in params, rename it to 'model'.
        # The provider's chat method will then use this 'model'
        # or its own default if 'model' is not ultimately provided or is None.
        if "model_name" in params:
            model_value = params.pop("model_name")
            if model_value is not None: # Only set 'model' if model_name had a value
                params["model"] = model_value
        
        # Note: The original logic `model = context.get_model(); if model: params["model"] = model`
        # was for a context-wide model override, which is different from plugin-specific
        # model configuration. We prioritize model specified in params (potentially from plugin config).
        # If no model is in params after the above, the provider's chat method
        # (e.g., OpenAIChatProvider) is responsible for using its default model.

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

    def _prepare_input_data(self, context: PipelineContext, **kwargs) -> Optional[Union[BaseModel, Dict[str, Any]]]:
        """DEPRECATED: This method is no longer the primary way inputs are prepared.
        
        The core logic for input preparation and Pydantic model instantiation 
        has been moved to `src.core.plugin_input_resolver.PluginInputResolver`.
        This method is kept for potential backward compatibility or internal calls
        but should not be relied upon for new development or by DAGExecutor.
        Consider removing or fully refactoring if no longer essential.
        """
        self.logger.warning(
            f"PluginBase._prepare_input_data for {self.__class__.__name__} was called. "
            f"This method is DEPRECATED in favor of PluginInputResolver. Called with kwargs: {list(kwargs.keys())}"
        )
        
        # Simplified behavior: If it's a modern plugin, attempt to build its InputModel from kwargs directly.
        # This mimics a subset of its old behavior without full context fallback, 
        # as full resolution is now PluginInputResolver's job.
        if self._is_modern_pydantic_plugin():
            actual_input_model_cls = getattr(self.__class__, 'InputModel', None)
            if actual_input_model_cls is None:
                actual_input_model_cls = getattr(self.__class__, 'input', None)
            
            if actual_input_model_cls:
                try:
                    self.logger.debug(f"PluginBase._prepare_input_data (DEPRECATED): Attempting to instantiate {actual_input_model_cls} with {kwargs}")
                    return actual_input_model_cls(**kwargs)
                except Exception as e:
                    self.logger.error(
                        f"PluginBase._prepare_input_data (DEPRECATED): Pydantic validation failed for {self.__class__.__name__} "
                        f"with {kwargs}. Error: {e}"
                    )
                    return None # Mimic old failure behavior
            return kwargs # Fallback to kwargs if no InputModel found despite being modern (unlikely)
        else: # Legacy plugin
            # For legacy, return kwargs as they are likely the resolved inputs.
            return kwargs

    def _is_modern_pydantic_plugin(self) -> bool:
        """Check if the plugin is a modern Pydantic plugin."""
        cls = self.__class__
        base_model_type = type(None)
        if PYDANTIC_AVAILABLE:
            from pydantic import BaseModel as PydanticBaseModel_local # type: ignore
            base_model_type = PydanticBaseModel_local

        # Check if cls.InputModel is a Pydantic model class
        has_InputModel_attr = False
        actual_InputModel_attr = getattr(cls, 'InputModel', None)
        if actual_InputModel_attr is not None and isinstance(actual_InputModel_attr, type) and issubclass(actual_InputModel_attr, base_model_type):
            has_InputModel_attr = True
                              
        # Check if cls.input is a Pydantic model class
        has_input_attr_as_model = False
        actual_input_attr = getattr(cls, 'input', None)
        if actual_input_attr is not None and isinstance(actual_input_attr, type) and issubclass(actual_input_attr, base_model_type):
            has_input_attr_as_model = True
                                  
        return PYDANTIC_AVAILABLE and (has_InputModel_attr or has_input_attr_as_model)