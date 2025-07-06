import inspect
import logging
from typing import TYPE_CHECKING, Any, Optional, Union

from pydantic import BaseModel

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase

if TYPE_CHECKING:
    from src.core.execution_context import ExecutionContext

logger = logging.getLogger(__name__)


class PluginInvoker:
    async def invoke(
        self,
        plugin: PluginBase,
        context: Union[PipelineContext, "ExecutionContext"],
        inputs: Optional[BaseModel],
        step_name: str,
    ) -> Any:
        """
        Invokes the plugin's run method using the prepared inputs and context.

        Args:
            plugin: The plugin instance to invoke.
            context: The pipeline context for the plugin.
            inputs: The prepared inputs for the plugin (a Pydantic model).
                    Can be None if the plugin has no InputModel.
            step_name: The name of the step being executed.

        Returns:
            The output from the plugin's run method (can be None, a BaseModel, or any other type).

        Raises:
            PluginInputError: If required inputs are missing or invalid.
            PluginError: If the plugin execution fails.
        """
        # Runtime validation for inputs parameter
        # This check ensures type safety at runtime, especially for tests
        # that may deliberately pass incorrect types
        if inputs is not None and not (
            hasattr(inputs, "model_validate") and hasattr(inputs, "model_dump")
        ):
            # Check if inputs has the expected BaseModel interface
            # Using hasattr to avoid pyright complaints about type checks
            raise TypeError(
                f"PluginInvoker: Expected BaseModel or None, got {type(inputs)} for step '{step_name}'"
            )

        plugin_run_method = plugin.run
        logger.debug(
            f"PluginInvoker for step '{step_name}', plugin {plugin.__class__.__name__}, inputs type: {type(inputs)}"
        )

        # Set the current step in the context
        if hasattr(context, "set_current_step"):
            context.set_current_step(step_name)
            logger.debug(f"Set current step in context to: {step_name}")

        # Note: Input instance is passed via context, not stored on plugin

        # All plugins follow the standard signature: run(self, context)
        # Inputs are made available in the context by the PluginInputResolver

        # Extract PipelineContext if we have ExecutionContext
        # Import at runtime to avoid circular imports
        from src.core.execution_context import ExecutionContext as EC

        pipeline_context: PipelineContext
        if isinstance(context, EC):
            # ExecutionContext validates _pipeline_context is not None in __post_init__
            if context._pipeline_context is None:
                raise RuntimeError(
                    f"ExecutionContext._pipeline_context is None for step '{step_name}'. "
                    "This indicates a context initialization failure - the ExecutionContext "
                    "was not properly constructed with a valid PipelineContext instance. "
                    "Check that the ExecutionContext was created with all required parameters."
                )
            pipeline_context = context._pipeline_context
        else:
            pipeline_context = context

        output: Any
        if inspect.iscoroutinefunction(plugin_run_method):
            logger.debug(
                f"Step {step_name}: Async call: {plugin.__class__.__name__}.run(context)"
            )
            output = await plugin_run_method(pipeline_context)
        else:  # Synchronous plugin
            logger.debug(
                f"Step {step_name}: Sync call: {plugin.__class__.__name__}.run(context)"
            )
            output = plugin_run_method(pipeline_context)

        return output
