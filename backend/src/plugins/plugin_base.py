import asyncio
import json
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List, Optional, Set, Type, Union

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.plugin_types import PluginType


# Pydantic compatibility helpers
def get_model_fields(model_class: Type[Any]) -> Dict[str, Any]:
    """Get model fields in a way that works with both Pydantic v1 and v2."""
    if hasattr(model_class, "model_fields"):
        # Pydantic v2
        return model_class.model_fields
    if hasattr(model_class, "__fields__"):
        # Pydantic v1
        return model_class.__fields__
    # Fallback
    return {}


def get_field_description(field: Any) -> Optional[str]:
    """Get field description in a way that works with both Pydantic v1 and v2."""
    if hasattr(field, "description"):
        # Pydantic v2
        return field.description
    if hasattr(field, "field_info") and hasattr(field.field_info, "description"):
        # Pydantic v1
        return field.field_info.description
    return None


def get_schema_extra(model_class: Type[Any]) -> Dict[str, Any]:
    """Get schema extra information in a way that works with both Pydantic v1 and v2.

    Pydantic v2 uses model_config with json_schema_extra.
    Pydantic v1 uses Config class with schema_extra.

    This function will check for each version's approach in order and return the first found.
    """
    # First try Pydantic v2 style
    if hasattr(model_class, "model_config") and (
        isinstance(model_class.model_config, dict)
        and "json_schema_extra" in model_class.model_config
    ):
        return model_class.model_config["json_schema_extra"]

    # Then try Pydantic v1 style
    if hasattr(model_class, "Config") and hasattr(model_class.Config, "schema_extra"):
        return model_class.Config.schema_extra

    return {}


# Handle Pydantic import with proper typing
BaseModel: Type[Any]

try:
    from pydantic import BaseModel as PydanticBaseModel

    _pydantic_available = True
    BaseModel = PydanticBaseModel
except ImportError:
    _pydantic_available = False

    # Create a stub BaseModel class for type hints to work
    class _BaseModelStub:
        """Stub BaseModel class when Pydantic is not available."""

        __fields__: Dict[str, Any] = {}
        __annotations__: Dict[str, Type[Any]] = {}

    BaseModel = _BaseModelStub

