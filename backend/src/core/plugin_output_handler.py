import logging
from typing import TYPE_CHECKING, Any, Union

from pydantic import BaseModel

from src.core.context import PipelineContext

if TYPE_CHECKING:
    from src.core.execution_context import ExecutionContext
else:
    # Use object for runtime compatibility
    ExecutionContext = object  # type: ignore[assignment, misc]

from src.core.pipeline_definition import StepConfig
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PluginOutputHandler:
    """
    Handles the processing of plugin outputs and their integration into the pipeline context.
    """

    async def handle_output(
        self,
        raw_plugin_output: Any,
        plugin_instance: PluginBase,
        step: StepConfig,  # Renamed from step_config for consistency with DAGExecutor
        context: Union[PipelineContext, Any],  # Any covers ExecutionContext
    ) -> None:  # Returns None as it modifies context directly
        """
        Processes the raw output from a plugin and merges it into the context.

        Args:
            raw_plugin_output: The output directly from the plugin's run method.
            plugin_instance: The instance of the plugin that was run.
            step: The configuration of the step that was executed.
            context: The pipeline context to merge results into.
        """
        if raw_plugin_output is None:
            logger.debug(f"Step {step.name} produced no output (None).")
            # Optionally, store None under the step name if that's desired behavior
            # context.merge_data({step.name: None}) # Or handle as per requirements
            return

        output_for_context: Any = None

        # Check if output is a Pydantic BaseModel
        if isinstance(raw_plugin_output, BaseModel):
            logger.debug(
                f"Step {step.name} output is a Pydantic BaseModel. Dumping to dict for context."
            )
            output_for_context = raw_plugin_output.model_dump(mode="json")
        # For non-Pydantic outputs (e.g., dict or other types)
        else:
            logger.debug(
                f"Step {step.name} output is not a Pydantic model. Using as-is for context."
            )
            output_for_context = raw_plugin_output

        if output_for_context is not None:
            logger.info(f"Merging output from step '{step.name}' into context.")

            # Handle different context types
            if hasattr(context, "update"):
                # PipelineContext has update method
                context.update({step.name: output_for_context})

                # Also store individual output fields for connections to work
                if isinstance(output_for_context, dict):
                    for field_name, field_value in output_for_context.items():
                        context.update({field_name: field_value})
                        logger.debug(
                            f"Stored output field '{field_name}' from step '{step.name}' in context"
                        )
            else:
                # ExecutionContext uses dict-like interface
                context[step.name] = output_for_context

                # Also store individual output fields for connections to work
                if isinstance(output_for_context, dict):
                    for field_name, field_value in output_for_context.items():
                        context[field_name] = field_value
                        logger.debug(
                            f"Stored output field '{field_name}' from step '{step.name}' in context"
                        )

            logger.debug(
                f"Output of step {step.name} ({type(output_for_context)}) merged into context. Keys: {list(context.get_data().keys()) if hasattr(context, 'get_data') else 'N/A'}"
            )
        else:
            # This case should ideally be caught by raw_plugin_output is None,
            # but as a safeguard:
            logger.debug(
                f"Step {step.name} resulted in `output_for_context` being None after processing. Not merging."
            )
