import logging
from typing import Any, Dict

from pydantic import BaseModel

from src.core.connections import EnhancedContext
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
        step: StepConfig, # Renamed from step_config for consistency with DAGExecutor
        context: EnhancedContext
    ) -> None: # Returns None as it modifies context directly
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

        # Check if it's a modern Pydantic plugin with a defined OutputModel
        # and the output matches that model.
        if plugin_instance._is_modern_pydantic_plugin() and \
           hasattr(plugin_instance, 'OutputModel') and \
           plugin_instance.OutputModel and \
           isinstance(raw_plugin_output, plugin_instance.OutputModel):
            logger.debug(f"Step {step.name} output is instance of its OutputModel. Dumping to dict for context.")
            output_for_context = raw_plugin_output.model_dump(mode='json')
        # Handle other Pydantic BaseModel instances that might not be the specific OutputModel
        elif isinstance(raw_plugin_output, BaseModel):
            logger.debug(f"Step {step.name} output is a generic Pydantic BaseModel. Dumping to dict for context.")
            output_for_context = raw_plugin_output.model_dump(mode='json')
        # For legacy or non-Pydantic outputs, assume it's already a dict or compatible
        else:
            logger.debug(f"Step {step.name} output is not a Pydantic model. Using as-is for context.")
            output_for_context = raw_plugin_output

        if output_for_context is not None:
            logger.info(f"Merging output from step '{step.name}' into context.")
            context.update({step.name: output_for_context})
            logger.debug(f"Output of step {step.name} ({type(output_for_context)}) merged into context. Keys: {list(context._data.keys())}")
        else:
            # This case should ideally be caught by raw_plugin_output is None,
            # but as a safeguard:
            logger.debug(f"Step {step.name} resulted in `output_for_context` being None after processing. Not merging.") 