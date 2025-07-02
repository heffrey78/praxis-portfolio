"""Script executor using RestrictedPython for secure multi-line code execution."""

import logging
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from RestrictedPython import (
    PrintCollector,
    compile_restricted,
    safe_builtins,
    utility_builtins,
)
from RestrictedPython.Guards import (
    full_write_guard,
    guarded_iter_unpack_sequence,
    guarded_unpack_sequence,
    safer_getattr,
)

from .types import InlineExecutionResult, SecurityContext
from .utils import InlineUtils

if TYPE_CHECKING:
    from src.core.context import PipelineContext
    from src.services.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)


class ScriptExecutor:
    """Executes Python scripts in a restricted environment."""

    def __init__(self, security_context: Optional[SecurityContext] = None) -> None:
        self.security = security_context or SecurityContext()
        self._setup_safe_globals()

    def _setup_safe_globals(self) -> None:
        """Set up the safe global environment for script execution."""
        # Create a copy of safe_builtins and add missing safe types
        enhanced_builtins = dict(safe_builtins)
        enhanced_builtins.update(
            {
                "dict": dict,
                "list": list,  # Override limited_builtins version
                "set": set,
                "frozenset": frozenset,
                "enumerate": enumerate,
                "reversed": reversed,
                "sum": sum,
                "min": min,
                "max": max,
                "all": all,
                "any": any,
            }
        )

        # Start with RestrictedPython's safe globals
        self.safe_globals = {
            "__builtins__": enhanced_builtins,
            "__name__": "restricted_module",
            "__metaclass__": type,
            # Guards for various operations
            "_getiter_": iter,
            "_iter_unpack_sequence_": guarded_iter_unpack_sequence,
            "_unpack_sequence_": guarded_unpack_sequence,
            "_getitem_": self._getitem,
            "_getattr_": safer_getattr,
            "_write_": full_write_guard,
            "_inplacevar_": self._inplacevar,
            "_print_": PrintCollector,  # Pass the class
            # Additional functions from utility_builtins
            **utility_builtins,
        }

    def _getitem(self, obj: Any, index: Any) -> Any:
        """Safe getitem implementation."""
        return obj[index]

    def _inplacevar(self, op: str, x: Any, y: Any) -> Any:
        """Handle in-place variable operations like +=, -=, etc."""
        if op == "+=":
            return x + y
        if op == "-=":
            return x - y
        if op == "*=":
            return x * y
        if op == "/=":
            return x / y
        if op == "//=":
            return x // y
        if op == "%=":
            return x % y
        if op == "**=":
            return x**y
        if op == "&=":
            return x & y
        if op == "|=":
            return x | y
        if op == "^=":
            return x ^ y
        if op == "<<=":
            return x << y
        if op == ">>=":
            return x >> y
        raise ValueError(f"Unsupported in-place operation: {op}")

    def execute(
        self,
        script: str,
        inputs: Dict[str, Any],
        context: "PipelineContext",
        artifacts: "ArtifactManager",
    ) -> InlineExecutionResult:
        """Execute a script in the restricted environment.

        Args:
            script: Python script to execute
            inputs: Input values available to the script
            context: Pipeline context
            artifacts: Artifact manager

        Returns:
            InlineExecutionResult with outputs and logs
        """
        start_time = time.time()
        self._captured_logs = []

        try:
            # Compile the script
            byte_code = compile_restricted(script, filename="<inline>", mode="exec")

            # compile_restricted returns a code object directly if successful
            if not byte_code:
                raise ValueError("Script compilation failed")

            # Set up the execution environment
            outputs: Dict[str, Any] = {}

            # Create the execution globals
            exec_globals = dict(self.safe_globals)

            # Add execution-specific variables
            exec_globals.update(
                {
                    "inputs": inputs,
                    "outputs": outputs,
                    "context": context,
                    "artifacts": artifacts,
                    "utils": InlineUtils,
                    "logger": self._create_script_logger(),
                }
            )

            # Also make input values available as top-level variables
            # This allows scripts to use 'values' instead of 'inputs["values"]'
            for key, value in inputs.items():
                if key not in exec_globals:  # Don't override special variables
                    exec_globals[key] = value

            # Execute the script
            exec(byte_code, exec_globals)  # nosec B102

            # Extract outputs from exec_globals (they may have been modified)
            raw_outputs = exec_globals.get("outputs", {})
            result_outputs: Dict[str, Any] = (
                raw_outputs if isinstance(raw_outputs, dict) else {}
            )

            # Get main result if set
            result_value = result_outputs.get("result", result_outputs)

            # Get printed output from PrintCollector if present
            if "_print" in exec_globals:
                print_obj = exec_globals["_print"]
                # Check if it's a PrintCollector instance
                if isinstance(print_obj, PrintCollector) and hasattr(print_obj, "txt"):
                    # txt is a list of strings
                    printed_text = "".join(str(line) for line in print_obj.txt)
                    if printed_text:
                        self._captured_logs.extend(printed_text.strip().split("\n"))

            execution_time = time.time() - start_time

            return InlineExecutionResult(
                value=result_value,
                outputs=result_outputs,
                context_updates={},  # Context updates handled by plugin
                logs=self._captured_logs,
                execution_time=execution_time,
            )

        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"Script execution failed: {str(e)}"
            logger.error(error_msg)
            self._captured_logs.append(f"ERROR: {error_msg}")

            return InlineExecutionResult(
                value=None,
                outputs={"error": str(e)},
                context_updates={},
                logs=self._captured_logs,
                execution_time=execution_time,
            )

    def _create_script_logger(self) -> Any:
        """Create a logger-like object for scripts."""

        class ScriptLogger:
            def __init__(self, log_list: Any) -> None:
                self.logs = log_list

            def info(self, msg: Any) -> None:
                self.logs.append(f"INFO: {msg}")

            def warning(self, msg: Any) -> None:
                self.logs.append(f"WARNING: {msg}")

            def error(self, msg: Any) -> None:
                self.logs.append(f"ERROR: {msg}")

            def debug(self, msg: Any) -> None:
                self.logs.append(f"DEBUG: {msg}")

        return ScriptLogger(self._captured_logs)

    @staticmethod
    def validate_script(script: str) -> List[str]:
        """Validate a script and return any errors or warnings.

        Args:
            script: Python script to validate

        Returns:
            List of error/warning messages
        """
        messages = []

        try:
            byte_code = compile_restricted(script, filename="<validation>", mode="exec")

            if not byte_code:
                messages.append("Failed to compile script")

        except Exception as e:
            messages.append(f"Compilation error: {str(e)}")

        return messages
