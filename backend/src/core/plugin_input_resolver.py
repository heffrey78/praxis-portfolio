import logging
from typing import TYPE_CHECKING, Any, Optional, Type, Union

from pydantic import BaseModel, ValidationError

from src.core.connections import EnhancedContext
from src.core.context import PipelineContext

if TYPE_CHECKING:
    from src.core.execution_context import ExecutionContext
else:
    # Use object for runtime compatibility
    ExecutionContext = object  # type: ignore[assignment, misc]

from src.core.step_config import StepConfig
from src.plugins.plugin_base import PluginBase, get_model_fields

logger = logging.getLogger(__name__)


class PluginInputResolver:
    """
    Resolves and prepares the input payload for a plugin.
    It encapsulates logic from PluginBase._prepare_input_data and parts of
    DAGExecutor._run_with_retries related to input gathering and model instantiation.
    """

    def resolve_inputs(
        self,
        plugin_instance: PluginBase,
        step_config: StepConfig,  # Added step_config for potential future use, e.g. step-specific resolver config
        context: Union[
            EnhancedContext, PipelineContext, Any
        ],  # Any covers ExecutionContext
    ) -> Optional[BaseModel]:
        """
        Prepare input data for the plugin based on its Pydantic InputModel.

        Args:
            plugin_instance: The instance of the plugin to prepare inputs for.
            step_config: The configuration of the current step.
            context: The EnhancedPipelineContext, which can resolve connections.

        Returns:
            An instance of the plugin's InputModel if it has one.
            Returns None if the plugin has no InputModel or if validation fails.
        """
        # Get resolved inputs from context
        # With ExecutionContext, resolved inputs are already in the context
        resolved_kwargs = {}

        # Check if this step has specific inputs in the context
        if step_config.name in context:
            step_data = context[step_config.name]
            if isinstance(step_data, dict):
                resolved_kwargs = step_data

        # Also check for any fields that match the plugin's expected inputs
        # This handles cases where inputs are stored directly in context
        if hasattr(plugin_instance, "InputModel"):
            input_model = getattr(plugin_instance.__class__, "InputModel", None)
            if input_model and hasattr(input_model, "__fields__"):
                for field_name in input_model.__fields__:
                    if field_name in context and field_name not in resolved_kwargs:
                        resolved_kwargs[field_name] = context[field_name]

        # For ExecutionContext, check extras for resolved connection inputs
        # DAG executor stores these in extras when creating child contexts
        if hasattr(context, "extras"):
            extras = getattr(context, "extras", {})
            if isinstance(extras, dict):
                for key, value in extras.items():
                    if key not in resolved_kwargs:
                        resolved_kwargs[key] = value
                        logger.debug(f"Found connection input in context.extras: {key}")

        logger.debug(
            f"PluginInputResolver for {plugin_instance.__class__.__name__} (step: {step_config.name}): "
            f"Resolved inputs: {list(resolved_kwargs.keys())}"
        )

        # The rest of the logic is adapted from PluginBase._prepare_input_data
        plugin_class = plugin_instance.__class__

        # Get the InputModel class
        actual_input_model_cls: Optional[Type[BaseModel]] = getattr(
            plugin_class, "InputModel", None
        )
        if actual_input_model_cls is None:
            actual_input_model_cls = getattr(plugin_class, "input", None)

        logger.debug(
            f"Plugin {plugin_class.__name__}: Resolved InputModel class: {actual_input_model_cls}"
        )

        if not actual_input_model_cls:
            logger.debug(
                f"Plugin {plugin_class.__name__} has no InputModel, returning None"
            )
            return None

        gathered_inputs_for_model = {}
        model_fields_dict = get_model_fields(actual_input_model_cls)
        logger.debug(
            f"Plugin {plugin_class.__name__}: InputModel fields: {list(model_fields_dict.keys())}"
        )

        for field_name, field_info in model_fields_dict.items():
            value_found = False
            key_for_gathered_model = field_name  # Default to field name for the key in gathered_inputs_for_model
            value_to_store = None

            field_alias = getattr(field_info, "alias", None)

            # 1. Check resolved_kwargs (from connections)
            if field_alias and field_alias in resolved_kwargs:
                value_to_store = resolved_kwargs[field_alias]
                key_for_gathered_model = (
                    field_alias  # Use alias key if value sourced via alias
                )
                value_found = True
                logger.debug(
                    f"Plugin {plugin_class.__name__}: Got '{field_name}' (via alias '{field_alias}') from resolved_kwargs for key '{key_for_gathered_model}'."
                )
            elif field_name in resolved_kwargs:
                value_to_store = resolved_kwargs[field_name]
                # key_for_gathered_model remains field_name
                value_found = True
                logger.debug(
                    f"Plugin {plugin_class.__name__}: Got '{field_name}' from resolved_kwargs for key '{key_for_gathered_model}'."
                )

            # 2. If not in resolved_kwargs, fallback to context
            if not value_found:
                if field_alias and field_alias in context:
                    value_to_store = context[field_alias]
                    key_for_gathered_model = (
                        field_alias  # Use alias key if value sourced via alias
                    )
                    value_found = True
                    logger.debug(
                        f"Plugin {plugin_class.__name__}: Got '{field_name}' (via alias '{field_alias}') from context for key '{key_for_gathered_model}'."
                    )
                elif field_name in context:
                    value_to_store = context[field_name]
                    # key_for_gathered_model remains field_name
                    value_found = True
                    logger.debug(
                        f"Plugin {plugin_class.__name__}: Got '{field_name}' (direct) from context for key '{key_for_gathered_model}'."
                    )

            if value_found:
                gathered_inputs_for_model[key_for_gathered_model] = value_to_store

        # For models with extra="allow", also include any additional fields from context
        # that were resolved by connections but aren't in the model fields
        model_config = getattr(actual_input_model_cls, "model_config", None)
        supports_extra = False
        if model_config:
            if hasattr(model_config, "extra"):
                # Pydantic v2
                supports_extra = model_config.extra == "allow"
            elif isinstance(model_config, dict):
                # ConfigDict
                supports_extra = model_config.get("extra") == "allow"

        if supports_extra:
            # Add any fields from resolved_kwargs that aren't already in gathered_inputs
            for key, value in resolved_kwargs.items():
                if key not in gathered_inputs_for_model:
                    gathered_inputs_for_model[key] = value
                    logger.debug(
                        f"Plugin {plugin_class.__name__}: Added extra field '{key}' from resolved_kwargs"
                    )

            # Also check context for any fields that might be connection inputs
            # This is necessary because DAG executor stores resolved inputs directly in context
            # For now, we'll check for specific patterns that indicate connection inputs
            # These are fields that were resolved by ConnectionResolver and stored by DAG executor
            connection_prefixes = ["prev_", "previous_", "input_", "source_"]

            # Get all context data
            context_keys: list[str] = []
            if hasattr(context, "get_data"):
                get_data_method = context.get_data
                if callable(get_data_method):
                    context_data = get_data_method()
                    if isinstance(context_data, dict):
                        context_keys = list(context_data.keys())
            elif isinstance(context, dict):
                context_keys = list(context.keys())

            logger.debug(
                f"Plugin {plugin_class.__name__}: Checking context for connection inputs. "
                f"Available keys: {context_keys[:20]}..."  # Show first 20 keys
            )

            # Look for potential connection inputs
            for key in context_keys:
                # Skip if already in gathered inputs
                if key in gathered_inputs_for_model:
                    continue

                # Check if this looks like a connection input
                is_connection_input = any(
                    key.startswith(prefix) for prefix in connection_prefixes
                )

                # Also check if it's a field that was explicitly connected in the pipeline
                # (we don't have access to connection map, so we use heuristics)
                if is_connection_input and key in context:
                    value = context[key]
                    gathered_inputs_for_model[key] = value
                    logger.debug(
                        f"Plugin {plugin_class.__name__}: Added connection input '{key}' from context"
                    )

        logger.debug(
            f"Plugin {plugin_class.__name__}: Attempting to instantiate {actual_input_model_cls} with gathered_inputs: {gathered_inputs_for_model}"
        )
        try:
            instance = actual_input_model_cls(**gathered_inputs_for_model)
            logger.debug(
                f"Plugin {plugin_class.__name__}: Instantiation successful, returning instance of {type(instance)}."
            )
            return instance
        except ValidationError as e:
            logger.error(
                f"Pydantic InputModel validation failed for {plugin_class.__name__} "
                f"when instantiating {actual_input_model_cls} with {gathered_inputs_for_model}. Error: {e}",
                exc_info=True,
            )
            return None  # Match original _prepare_input_data behavior
        except Exception as e:
            logger.error(
                f"Unexpected error during Pydantic InputModel instantiation for {plugin_class.__name__} "
                f"with {gathered_inputs_for_model}. Error: {e}",
                exc_info=True,
            )
            return None  # Match original _prepare_input_data behavior
