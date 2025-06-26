import logging
from typing import Optional, Type

from pydantic import BaseModel, ValidationError

from src.core.connections import EnhancedContext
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
        context: EnhancedContext,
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
            actual_input_model_cls = getattr(plugin_class, "input", None)  # type: ignore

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
