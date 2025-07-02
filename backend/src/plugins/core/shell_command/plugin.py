"""Shell command execution plugin with interactive support."""

import asyncio
import json
import logging
import os
import shlex
import signal
import time
from pathlib import Path
from typing import Any, ClassVar, Coroutine, Dict, Optional, Type

from pydantic import BaseModel

from src.core.context import PipelineContext
from src.core.plugin_types import PluginType
from src.plugins.plugin_base import PluginBase

from .models import ShellCommandConfig, ShellCommandInput, ShellCommandOutput
from .shell_detector import detect_shell, get_shell_command, validate_shell_command
from .types import (
    SENSITIVE_ENV_VARS,
    CommandExecutionResult,
)

logger = logging.getLogger(__name__)


class ShellCommandPlugin(PluginBase):
    """Execute shell commands as pipeline steps with optional interactive support."""

    plugin_type: ClassVar[PluginType] = PluginType.DEFAULT

    InputModel: ClassVar[Optional[Type[BaseModel]]] = ShellCommandInput
    OutputModel: ClassVar[Optional[Type[BaseModel]]] = ShellCommandOutput
    ConfigModel: ClassVar[Optional[Type[BaseModel]]] = ShellCommandConfig

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize shell command plugin."""
        super().__init__(*args, **kwargs)
        self.max_output_size = 10 * 1024 * 1024  # 10MB
        self._input_instance: Optional[ShellCommandInput] = None

    async def run(self, context: PipelineContext) -> ShellCommandOutput:
        """Execute the configured shell command."""
        config = self.cfg
        assert isinstance(config, ShellCommandConfig)

        # Validate command is not empty
        if not config.command:
            raise ValueError("Command cannot be empty")

        # Execute command
        if config.stream_output:
            # Streaming mode reads output in chunks but still buffers it
            logger.debug("Streaming output enabled - reading in chunks")

        return await self._execute_command(context, config)

    async def _execute_command(
        self, context: PipelineContext, config: ShellCommandConfig
    ) -> ShellCommandOutput:
        """Execute a non-interactive shell command."""
        start_time = time.time()

        # Prepare environment
        env = self._prepare_environment(context, config)

        # Prepare command arguments
        shell_used = None
        if config.shell_mode:
            # Detect shell if not specified
            shell = config.shell or detect_shell()
            shell_used = shell

            # Validate shell-specific command safety
            validate_shell_command(shell, config.command)

            # Get full shell command
            cmd_parts = get_shell_command(shell, config.command, config.shell_args)

            logger.debug(f"Executing command in {shell} shell")
        else:
            # Direct command execution (no shell)
            logger.debug("Executing command directly (no shell)")
            cmd_parts = self._parse_command(config.command)

        # Set working directory
        cwd = None
        if config.working_dir:
            # First try to resolve the path
            try:
                cwd = Path(config.working_dir).resolve()
            except Exception as e:
                raise ValueError(
                    f"Invalid working directory path '{config.working_dir}': {e}"
                ) from e

            if not cwd.exists():
                # Provide helpful error message
                parent = cwd.parent
                if parent.exists():
                    raise ValueError(
                        f"Working directory does not exist: '{config.working_dir}' "
                        f"(resolved to '{cwd}'). Available directories in '{parent}': "
                        f"{[d.name for d in parent.iterdir() if d.is_dir()]}"
                    )
                raise ValueError(
                    f"Working directory does not exist: '{config.working_dir}' "
                    f"(resolved to '{cwd}'). Parent directory '{parent}' also does not exist."
                )
            if not cwd.is_dir():
                raise ValueError(
                    f"Working directory is not a directory: '{config.working_dir}' "
                    f"(resolved to '{cwd}' which is a file)"
                )

        logger.info(f"Executing command: {config.command}")
        if cwd:
            logger.info(f"Working directory: {cwd}")

        try:
            # Create subprocess
            if config.stream_output:
                # Streaming mode - read output in chunks
                try:
                    (
                        process,
                        stdout_data,
                        stderr_data,
                    ) = await self._execute_with_streaming(cmd_parts, env, cwd, config)
                    timed_out = False
                except asyncio.TimeoutError:
                    # Get any partial output
                    stdout_data = b""
                    stderr_data = b""
                    timed_out = True

                    # Create a mock process for consistency
                    class MockProcess:
                        returncode: int = -1

                    process = MockProcess()
                    logger.warning(f"Command timed out after {config.timeout} seconds")
            else:
                # Standard mode - buffer all output
                if os.name != "nt":
                    # Unix: use start_new_session for process group
                    process = await asyncio.create_subprocess_exec(
                        *cmd_parts,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                        if config.capture_stderr
                        else asyncio.subprocess.STDOUT,
                        env=env,
                        cwd=cwd,
                        start_new_session=True,
                    )
                else:
                    # Windows: no process group support
                    process = await asyncio.create_subprocess_exec(
                        *cmd_parts,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.PIPE
                        if config.capture_stderr
                        else asyncio.subprocess.STDOUT,
                        env=env,
                        cwd=cwd,
                    )

                # Set up timeout
                try:
                    stdout_data, stderr_data = await asyncio.wait_for(
                        process.communicate(), timeout=config.timeout
                    )
                    timed_out = False
                except asyncio.TimeoutError:
                    # Kill process group on timeout
                    if os.name != "nt" and process.pid:
                        try:
                            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                            await asyncio.sleep(0.5)  # Give it time to terminate
                            if process.returncode is None:
                                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    else:
                        process.terminate()
                        await asyncio.sleep(0.5)
                        if process.returncode is None:
                            process.kill()

                    # Get any partial output
                    try:
                        stdout_data, stderr_data = await asyncio.wait_for(
                            process.communicate(), timeout=2.0
                        )
                    except asyncio.TimeoutError:
                        stdout_data = b""
                        stderr_data = b""

                    timed_out = True
                    logger.warning(f"Command timed out after {config.timeout} seconds")

            # Process output
            result = self._process_output(
                stdout_data,
                stderr_data,
                process.returncode if process.returncode is not None else -1,
                time.time() - start_time,
                timed_out,
                config,
            )

            # Check exit code
            if result.exit_code not in config.success_exit_codes and not timed_out:
                error_msg = f"Command failed with exit code {result.exit_code}"
                if result.stderr:
                    error_msg += f"\nStderr: {result.stderr}"
                raise RuntimeError(error_msg)

            if timed_out:
                raise RuntimeError(f"Command timed out after {config.timeout} seconds")

            # Print output to console if not empty
            if result.stdout.strip():
                from rich.console import Console

                console = Console()
                console.print(result.stdout, end="")

            # Create output
            return ShellCommandOutput(
                stdout=result.stdout,
                stderr=result.stderr,
                exit_code=result.exit_code,
                parsed_data=result.parsed_data,
                command_executed=config.command,
                execution_time=result.execution_time,
                shell_used=shell_used,
                was_streamed=config.stream_output,
            )

        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            raise

    def _prepare_environment(
        self, context: PipelineContext, config: ShellCommandConfig
    ) -> Dict[str, str]:
        """Prepare environment variables for command execution."""
        # Start with current environment
        env = os.environ.copy()

        # Filter out sensitive variables
        for var in SENSITIVE_ENV_VARS:
            env.pop(var, None)

        # Add configured environment variables
        env.update(config.env)

        # Add task_id as it's commonly needed
        task_id = context.get("task_id")
        if task_id:
            env["task_id"] = str(task_id)

        # Add inputs from the InputModel instance (includes connection inputs)
        if self._input_instance:
            # The input instance contains all resolved inputs including connections
            input_data = self._input_instance.model_dump()
            for key, value in input_data.items():
                if value is not None and key not in env:
                    # Only expose simple types as environment variables
                    if isinstance(value, str):
                        env[key] = value
                        logger.debug(
                            f"Added input to env: {key}={value[:50] if len(value) > 50 else value}..."
                        )
                    elif isinstance(value, (int, float, bool)):
                        env[key] = str(value)
                        logger.debug(f"Added input to env: {key}={value}")
                    elif hasattr(value, "__dict__"):
                        # Handle nested models
                        for attr_name, attr_value in value.__dict__.items():
                            if isinstance(attr_value, (str, int, float, bool)):
                                env_key = f"{key}_{attr_name}"
                                env[env_key] = str(attr_value)
                                logger.debug(
                                    f"Added nested input to env: {env_key}={attr_value}"
                                )

        # Also add commonly used outputs from previous steps
        # This maintains backward compatibility for pipelines that don't use connections
        context_data = context.get_data() if hasattr(context, "get_data") else {}

        # Add all simple context values (including pipeline parameters) to environment
        for key, value in context_data.items():
            if key not in env and value is not None:
                # Only expose simple types as environment variables
                if isinstance(value, str):
                    env[key] = value
                    logger.debug(
                        f"Added context data to env: {key}={value[:50] if len(value) > 50 else value}..."
                    )
                elif isinstance(value, (int, float, bool)):
                    env[key] = str(value)
                    logger.debug(f"Added context data to env: {key}={value}")

        return env

    def _parse_command(self, command: str) -> list[str]:
        """Parse command string into arguments.

        Simple parsing - for complex commands, users should use arrays in config.
        """
        # Very basic parsing - split on spaces but respect quotes
        try:
            return shlex.split(command)
        except ValueError as e:
            logger.warning(f"Failed to parse command with shlex: {e}")
            # Fallback to simple split
            return command.split()

    def _process_output(
        self,
        stdout_data: bytes,
        stderr_data: Optional[bytes],
        exit_code: int,
        execution_time: float,
        timed_out: bool,
        config: ShellCommandConfig,
    ) -> CommandExecutionResult:
        """Process command output."""
        # Decode output with error handling
        stdout = self._decode_output(stdout_data)
        stderr = self._decode_output(stderr_data) if stderr_data else ""

        # Truncate if too large
        if len(stdout) > self.max_output_size:
            stdout = stdout[: self.max_output_size] + "\n... [output truncated]"
        if len(stderr) > self.max_output_size:
            stderr = stderr[: self.max_output_size] + "\n... [output truncated]"

        # Try to parse JSON if requested
        parsed_data = None
        if config.parse_mode == "json" and stdout.strip():
            try:
                parsed_data = json.loads(stdout.strip())
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse output as JSON: {e}")

        return CommandExecutionResult(
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            execution_time=execution_time,
            timed_out=timed_out,
            parsed_data=parsed_data,
        )

    def _decode_output(self, data: bytes) -> str:
        """Decode bytes output with error handling."""
        if not data:
            return ""

        # Try UTF-8 first, then fall back to other encodings
        for encoding in ["utf-8", "latin-1", "cp1252"]:
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue

        # If all else fails, decode with replacement
        return data.decode("utf-8", errors="replace")

    async def _execute_with_streaming(
        self,
        cmd_parts: list[str],
        env: Dict[str, str],
        cwd: Optional[Path],
        config: ShellCommandConfig,
    ) -> tuple[Any, bytes, bytes]:
        """Execute command with streaming output.

        Note: Real-time streaming with callbacks will be implemented in a future version.
        For now, this reads output in chunks but still returns buffered data.
        """
        # Create subprocess
        if os.name != "nt":
            process = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
                if config.capture_stderr
                else asyncio.subprocess.STDOUT,
                env=env,
                cwd=cwd,
                start_new_session=True,
            )
        else:
            process = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
                if config.capture_stderr
                else asyncio.subprocess.STDOUT,
                env=env,
                cwd=cwd,
            )

        # Read output in chunks
        stdout_chunks: list[bytes] = []
        stderr_chunks: list[bytes] = []

        async def read_stream(
            stream: asyncio.StreamReader, chunks: list[bytes]
        ) -> None:
            """Read from stream in chunks."""
            while True:
                try:
                    chunk = await asyncio.wait_for(
                        stream.read(config.buffer_size), timeout=1.0
                    )
                    if not chunk:
                        break
                    chunks.append(chunk)
                    # In the future, we would call a callback here
                    # callback(StreamChunk(data=chunk.decode('utf-8', errors='replace'), ...))
                except asyncio.TimeoutError:
                    # Check if process is still running
                    if process.returncode is not None:
                        # Process finished, read any remaining data
                        remaining = await stream.read()
                        if remaining:
                            chunks.append(remaining)
                        break
                    # Otherwise continue reading

        # Read both streams concurrently
        tasks: list[Coroutine[Any, Any, None]] = []
        if process.stdout:
            tasks.append(read_stream(process.stdout, stdout_chunks))
        if config.capture_stderr and process.stderr:
            tasks.append(read_stream(process.stderr, stderr_chunks))

        try:
            # Wait for reading to complete or timeout
            await asyncio.wait_for(asyncio.gather(*tasks), timeout=config.timeout)
            # Wait for process to complete
            await process.wait()
        except asyncio.TimeoutError:
            # Kill process on timeout
            if os.name != "nt" and process.pid:
                try:
                    os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                    await asyncio.sleep(0.5)
                    if process.returncode is None:
                        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                process.terminate()
                await asyncio.sleep(0.5)
                if process.returncode is None:
                    process.kill()
            # Combine any partial output
            stdout_data = b"".join(stdout_chunks)
            stderr_data = b"".join(stderr_chunks) if config.capture_stderr else b""
            # Re-raise to be handled by caller
            raise asyncio.TimeoutError(
                f"Command timed out after {config.timeout} seconds"
            ) from None

        # Combine chunks
        stdout_data = b"".join(stdout_chunks)
        stderr_data = b"".join(stderr_chunks) if config.capture_stderr else b""

        return process, stdout_data, stderr_data

    async def health_check(self) -> bool:
        """Check if shell execution is available."""
        try:
            # Try to execute a simple command
            process = await asyncio.create_subprocess_exec(
                "echo",
                "health_check",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=5.0)
            return process.returncode == 0
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False