# Use uppercase for module-level constant after initial assignment
_PYDANTIC_AVAILABLE = _pydantic_available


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

    Declarative Models (Pydantic):
    - InputModel: Pydantic model defining the required input fields
    - OutputModel: Pydantic model defining the produced output fields
    - ConfigModel: Pydantic model for plugin configuration

    All plugins must define at least InputModel or OutputModel.

    Example:
        class MyPlugin(PluginBase):
            InputModel = MyInputModel    # Pydantic model for inputs
            OutputModel = MyOutputModel  # Pydantic model for outputs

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

    # Type information (optional, for backward compatibility)
    INPUT_TYPES: ClassVar[Set[str]] = set()  # Plugin can accept these data types
    OUTPUT_TYPES: ClassVar[Set[str]] = set()  # Plugin produces these data types
    TYPE_DESCRIPTIONS: ClassVar[
        Dict[str, str]
    ] = {}  # Descriptions for input/output types

    # Plugin type classification
    plugin_type: ClassVar[PluginType] = PluginType.DEFAULT

    # New declarative model attributes
    if TYPE_CHECKING:
        from pydantic import BaseModel as PydanticBaseModel

        InputModel: ClassVar[Optional[Type[PydanticBaseModel]]] = None
        OutputModel: ClassVar[Optional[Type[PydanticBaseModel]]] = None
        ConfigModel: ClassVar[Optional[Type[PydanticBaseModel]]] = None
    else:
        InputModel: ClassVar[Optional[Type[Any]]] = None
        OutputModel: ClassVar[Optional[Type[Any]]] = None
        ConfigModel: ClassVar[Optional[Type[Any]]] = None

    # Class-level provider registry to track active providers
    _providers: Set["ChatProvider"] = set()
    _cleanup_lock = asyncio.Lock()
    _is_shutting_down = False

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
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
        init_entry_logger.debug(
            f"DIAGNOSTIC (PluginBase.__init__ ENTRY for {self.__class__.__name__}): RAW config param TYPE: {type(raw_config_at_init_entry)}, IS NONE: {raw_config_at_init_entry is None}"
        )
        # Avoid logging the full content of raw_config_at_init_entry directly if it could be large or sensitive in some contexts
        # Instead, log its type and if it's None. The file dump will have the content.

        try:
            # Attempt to save this raw config as well
            if (
                self.__class__.__name__ == "DataExtractorPlugin"
            ):  # Only for the problematic plugin
                # json is already imported at the top

                import tempfile

                with tempfile.NamedTemporaryFile(
                    delete=False,
                    mode="w",
                    suffix=".json",
                    prefix=f"{self.__class__.__name__}_INIT_RAW_config_",
                ) as tmp_file:
                    json.dump(
                        raw_config_at_init_entry
                        if raw_config_at_init_entry is not None
                        else {},
                        tmp_file,
                        indent=2,
                    )
                    diag_raw_path = tmp_file.name
                init_entry_logger.debug(
                    "DIAGNOSTIC (PluginBase.__init__ ENTRY for %s): Saved RAW config to %s",
                    self.__class__.__name__,
                    diag_raw_path,
                )
        except Exception as e_diag_raw:
            init_entry_logger.debug(
                f"DIAGNOSTIC (PluginBase.__init__ ENTRY for {self.__class__.__name__}): Error saving RAW config: {e_diag_raw}"
            )
        # END DIAGNOSTIC

        self.artifact_manager: Optional[ArtifactManager] = artifact_manager
        self._config: Dict[str, Any] = config or {}
        self.provider_manager: Optional[Any] = provider_manager
        self.cfg: Union[
            Any, Dict[str, Any]
        ]  # Will be assigned later (BaseModel or dict)
        self.logger: logging.Logger = logging.getLogger(
            f"praxis.plugins.{self.__class__.__name__}"
        )

        # Parse config with pydantic if ConfigModel is defined
        if (
            _PYDANTIC_AVAILABLE
            and hasattr(self.__class__, "ConfigModel")
            and self.__class__.ConfigModel is not None
        ):
            try:
                self.cfg = self.__class__.ConfigModel(**self._config)
            except Exception as e:
                # Log as DEBUG because this might happen during initial discovery
                # with an empty config, which isn't a true error in that phase.
                # The real validation happens when the DAGExecutor instantiates.
                # Add exc_info=True to log the full traceback
                self.logger.debug(
                    f"Failed to parse config with {self.__class__.ConfigModel.__name__}: {e}",
                    exc_info=True,
                )
                # DIAGNOSTIC START
                try:
                    # Ensure the /tmp directory exists or use a known writable path
                    # For simplicity, assuming /tmp is writable.
                    # Consider making the path more robust if /tmp isn't guaranteed.
                    import tempfile

                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        mode="w",
                        suffix=".json",
                        prefix=f"{self.__class__.__name__}_received_config_",
                    ) as tmp_file:
                        json.dump(self._config, tmp_file)
                        diag_file_path = tmp_file.name

                    self.logger.debug(
                        "DIAGNOSTIC: Saved received self._config to %s. Keys: %s",
                        diag_file_path,
                        list(self._config.keys())
                        if isinstance(self._config, dict)
                        else "Not a dict",
                    )  # Safely get keys
                except Exception as diag_e:
                    self.logger.debug(
                        f"DIAGNOSTIC: Error saving/logging self._config: {diag_e}"
                    )
                # DIAGNOSTIC END
                self.cfg = self._config
        else:
            self.cfg = self._config

        # Initialize provider tracking
        self._active_provider: Optional["ChatProvider"] = None
        self._provider_tasks: Set[asyncio.Task] = set()

        # Register cleanup on interpreter shutdown
        self._register_cleanup()

        # Validate type descriptions
        self._validate_type_descriptions()

        # Derive requirements and outputs from models if defined
        self._derive_from_models()

    def _derive_from_models(self) -> None:
        """Derive requirements, outputs, and type information from Pydantic models."""
        if not _PYDANTIC_AVAILABLE:
            return

        cls = self.__class__

        actual_input_model_class: Optional[Type[Any]] = (
            None  # Ensure it's always defined
        )
        input_model_on_class = getattr(cls, "InputModel", None)
        input_attr_on_class = getattr(cls, "input", None)

        if (
            input_model_on_class
            and isinstance(input_model_on_class, type)
            and issubclass(input_model_on_class, BaseModel)
        ):
            actual_input_model_class = input_model_on_class
        elif (
            input_attr_on_class
            and isinstance(input_attr_on_class, type)
            and issubclass(input_attr_on_class, BaseModel)
        ):
            actual_input_model_class = input_attr_on_class

        output_model_on_class = getattr(cls, "OutputModel", None)
        has_output_model = (
            output_model_on_class
            and isinstance(output_model_on_class, type)
            and issubclass(output_model_on_class, BaseModel)
        )

        if not (actual_input_model_class or has_output_model):
            return

        try:
            from src.core.type_registry import get_type_registry

            registry = get_type_registry()

            if actual_input_model_class:
                registry.register_model_class(actual_input_model_class)  # type: ignore[arg-type]
                model_fields_info = get_model_fields(actual_input_model_class)

                if not cls.INPUT_TYPES:
                    cls.INPUT_TYPES = set(model_fields_info.keys())  # type: ignore[misc]

                for field_name, field_info in model_fields_info.items():
                    try:
                        description = get_field_description(field_info)
                        if description:
                            cls.TYPE_DESCRIPTIONS[field_name] = description
                    except (AttributeError, TypeError):
                        pass

            if has_output_model and output_model_on_class:  # Use the fetched attribute
                registry.register_model_class(output_model_on_class)  # type: ignore[arg-type]
                model_fields_info = get_model_fields(output_model_on_class)
                if not cls.OUTPUT_TYPES:
                    cls.OUTPUT_TYPES = set(model_fields_info.keys())  # type: ignore[misc]

                for field_name, field_info in model_fields_info.items():
                    try:
                        description = get_field_description(field_info)
                        if description:
                            cls.TYPE_DESCRIPTIONS[field_name] = description
                    except (AttributeError, TypeError):
                        pass

        except (ImportError, AttributeError) as e:
            self.logger.debug(f"Could not derive from models: {str(e)}")

    def _register_cleanup(self) -> None:  # pragma: no cover
        """Register cleanup handlers for interpreter shutdown.

        Sub-classes may override this to perform any teardown that has to run
        when the interpreter exits (for example closing network connections).
        The default implementation is a no-op – it deliberately does nothing
        but counts as a concrete implementation so that plugin authors are not
        forced to override it if they have no cleanup to perform.
        """

        # Intentionally left blank – not every plugin needs custom cleanup.
        return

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
                    if hasattr(provider, "_cleanup"):
                        await provider._cleanup()  # type: ignore
                except Exception as e:
                    logger.error(f"Error cleaning up provider: {e}")

            cls._providers.clear()

    @classmethod
    def is_shutting_down(cls) -> bool:
        """Check if the plugin system is shutting down."""
        return cls._is_shutting_down

    async def get_provider(self, context: PipelineContext) -> "ChatProvider":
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

        raise ValueError(
            "No AI provider configured in context or available from provider manager"
        )

    async def chat(
        self, context: PipelineContext, messages: List[Dict], **params
    ) -> Dict:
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
            if model_value is not None:  # Only set 'model' if model_name had a value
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
    async def run(self, context: PipelineContext) -> Any:
        """Execute the plugin's main functionality.

        Args:
            context: The shared context object containing input/output data

        Returns:
            Optional output from the plugin (can be None, a BaseModel, or any other type)
        """

    def validate_requirements(self, context: PipelineContext) -> None:
        """Validates that all plugin requirements are met by the given context.

        This method validates the Pydantic InputModel if the plugin defines one.
        It gathers corresponding data from the context (respecting field aliases)
        and attempts to instantiate the `InputModel`, triggering Pydantic's
        built-in validation.

        Args:
            context: The `PipelineContext` to validate against.

        Raises:
            PluginInputError: If Pydantic `InputModel` validation fails (e.g., type errors,
                              missing required fields).
        """
        # If pydantic is available and we have an InputModel, perform validation
        if (
            _PYDANTIC_AVAILABLE
            and hasattr(self.__class__, "InputModel")
            and self.__class__.InputModel is not None
        ):
            try:
                # Gather available inputs from context
                input_data: Dict[str, Any] = {}
                # Ensure we use model_fields for alias awareness if possible
                model_fields_dict: Dict[str, Any] = get_model_fields(
                    self.__class__.InputModel
                )
                for field_name, field_info in model_fields_dict.items():
                    # Determine the key to use for context lookup (alias or name)
                    context_key = getattr(field_info, "alias", field_name)
                    if hasattr(field_info, "name"):  # Pydantic v1 specific
                        context_key = getattr(field_info, "alias", field_info.name)

                    if context_key in context:
                        input_data[field_name] = context[context_key]
                    elif (
                        field_name in context
                    ):  # Fallback to field_name if alias not found
                        input_data[field_name] = context[field_name]

                # Try to validate using the model
                self.__class__.InputModel(**input_data)
            except (
                Exception
            ) as e:  # Catch Pydantic ValidationError specifically if possible
                from pydantic import ValidationError

                from src.core.errors import PluginInputError  # Import centralized error

                if isinstance(e, ValidationError):
                    self.logger.error(
                        f"Pydantic Input validation error for {self.__class__.__name__}: {e}",
                        exc_info=True,
                    )
                    raise PluginInputError(
                        f"Input validation failed for {self.__class__.__name__}: {e}"
                    ) from e
                self.logger.warning(
                    f"Input validation warning for {self.__class__.__name__}: {str(e)}"
                )
                # For other errors during this process, we might reconsider if they should also be PluginInputError

    def _validate_type_descriptions(self) -> None:
        """Validate that all input and output types have meaningful descriptions."""
        input_types: Set[str] = getattr(self.__class__, "INPUT_TYPES", set())
        output_types: Set[str] = getattr(self.__class__, "OUTPUT_TYPES", set())
        type_descriptions: Dict[str, str] = getattr(
            self.__class__, "TYPE_DESCRIPTIONS", {}
        )

        # Check all types have descriptions
        missing_descriptions: List[str] = []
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

    def _prepare_input_data(
        self, context: PipelineContext, **kwargs
    ) -> Optional[Union[Any, Dict[str, Any]]]:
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
            actual_input_model_cls = getattr(self.__class__, "InputModel", None)
            if actual_input_model_cls is None:
                actual_input_model_cls = getattr(self.__class__, "input", None)

            if actual_input_model_cls:
                try:
                    self.logger.debug(
                        f"PluginBase._prepare_input_data (DEPRECATED): Attempting to instantiate {actual_input_model_cls} with {kwargs}"
                    )
                    return actual_input_model_cls(**kwargs)
                except Exception as e:
                    self.logger.error(
                        f"PluginBase._prepare_input_data (DEPRECATED): Pydantic validation failed for {self.__class__.__name__} "
                        f"with {kwargs}. Error: {e}"
                    )
                    return None  # Mimic old failure behavior
            return kwargs  # Fallback to kwargs if no InputModel found despite being modern (unlikely)
        return None

    def _is_modern_pydantic_plugin(self) -> bool:
        """Check if the plugin is a modern Pydantic plugin."""
        cls = self.__class__
        if _PYDANTIC_AVAILABLE:
            from pydantic import BaseModel as PydanticBaseModel_local  # type: ignore

            base_model_type: Type[Any] = PydanticBaseModel_local
        else:
            base_model_type = type(None)

        # Check if cls.InputModel is a Pydantic model class
        has_InputModel_attr = False
        actual_InputModel_attr = getattr(cls, "InputModel", None)
        if (
            actual_InputModel_attr is not None
            and isinstance(actual_InputModel_attr, type)
            and issubclass(actual_InputModel_attr, base_model_type)
        ):
            has_InputModel_attr = True

        # Check if cls.input is a Pydantic model class
        has_input_attr_as_model = False
        actual_input_attr = getattr(cls, "input", None)
        if (
            actual_input_attr is not None
            and isinstance(actual_input_attr, type)
            and issubclass(actual_input_attr, base_model_type)
        ):
            has_input_attr_as_model = True

        return _PYDANTIC_AVAILABLE and (has_InputModel_attr or has_input_attr_as_model)
