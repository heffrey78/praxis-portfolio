import inspect
import logging
from typing import Any, Dict, Union, Optional

from pydantic import BaseModel
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

class PluginInvoker:
    async def invoke(
        self,
        plugin: PluginBase,
        context: PipelineContext,
        inputs: Optional[Union[BaseModel, Dict[str, Any]]],
        is_modern_call: bool,
        step_name: str
    ) -> Any:
        """
        Invokes the plugin's run method using the prepared inputs and context.

        Args:
            plugin: The plugin instance to invoke.
            context: The pipeline context for the plugin.
            inputs: The prepared inputs for the plugin (either a Pydantic model or a dict).
                    If a modern call is expected (is_modern_call=True), this must be a BaseModel.
                    If a legacy call is expected, this will be a dict (possibly empty, or from model_dump).
                    Can be None if no inputs are provided for a legacy call.
            is_modern_call: Boolean indicating if a modern Pydantic-based signature should be used.
            step_name: The name of the step, for logging purposes.

        Returns:
            The output from the plugin's run method.

        Raises:
            TypeError: If a modern call is expected but inputs are not a BaseModel.
        """
        plugin_run_method = plugin.run
        logger.debug(f"PluginInvoker for step '{step_name}', plugin {plugin.__class__.__name__}, is_modern_call: {is_modern_call}, inputs type: {type(inputs)}")

        # Set the current step in the context
        if hasattr(context, 'set_current_step'):
            context.set_current_step(step_name)
            logger.debug(f"Set current step in context to: {step_name}")

        # Handle LegacyPluginAdapter override - this is the only case where PluginInvoker overrides is_modern_call
        if hasattr(plugin, 'is_legacy_adapter') and getattr(plugin, 'is_legacy_adapter', False):
            is_modern_call = False
            logger.debug(f"Forcing legacy call style for LegacyPluginAdapter for step '{step_name}'")

        if inspect.iscoroutinefunction(plugin_run_method):
            if is_modern_call:
                if not isinstance(inputs, BaseModel):
                    logger.error(f"Step {step_name}: Modern async call expected BaseModel, got {type(inputs)}")
                    # This implies an internal error, potentially in DAGExecutor's logic before calling invoker
                    raise TypeError(f"PluginInvoker: Modern async call expected BaseModel, got {type(inputs)} for step '{step_name}'")
                logger.debug(f"Step {step_name}: Modern async call: {plugin.__class__.__name__}.run(inputs, context)")
                output = await plugin_run_method(inputs=inputs, context=context)
            else: # Legacy async call
                if hasattr(plugin, 'is_legacy_adapter') and getattr(plugin, 'is_legacy_adapter', False):
                    logger.debug(f"Step {step_name}: Legacy adapter async call: {plugin.__class__.__name__}.run(context)")
                    output = await plugin_run_method(context=context) # NO KWARGS for adapter
                else:
                    kwargs_for_run = {}
                    if isinstance(inputs, dict):
                        kwargs_for_run = inputs
                    elif isinstance(inputs, BaseModel):
                        kwargs_for_run = inputs.model_dump(mode='json')
                    logger.debug(f"Step {step_name}: Legacy-style async call: {plugin.__class__.__name__}.run(context, **kwargs) with keys: {list(kwargs_for_run.keys())}")
                    output = await plugin_run_method(context=context, **kwargs_for_run)
        else: # Synchronous plugin
            if is_modern_call:
                if not isinstance(inputs, BaseModel):
                    logger.error(f"Step {step_name}: Modern sync call expected BaseModel, got {type(inputs)}")
                    raise TypeError(f"PluginInvoker: Modern sync call expected BaseModel, got {type(inputs)} for step '{step_name}'")
                logger.debug(f"Step {step_name}: Modern sync call: {plugin.__class__.__name__}.run(inputs, context)")
                output = plugin_run_method(inputs=inputs, context=context)
            else: # Legacy sync call
                if hasattr(plugin, 'is_legacy_adapter') and getattr(plugin, 'is_legacy_adapter', False):
                    logger.debug(f"Step {step_name}: Legacy adapter sync call: {plugin.__class__.__name__}.run(context)")
                    output = plugin_run_method(context=context) # NO KWARGS for adapter
                else:
                    kwargs_for_run = {}
                    if isinstance(inputs, dict):
                        kwargs_for_run = inputs
                    elif isinstance(inputs, BaseModel):
                        kwargs_for_run = inputs.model_dump(mode='json')
                    logger.debug(f"Step {step_name}: Legacy-style sync call: {plugin.__class__.__name__}.run(context, **kwargs) with keys: {list(kwargs_for_run.keys())}")
                    output = plugin_run_method(context=context, **kwargs_for_run)
        
        return output 