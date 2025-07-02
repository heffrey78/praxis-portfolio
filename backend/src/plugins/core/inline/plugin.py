"""Inline plugin for dynamic code execution in pipelines."""

import logging
import time
from typing import Any, Dict, List

from typing_extensions import override

from src.core.context import PipelineContext
from src.core.plugin_types import PluginType
from src.plugins.plugin_base import PluginBase

from .expression_evaluator import ExpressionEvaluator
from .models import InlineConfig, InlineInput, InlineOutput
from .script_executor import ScriptExecutor
from .types import ExecutionMode, SecurityContext

logger = logging.getLogger(__name__)


class InlinePlugin(PluginBase):
    """Plugin for executing inline Python code within pipelines.

    Supports two modes:
    1. Expression mode: Single-line Python expressions for simple transformations
    2. Script mode: Multi-line Python scripts for complex logic

    Both modes execute in a secure, sandboxed environment.
    """

    # Plugin metadata - NAME must match what's used in pipelines
    NAME = "inline"
    VERSION = "0.1.0"
    DESCRIPTION = "Execute inline Python code for dynamic transformations"

    # Plugin interface
    InputModel = InlineInput  # Flexible inputs via context
    OutputModel = InlineOutput
    ConfigModel = InlineConfig

    # Plugin type
    plugin_type = PluginType.DEFAULT

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the inline plugin."""
        super().__init__(*args, **kwargs)

        # Initialize evaluators
        self.expression_evaluator = ExpressionEvaluator()
        self.script_executor = ScriptExecutor(
            SecurityContext(max_execution_time=self.get_config("timeout", 5.0))
        )

    @override
    async def run(self, context: PipelineContext) -> Any:
        """Execute inline code based on configured mode.

        Args:
            context: Pipeline context containing inputs and state

        Returns:
            InlineOutput with execution results
        """
        start_time = time.time()

        # Get configuration
        mode = ExecutionMode(self.get_config("mode", "expression"))
        expression = self.get_config("expression")
        script = self.get_config("script")

        # Gather inputs from context
        inputs = self._gather_inputs(context)

        logger.info(f"Executing inline {mode.value} with {len(inputs)} inputs")

        try:
            if mode == ExecutionMode.EXPRESSION:
                result = await self._execute_expression(expression, inputs, context)
            else:
                result = await self._execute_script(script, inputs, context)

            execution_time = time.time() - start_time

            # Update context with outputs
            if isinstance(result.outputs, dict):
                for key, value in result.outputs.items():
                    context[key] = value
                    logger.debug(f"Set context['{key}'] = {value}")

            # Create output
            return InlineOutput(
                result=result.value,
                outputs=result.outputs,
                execution_time=execution_time,
                logs=result.logs,
            )

        except Exception as e:
            logger.error(f"Inline execution failed: {e}")
            execution_time = time.time() - start_time

            return InlineOutput(
                result=None,
                outputs={"error": str(e)},
                execution_time=execution_time,
                logs=[f"ERROR: {str(e)}"],
            )

    def _gather_inputs(self, context: PipelineContext) -> Dict[str, Any]:
        """Gather all available inputs from context.

        Args:
            context: Pipeline context

        Returns:
            Dictionary of input values
        """
        inputs = {}

        # Get all context data
        inputs.update(context.get_data())

        # Remove internal fields
        internal_fields = {
            "_loop_iteration_index",
            "_loop_step_name",
            "task_history",
            "metadata",
        }

        for field in internal_fields:
            inputs.pop(field, None)

        return inputs

    async def _execute_expression(
        self, expression: str, inputs: Dict[str, Any], context: PipelineContext
    ) -> Any:
        """Execute a single expression.

        Args:
            expression: Python expression to evaluate
            inputs: Available input values
            context: Pipeline context

        Returns:
            Execution result
        """
        from .types import InlineExecutionResult

        logs = []
        try:
            # Evaluate the expression
            result = self.expression_evaluator.evaluate(expression, inputs)

            logs.append(f"Evaluated expression: {expression}")

            # For expressions, the result is the direct value
            outputs = {"result": result}

            # Also set common output fields for compatibility
            context["result"] = result
            context["output"] = result
            if isinstance(result, str):
                context["text"] = result
            context["data"] = result

            return InlineExecutionResult(
                value=result,
                outputs=outputs,
                context_updates={},
                logs=logs,
                execution_time=0.0,  # Will be calculated by caller
            )

        except Exception as e:
            error_msg = f"Expression evaluation failed: {str(e)}"
            logs.append(f"ERROR: {error_msg}")
            raise ValueError(error_msg) from e

    async def _execute_script(
        self, script: str, inputs: Dict[str, Any], context: PipelineContext
    ) -> Any:
        """Execute a multi-line script.

        Args:
            script: Python script to execute
            inputs: Available input values
            context: Pipeline context

        Returns:
            Execution result
        """
        # Execute the script
        result = self.script_executor.execute(
            script=script,
            inputs=inputs,
            context=context,
            artifacts=self.artifact_manager,
        )

        # Set common output fields
        if result.outputs:
            # If there's a 'result' key, use it as the main result
            if "result" in result.outputs:
                context["result"] = result.outputs["result"]
                context["output"] = result.outputs["result"]
            # Otherwise use the entire outputs dict
            else:
                context["result"] = result.outputs
                context["output"] = result.outputs

            context["data"] = result.outputs

        return result

    @classmethod
    def validate_config(cls, config: Dict[str, Any]) -> List[str]:
        """Validate plugin configuration.

        Args:
            config: Configuration dictionary

        Returns:
            List of validation error messages
        """
        errors = []

        # Validate using Pydantic model
        try:
            InlineConfig(**config)
        except Exception as e:
            errors.append(f"Configuration validation failed: {str(e)}")
            return errors

        # Additional validation for script content
        if config.get("mode") == "script" and config.get("script"):
            script_errors = ScriptExecutor.validate_script(config["script"])
            errors.extend(script_errors)

        return errors
