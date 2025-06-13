import inspect
import logging
from typing import Any, Optional

from pydantic import BaseModel
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

class PluginInvoker:
    async def invoke(
        self,
        plugin: PluginBase,
        context: PipelineContext,
        inputs: Optional[BaseModel],
        step_name: str
    ) -> Any:
        """
        Invokes the plugin's run method using the prepared inputs and context.

        Args:
            plugin: The plugin instance to invoke.
            context: The pipeline context for the plugin.
            inputs: The prepared inputs for the plugin (a Pydantic model).
                    Can be None if the plugin has no InputModel.
            step_name: The name of the step, for logging purposes.

        Returns:
            The output from the plugin's run method.

        Raises:
            TypeError: If inputs are provided but are not a BaseModel.
        """
        plugin_run_method = plugin.run
        logger.debug(f"PluginInvoker for step '{step_name}', plugin {plugin.__class__.__name__}, inputs type: {type(inputs)}")

        # Set the current step in the context
        if hasattr(context, 'set_current_step'):
            context.set_current_step(step_name)
            logger.debug(f"Set current step in context to: {step_name}")

        # Validate inputs if provided
        if inputs is not None and not isinstance(inputs, BaseModel):
            raise TypeError(f"PluginInvoker: Expected BaseModel or None, got {type(inputs)} for step '{step_name}'")

        if inspect.iscoroutinefunction(plugin_run_method):
            if inputs is not None:
                logger.debug(f"Step {step_name}: Async call with inputs: {plugin.__class__.__name__}.run(inputs, context)")
                output = await plugin_run_method(inputs=inputs, context=context)
            else:
                logger.debug(f"Step {step_name}: Async call without inputs: {plugin.__class__.__name__}.run(context)")
                output = await plugin_run_method(context=context)
        else: # Synchronous plugin
            if inputs is not None:
                logger.debug(f"Step {step_name}: Sync call with inputs: {plugin.__class__.__name__}.run(inputs, context)")
                output = plugin_run_method(inputs=inputs, context=context)
            else:
                logger.debug(f"Step {step_name}: Sync call without inputs: {plugin.__class__.__name__}.run(context)")
                output = plugin_run_method(context=context)
        
        return output 