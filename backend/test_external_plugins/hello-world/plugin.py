"""Hello-World plugin implementation."""

import logging
from typing import Any

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase
from src.core.plugin_types import PluginType

from .models import HelloWorldInput, HelloWorldOutput, HelloWorldConfig
from .types import HelloWorldResult

logger = logging.getLogger(__name__)


class HelloWorldPlugin(PluginBase):
    """Hello-World plugin for Praxis pipelines.

    This plugin demonstrates the basic structure for a transform plugin.
    Customize the implementation based on your specific needs.
    """

    # Modern declarative interface
    InputModel = HelloWorldInput
    OutputModel = HelloWorldOutput
    ConfigModel = HelloWorldConfig

    # Plugin metadata
    plugin_type = PluginType.DEFAULT
    NAME = "hello-world"
    VERSION = "0.1.0"
    DESCRIPTION = "A transform plugin that processes data"

    async def run(self, context: PipelineContext) -> Any:
        """Execute the plugin's main functionality.

        Args:
            context: Pipeline context containing input/output data

        Returns:
            Plugin output as HelloWorldOutput instance
        """
        logger.info(f"Running {self.NAME} plugin")

        # Get input data from context
        input_data = context.get("data")
        options = context.get("options", {})

        # Get configuration
        mode = self.get_config("mode", "default")
        verbose = self.get_config("verbose", False)

        if verbose:
            logger.info(f"Processing with mode: {mode}")
            logger.info(f"Input data type: {type(input_data).__name__}")

        try:
            # TODO: Implement your plugin logic here
            # This is where you would process the input data

            # Example processing
            result = HelloWorldResult(
                processed_data=input_data,  # Replace with actual processing
                metadata={
                    "mode": mode,
                    "timestamp": context.get("timestamp", ""),
                    "plugin_version": self.VERSION
                }
            )

            # Create output
            output = HelloWorldOutput(
                result=result.processed_data,
                metadata=result.metadata,
                success=result.success,
                error_message=result.error_message
            )

            # Set output in context for downstream steps
            context["result"] = result.processed_data
            context["hello-world_output"] = output.model_dump()

            # Save result as artifact if needed
            if self.artifact_manager:
                await context.save_artifact(
                    "hello-world_result.json",
                    output.model_dump_json(indent=2)
                )

            logger.info(f"{self.NAME} plugin completed successfully")
            return output

        except Exception as e:
            logger.error(f"Error in {self.NAME} plugin: {e}")

            # Return error output
            output = HelloWorldOutput(
                result=None,
                metadata={"error": str(e)},
                success=False,
                error_message=str(e)
            )

            context["error"] = str(e)
            return output
