from typing import Dict, Any, Optional, Union, Type

from pydantic import BaseModel, ValidationError

from src.core.step_config import StepConfig
from src.plugins.plugin_base import PluginBase, PYDANTIC_AVAILABLE, get_model_fields
from src.core.connections import EnhancedContext
from src.core.context import PipelineContext
from src.core.errors import PluginInputError
import logging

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
        step_config: StepConfig, # Added step_config for potential future use, e.g. step-specific resolver config
        context: EnhancedContext 
    ) -> Optional[Union[BaseModel, Dict[str, Any]]]:
        """
        Prepare input data for the plugin based on its definition (modern or legacy).

        Args:
            plugin_instance: The instance of the plugin to prepare inputs for.
            step_config: The configuration of the current step.
            context: The EnhancedPipelineContext, which can resolve connections.

        Returns:
            An instance of the plugin's InputModel if modern Pydantic, or a Dict if legacy.
            Returns None if a modern plugin's Pydantic validation fails or other input prep error occurs.
        """
        # This was previously done in DAGExecutor._run_with_retries
        # The context passed here is expected to be an EnhancedContext instance
        # which has the connection_map for the current scope.
        resolved_kwargs = context.get_step_input(step_config.name)
        
        logger.debug(
            f"PluginInputResolver for {plugin_instance.__class__.__name__} (step: {step_config.name}): "
            f"Received resolved_kwargs from context.get_step_input: {list(resolved_kwargs.keys())}"
        )

        # The rest of the logic is adapted from PluginBase._prepare_input_data
        plugin_class = plugin_instance.__class__

        if plugin_instance._is_modern_pydantic_plugin():
            actual_input_model_cls: Optional[Type[BaseModel]] = getattr(plugin_class, 'InputModel', None)
            if actual_input_model_cls is None:
                actual_input_model_cls = getattr(plugin_class, 'input', None) # type: ignore
            
            logger.debug(f"Plugin {plugin_class.__name__} is modern. Resolved InputModel class: {actual_input_model_cls}")

            if not actual_input_model_cls:
                logger.error(f"Plugin {plugin_class.__name__} identified as modern but no valid InputModel/input class found.")
                return None

            gathered_inputs_for_model = {}
            model_fields_dict = get_model_fields(actual_input_model_cls)
            logger.debug(f"Plugin {plugin_class.__name__}: InputModel fields: {list(model_fields_dict.keys())}")

            for field_name, field_info in model_fields_dict.items():
                value_found = False
                key_for_gathered_model = field_name # Default to field name for the key in gathered_inputs_for_model
                value_to_store = None

                field_alias = getattr(field_info, 'alias', None)

                # 1. Check resolved_kwargs (from connections)
                if field_alias and field_alias in resolved_kwargs:
                    value_to_store = resolved_kwargs[field_alias]
                    key_for_gathered_model = field_alias # Use alias key if value sourced via alias
                    value_found = True
                    logger.debug(f"Plugin {plugin_class.__name__}: Got '{field_name}' (via alias '{field_alias}') from resolved_kwargs for key '{key_for_gathered_model}'.")
                elif field_name in resolved_kwargs:
                    value_to_store = resolved_kwargs[field_name]
                    # key_for_gathered_model remains field_name
                    value_found = True
                    logger.debug(f"Plugin {plugin_class.__name__}: Got '{field_name}' from resolved_kwargs for key '{key_for_gathered_model}'.")
                
                # 2. If not in resolved_kwargs, fallback to context
                if not value_found:
                    if field_alias and field_alias in context:
                        value_to_store = context[field_alias]
                        key_for_gathered_model = field_alias # Use alias key if value sourced via alias
                        value_found = True
                        logger.debug(f"Plugin {plugin_class.__name__}: Got '{field_name}' (via alias '{field_alias}') from context for key '{key_for_gathered_model}'.")
                    elif field_name in context: 
                        value_to_store = context[field_name]
                        # key_for_gathered_model remains field_name
                        value_found = True
                        logger.debug(f"Plugin {plugin_class.__name__}: Got '{field_name}' (direct) from context for key '{key_for_gathered_model}'.")

                if value_found:
                    gathered_inputs_for_model[key_for_gathered_model] = value_to_store

            logger.debug(f"Plugin {plugin_class.__name__}: Attempting to instantiate {actual_input_model_cls} with gathered_inputs: {gathered_inputs_for_model}")
            try:
                instance = actual_input_model_cls(**gathered_inputs_for_model)
                logger.debug(f"Plugin {plugin_class.__name__}: Instantiation successful, returning instance of {type(instance)}.")
                return instance
            except ValidationError as e: 
                logger.error(
                    f"Pydantic InputModel validation failed for {plugin_class.__name__} "
                    f"when instantiating {actual_input_model_cls} with {gathered_inputs_for_model}. Error: {e}", 
                    exc_info=True
                )
                return None # Match original _prepare_input_data behavior
            except Exception as e: 
                logger.error(
                    f"Unexpected error during Pydantic InputModel instantiation for {plugin_class.__name__} "
                    f"with {gathered_inputs_for_model}. Error: {e}",
                    exc_info=True
                )
                return None # Match original _prepare_input_data behavior
        else: # Legacy plugin
            logger.debug(f"Plugin {plugin_class.__name__} is legacy.")
            gathered_inputs_dict = {}
            if resolved_kwargs: 
                logger.debug(f"Legacy plugin {plugin_class.__name__}: Using resolved_kwargs as inputs: {list(resolved_kwargs.keys())}")
                gathered_inputs_dict.update(resolved_kwargs)
            else: 
                logger.debug(f"Legacy plugin {plugin_class.__name__}: No resolved_kwargs, falling back to requirements: {plugin_instance.requirements}")
                for req in plugin_instance.requirements:
                    if req in context: # context is EnhancedContext, acts like PipelineContext
                        gathered_inputs_dict[req] = context[req]
            
            logger.debug(f"Plugin {plugin_class.__name__}: Returning dict for legacy: {list(gathered_inputs_dict.keys())}")
            return gathered_inputs_dict 