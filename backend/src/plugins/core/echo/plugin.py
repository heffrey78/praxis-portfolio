"""Echo plugin for testing control flow features."""

import asyncio
import logging
import re
from typing import Any, Match

from typing_extensions import override

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase

from .models import EchoConfig, EchoInput, EchoOutput
from .types import EchoResult

logger = logging.getLogger(__name__)


class EchoPlugin(PluginBase):
    """A simple echo plugin for testing pipelines and control flow.

    This plugin can:
    - Echo any value back
    - Set context variables
    - Simulate delays
    - Simulate failures
    - Evaluate ${} expressions in config values
    """

    # Modern declarative interface
    InputModel = EchoInput
    OutputModel = EchoOutput
    ConfigModel = EchoConfig

    # Plugin metadata
    NAME = "echo"
    VERSION = "0.1.0"
    DESCRIPTION = "Echoes values and updates context for testing"

    @override
    async def run(self, context: PipelineContext) -> Any:
        """Run the echo plugin."""
        logger.info(f"Running echo plugin with config: {self.cfg}")

        # Get config values using the new get_config method
        delay = self.get_config("delay", 0.0)
        should_fail = self.get_config("should_fail", False)
        error_message = self.get_config("error_message")
        echo_value = self.get_config("echo_value")
        set_context = self.get_config("set_context")
        append_to_list = self.get_config("append_to_list")

        # Simulate delay if configured
        if delay > 0:
            logger.info(f"Simulating delay of {delay} seconds")
            await asyncio.sleep(delay)

        # Check if we should fail
        if should_fail:
            error_msg = error_message or "Echo plugin failed as requested"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        # Process echo value - evaluate any ${} expressions
        echo_value = self._evaluate_value(echo_value, context)

        # Process context updates
        context_updates = {}
        if set_context:
            for key, value in set_context.items():
                evaluated_value = self._evaluate_value(value, context)
                context[key] = evaluated_value
                context_updates[key] = evaluated_value
                logger.info(f"Set context['{key}'] = {evaluated_value}")

        # Append to list if specified
        if append_to_list:
            list_name = append_to_list
            if list_name not in context:
                context[list_name] = []
            if isinstance(context[list_name], list):
                context[list_name].append(echo_value)
                logger.info(f"Appended {echo_value} to list '{list_name}'")

        # Create result
        result = EchoResult(
            echoed_value=echo_value,
            context_updates=context_updates,
            message=f"Echoed: {echo_value}",
        )

        # Create output
        output = EchoOutput(
            echoed_value=result.echoed_value,
            context_updates=result.context_updates,
            message=result.message,
        )

        # Set common output fields for easy connection
        context["echoed_value"] = echo_value
        context["text"] = str(echo_value)
        context["data"] = echo_value
        context["result"] = echo_value
        context["output"] = echo_value

        # Save echo output as artifact (context automatically handles loop prefixes)
        loop_idx = context.get_loop_iteration_index()
        logger.info(
            f"Echo plugin: About to save artifact. Loop iteration index: {loop_idx}"
        )
        await context.save_artifact("echo_output.txt", result.message)
        logger.info(f"Saved echo output: {result.message}")

        logger.info(f"Echo completed: {result.message}")
        return output

    def _evaluate_value(self, value: Any, context: PipelineContext) -> Any:
        """Evaluate ${} expressions in a value."""
        if isinstance(value, str):
            # Simple regex to find ${...} expressions
            pattern = r"\$\{([^}]+)\}"

            def replacer(match: Match[str]) -> str:
                expr = match.group(1)
                eval_context = {}
                try:
                    # Create evaluation context using public method
                    eval_context = dict(context.get_data())

                    # Add safe built-ins
                    safe_builtins = {
                        "len": len,
                        "int": int,
                        "str": str,
                        "float": float,
                        "bool": bool,
                        "list": list,
                        "dict": dict,
                        "tuple": tuple,
                        "min": min,
                        "max": max,
                        "sum": sum,
                        "abs": abs,
                        "split": str.split,
                        "upper": str.upper,
                        "lower": str.lower,
                    }
                    result = eval(expr, {"__builtins__": safe_builtins}, eval_context)  # nosec B307
                    logger.debug(f"Evaluated '{expr}' = {result}")
                    return str(result)
                except Exception as e:
                    logger.warning(f"Failed to evaluate expression '{expr}': {e}")
                    logger.debug(f"Available context keys: {list(eval_context.keys())}")
                    return match.group(0)  # Return original if evaluation fails

            # If the entire string is a single expression, return the evaluated value directly
            if (
                value.startswith("${")
                and value.endswith("}")
                and value.count("${") == 1
            ):
                expr = value[2:-1]
                eval_context = {}
                try:
                    # Create evaluation context using public method
                    eval_context = dict(context.get_data())

                    safe_builtins = {
                        "len": len,
                        "int": int,
                        "str": str,
                        "float": float,
                        "bool": bool,
                        "list": list,
                        "dict": dict,
                        "tuple": tuple,
                        "min": min,
                        "max": max,
                        "sum": sum,
                        "abs": abs,
                        "split": str.split,
                        "upper": str.upper,
                        "lower": str.lower,
                    }
                    result = eval(expr, {"__builtins__": safe_builtins}, eval_context)  # nosec B307
                    logger.debug(f"Evaluated whole expression '{expr}' = {result}")
                    return result
                except Exception as e:
                    logger.warning(f"Failed to evaluate expression '{expr}': {e}")
                    logger.debug(f"Available context keys: {list(eval_context.keys())}")
                    return value

            # Otherwise, replace expressions within the string
            return re.sub(pattern, replacer, value)

        if isinstance(value, dict):
            # Recursively evaluate dictionary values
            return {k: self._evaluate_value(v, context) for k, v in value.items()}

        if isinstance(value, list):
            # Recursively evaluate list items
            return [self._evaluate_value(item, context) for item in value]

        # Return other types as-is
        return value
