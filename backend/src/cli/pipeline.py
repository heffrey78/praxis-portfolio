"""Pipeline management commands."""

# NOTE: Order matters for imports used below
import asyncio
import atexit
import contextlib
import json
import logging
import signal
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set, Tuple, Union

import questionary
import typer
import yaml
from pydantic import BaseModel
from rich.console import Console
from rich.table import Table

from src.cli.utils import add_debug_option, logger
from src.core.context import PipelineContext
from src.core.dag_executor import StepProgress, StepStatus
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException
from src.core.event_loop_manager import get_loop_manager
from src.core.execution_context import create_execution_context
from src.core.file_loader import FileLoaderProtocol
from src.core.logging import setup_logging
from src.core.pipeline_definition import PipelineDefinition
from src.core.pipeline_operations import execute_step_rerun
from src.core.pipeline_params import PipelineParameters
from src.plugins.plugin_base import PluginBase

if TYPE_CHECKING:
    from src.core.pipeline_definition import StepConfig
    from src.core.task_manager import TaskManager

app = typer.Typer(help="Pipeline management commands")
console = Console()

# Add debug option to app
add_debug_option(app)


def print_error_with_traceback(e: Exception, message: str = "Error") -> None:
    """Print error with optional traceback in debug mode."""
    console.print(f"[red]{message}:[/red] {str(e)}")

    # Show full traceback if debug logging is enabled
    if logging.getLogger().isEnabledFor(logging.DEBUG):
        console.print("\n[red]Full traceback:[/red]")
        console.print(traceback.format_exc())


@app.callback(invoke_without_command=True)
def pipeline_callback(ctx: typer.Context) -> None:
    """Show interactive selection menu when no command is provided."""
    if ctx.invoked_subcommand is None:
        # Run the pipeline command with no arguments to trigger interactive mode
        try:
            container = DependencyContainer()
            pipeline_name = select_pipeline(container)
            if not pipeline_name:
                console.print("[red]No pipeline selected[/red]")
                raise typer.Exit(1) from None

            # Get pipeline definition
            pipeline, error = get_pipeline(container, pipeline_name)
            if error or pipeline is None:
                console.print(f"[red]Error:[/red] {error or 'Pipeline not found'}")
                raise typer.Exit(1) from None

            # Always collect parameters interactively when no command is provided
            params = collect_interactive_params(pipeline)

            # Check if pipeline has interactive agent steps
            if _has_interactive_agent_steps(pipeline):
                # Use interactive executor for beautiful agent experience
                asyncio.run(_run_interactive_pipeline(container, pipeline, params))
            else:
                # Use standard executor
                executor = PipelineExecutor(container)
                try:
                    success, error = executor.execute(
                        pipeline, params, quiet=False, verbose=False
                    )
                    if not success:
                        console.print(f"[red]Error:[/red] {error}")
                        raise typer.Exit(1) from None
                    console.print("\n[green]Pipeline completed successfully![/green]")
                except Exception as e:
                    print_error_with_traceback(e, "Error")
                    raise typer.Exit(1) from None
                finally:
                    executor.close()
        except Exception as e:
            print_error_with_traceback(e, "Error")
            raise typer.Exit(1) from None


def get_event_loop() -> asyncio.AbstractEventLoop:
    """Get or create an event loop for the current thread."""
    return get_loop_manager().get_event_loop()


class PipelineExecutor:
    """Synchronous wrapper for pipeline execution."""

    _instances: set["PipelineExecutor"] = set()  # Track all instances for cleanup
    _cleanup_lock = threading.Lock()
    _is_shutting_down = False
    _cleanup_registered = False

    def __init__(self, container: DependencyContainer) -> None:
        self.container = container
        self._executor = ThreadPoolExecutor(max_workers=1)
        self.service_registry = container.get_service_registry()
        self._tasks: Set[asyncio.Task[None]] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        # Register with event loop manager
        get_loop_manager().register_executor(self)

        # Register this instance
        with PipelineExecutor._cleanup_lock:
            PipelineExecutor._instances.add(self)
            if not hasattr(PipelineExecutor, "_cleanup_registered"):
                self._register_cleanup_handlers()
                PipelineExecutor._cleanup_registered = True

    def _register_cleanup_handlers(self) -> None:
        """Register cleanup handlers for graceful shutdown."""

        def cleanup_handler(
            signum: Optional[int] = None, frame: Optional[Any] = None
        ) -> None:
            """Handle cleanup on signals."""
            if PipelineExecutor._is_shutting_down:
                return

            PipelineExecutor._is_shutting_down = True
            logger.info("Initiating graceful shutdown...")

            # Clean up all instances
            with PipelineExecutor._cleanup_lock:
                instances = list(PipelineExecutor._instances)
                for instance in instances:
                    try:
                        instance._synchronous_cleanup_on_exit()
                    except Exception as e:
                        logger.error(f"Error during synchronous_cleanup_on_exit: {e}")
                PipelineExecutor._instances.clear()

            # Re-raise the signal if it was a signal handler
            if signum is not None:
                signal.default_int_handler(signum, frame)

        # Register signal handlers
        signal.signal(signal.SIGINT, cleanup_handler)
        signal.signal(signal.SIGTERM, cleanup_handler)

        # Register atexit handler
        atexit.register(cleanup_handler)

    def _synchronous_cleanup_on_exit(self) -> None:
        """Perform only synchronous cleanup tasks suitable for atexit."""
        logger.debug("PipelineExecutor._synchronous_cleanup_on_exit() called")
        # --- Cancel Pending Pipeline Tasks (Synchronous part) ---
        cancelled_tasks: List[asyncio.Task[None]] = []
        if hasattr(self, "_tasks") and self._tasks:
            for task in self._tasks:
                if task and not task.done():
                    # Cannot await task.cancel() here, just mark for cancellation
                    # The loop running these tasks should handle actual cancellation
                    task.cancel()  # This is a synchronous call to request cancellation
                    cancelled_tasks.append(task)
            if cancelled_tasks:
                logger.debug(
                    f"Requested cancellation for {len(cancelled_tasks)} pending pipeline tasks during exit."
                )
            # Do not clear self._tasks here as other parts of close() might need it if called separately.

        # --- Shutdown Thread Pool Executor (Synchronous) ---
        if hasattr(self, "_executor"):
            logger.debug("Shutting down ThreadPoolExecutor during exit.")
            try:
                self._executor.shutdown(wait=True)
                logger.debug("ThreadPoolExecutor shut down during exit.")
            except Exception as e:
                logger.error(f"Error shutting down ThreadPoolExecutor during exit: {e}")

        logger.debug("PipelineExecutor._synchronous_cleanup_on_exit() finished.")

    def close(self) -> None:
        """Close the executor and clean up resources, including provider cleanup."""
        if PluginBase.is_shutting_down():
            logger.debug(
                "PluginBase is already shutting down, skipping provider cleanup in Executor.close."
            )
        elif not PipelineExecutor._is_shutting_down:
            logger.debug(
                "PipelineExecutor.close() called, attempting async provider cleanup."
            )

            original_event_loop_policy_loop = None
            # It's okay if no loop is set on the policy initially – suppress the
            # RuntimeError that is raised in that case instead of using an
            # explicit try/except/pass construct.
            with contextlib.suppress(RuntimeError):
                original_event_loop_policy_loop = (
                    asyncio.get_event_loop_policy().get_event_loop()
                )

            loop_to_use = None
            we_created_loop = False
            try:
                loop_to_use = asyncio.get_running_loop()
                logger.debug("Using existing running loop for provider cleanup.")
            except RuntimeError:  # No running loop
                logger.debug(
                    "No running loop; creating new temporary loop for provider cleanup."
                )
                loop_to_use = asyncio.new_event_loop()
                asyncio.set_event_loop(
                    loop_to_use
                )  # Set as current loop for this thread
                we_created_loop = True

            try:
                if loop_to_use:
                    logger.debug(
                        f"Calling run_until_complete for provider cleanup on loop {id(loop_to_use)}"
                    )
                    # Create the coroutine first to ensure proper cleanup if exception occurs
                    cleanup_coro = PluginBase.cleanup_all_providers()
                    try:
                        loop_to_use.run_until_complete(cleanup_coro)
                        logger.debug("Finished async provider cleanup call.")
                    except Exception:
                        # If run_until_complete fails, we need to close the coroutine
                        cleanup_coro.close()
                        raise
                else:
                    logger.error(
                        "Logic error: loop_to_use was not set for provider cleanup."
                    )  # Should not happen
            except Exception as e:
                # Log error without including the exception message to avoid pytest warnings
                logger.error(
                    f"Error during async provider cleanup execution: {type(e).__name__}",
                    exc_info=False,
                )
            finally:
                if we_created_loop and loop_to_use:
                    logger.debug(
                        f"Closing temporary loop {id(loop_to_use)} and restoring original event loop policy."
                    )
                    asyncio.set_event_loop(
                        original_event_loop_policy_loop
                    )  # Restore old policy's loop (or None)
                    if not loop_to_use.is_closed():
                        loop_to_use.close()
                        logger.debug(f"Temporary loop {id(loop_to_use)} closed.")
        else:
            logger.debug(
                "Executor close called during its own shutdown, or PluginBase already shut down, skipping provider cleanup."
            )

        # --- Cancel Pending Pipeline Tasks ---
        cancelled_tasks: List[asyncio.Task[None]] = []
        # Ensure self._tasks exists and is iterable
        if hasattr(self, "_tasks") and self._tasks:
            for task in self._tasks:
                if task and not task.done():  # Check if task is not None
                    task.cancel()
                    cancelled_tasks.append(task)
            if cancelled_tasks:
                logger.debug(
                    f"Cancelled {len(cancelled_tasks)} pending pipeline tasks."
                )
            self._tasks.clear()
        else:
            logger.debug("No pending pipeline tasks found or _tasks attribute missing.")

        # --- Shutdown Thread Pool Executor ---
        if hasattr(self, "_executor"):
            logger.debug("Shutting down ThreadPoolExecutor.")
            try:
                self._executor.shutdown(wait=True)
                logger.debug("ThreadPoolExecutor shut down.")
            except Exception as e:
                logger.error(f"Error shutting down ThreadPoolExecutor: {e}")
        else:
            logger.debug("ThreadPoolExecutor not found or already shut down.")

        logger.debug("Executor cleanup finished.")

        # Remove this instance from tracking
        with PipelineExecutor._cleanup_lock:
            PipelineExecutor._instances.discard(self)

    def execute(
        self,
        pipeline: PipelineDefinition,
        params: Dict[str, str],
        quiet: bool = False,
        verbose: bool = False,
    ) -> Tuple[bool, str]:
        """Execute a pipeline synchronously."""

        def run_async() -> Tuple[bool, str]:
            self._loop = get_event_loop()
            try:
                logger.debug("Starting pipeline execution in run_async")
                assert self._loop is not None  # Type guard for mypy
                self._loop.run_until_complete(
                    self._execute_async(pipeline, params, quiet, verbose)
                )
                logger.debug("Pipeline execution completed successfully")
                return True, ""
            except Exception as e:
                logger.debug(
                    f"Pipeline execution failed in run_async: {type(e).__name__}: {str(e)}"
                )
                return False, f"{type(e).__name__}: {str(e)}"
            finally:
                pass

        try:
            logger.debug("Starting pipeline execution in execute")
            if PipelineExecutor._is_shutting_down:
                return False, "Pipeline executor is shutting down"

            success, error = self._executor.submit(run_async).result(
                timeout=None
            )  # No timeout
            if not success:
                logger.debug(f"Pipeline execution failed in execute: {error}")
                return False, error
            return True, ""
        except Exception as e:
            logger.debug(
                f"Pipeline execution failed in execute: {type(e).__name__}: {str(e)}"
            )
            return False, f"{type(e).__name__}: {str(e)}"
        finally:
            # Don't close the loop here, let cleanup handle it
            pass

    async def _execute_async(
        self,
        pipeline: PipelineDefinition,
        params: Dict[str, str],
        quiet: bool,
        verbose: bool,
    ) -> None:
        """Async implementation of pipeline execution."""
        logger.debug("Getting services from container")
        if PipelineExecutor._is_shutting_down:
            raise RuntimeError("Pipeline executor is shutting down")

        orchestrator = self.container.get_orchestrator()
        task_manager = self.container.get_task_manager()
        artifact_manager = self.container.get_artifact_manager()

        # Configure AI provider
        provider_id = params.pop("provider", None)
        model = params.pop("model", None)

        try:
            provider = self.service_registry.get_chat_provider(provider_id)
            if model and model not in provider.supported_models:
                raise ValueError(
                    f"Model '{model}' not supported by provider '{provider_id}'"
                )
        except Exception as e:
            logger.warning(f"Error configuring provider: {e}. Using defaults.")
            provider = None

        logger.debug("Creating task")
        task_id = task_manager.create_task(pipeline.id, params)
        logger.debug(f"Created task with ID: {task_id}")

        # Create context with task ID, artifact manager, and provider
        logger.debug("Creating context")
        # Create execution context
        context = create_execution_context(
            task_id=task_id,
            container=self.container,
        )

        # Add parameters to context
        logger.debug(f"Adding parameters to context: {params}")
        for key, value in params.items():
            context[key] = value
            logger.debug(f"Added parameter {key}={value} to context")

        # Add system variables to context for template substitution
        context["task_id"] = task_id

        # Add provider to context if available
        if provider:
            context.set_provider(provider, model)

        if verbose:
            console.print(f"\nTask ID: {task_id}")
            console.print(
                f"Artifacts directory: {artifact_manager.get_task_dir(task_id)}"
            )

        if not quiet:
            console.print("\n[bold]Running Pipeline:[/bold]")
            orchestrator.set_progress_callback(print_step_progress)

        # Let exceptions propagate up
        logger.debug("Running pipeline")
        try:
            # Create and track the pipeline task
            # Extract PipelineContext from ExecutionContext
            # Handle both ExecutionContext and PipelineContext
            if hasattr(context, "_pipeline_context") and context._pipeline_context is not None:
                # This is an ExecutionContext wrapping a PipelineContext
                pipeline_context = context._pipeline_context
            elif hasattr(context, "get_pipeline_context"):
                # This has a method to get the pipeline context
                pipeline_context = context.get_pipeline_context()
            else:
                # Assume context is already a PipelineContext
                from src.core.context import PipelineContext as PC

                if not isinstance(context, PC):
                    raise RuntimeError(
                        f"Expected context to be a PipelineContext, ExecutionContext, or have get_pipeline_context() method, "
                        f"but got {type(context).__name__}. This indicates a context creation issue in the pipeline setup."
                    )
                pipeline_context = context
            task = asyncio.create_task(
                orchestrator.run_pipeline(pipeline.id, pipeline_context)
            )
            self._tasks.add(task)

            try:
                await task
            except asyncio.CancelledError:
                logger.warning("Pipeline execution cancelled")
                raise
            except PipelineSuspendedException as e:
                # Check if this is an interactive agent suspension
                if await self._is_interactive_agent_suspension(e):
                    # Handle interactive agent session inline
                    # Extract PipelineContext from ExecutionContext
                    # Handle both ExecutionContext and PipelineContext during suspension
                    if hasattr(context, "_pipeline_context") and context._pipeline_context is not None:
                        # This is an ExecutionContext wrapping a PipelineContext
                        pipeline_context = context._pipeline_context
                    elif hasattr(context, "get_pipeline_context"):
                        # This has a method to get the pipeline context
                        pipeline_context = context.get_pipeline_context()
                    else:
                        # Assume context is already a PipelineContext
                        from src.core.context import PipelineContext as PC

                        if not isinstance(context, PC):
                            raise RuntimeError(
                                f"Expected context to be a PipelineContext, ExecutionContext, or have get_pipeline_context() method during pipeline suspension, "
                                f"but got {type(context).__name__}. This indicates a context creation issue in the pipeline setup."
                            )
                        pipeline_context = context
                    resume_data = await self._handle_interactive_agent(
                        e, task_id, pipeline_context
                    )
                    if resume_data:
                        # Resume the pipeline with the collected data
                        # Load the checkpoint first
                        checkpoint = await self.container.get_checkpoint_manager().load_checkpoint(
                            task_id, e.checkpoint_id
                        )
                        if checkpoint:
                            await orchestrator.resume_from_checkpoint(
                                checkpoint, resume_data
                            )
                        logger.info("Pipeline resumed after interactive agent session")
                        return  # Pipeline completed successfully
                    # User cancelled
                    raise RuntimeError("Pipeline cancelled by user") from None
                # Non-agent suspension - show resume instructions
                logger.info(f"Pipeline suspended: {str(e)}")
                if not quiet:
                    console.print(f"\n⏸️  Pipeline suspended: {str(e)}")
                    console.print(f"Checkpoint ID: {e.checkpoint_id}")
                    console.print("\nTo resume, run:")
                    console.print(f"  praxis pipeline resume {task_id}")
                raise  # Re-raise to be caught by outer handler
            finally:
                self._tasks.discard(task)
            logger.debug("Pipeline run completed")
        except Exception:
            raise

    async def _is_interactive_agent_suspension(
        self, suspension: PipelineSuspendedException
    ) -> bool:
        """Check if suspension is for an interactive agent session."""
        # For now, check if any suspended step contains "agent" in the name
        # In a full implementation, we'd load the checkpoint to check the suspend_info
        for step_name in suspension.suspended_steps:
            if "agent" in step_name.lower() or "collect" in step_name.lower():
                return True
        return False

    async def _handle_interactive_agent(
        self,
        suspension: PipelineSuspendedException,
        task_id: str,
        context: PipelineContext,
    ) -> Optional[Dict[str, Any]]:
        """Handle interactive agent session within the pipeline CLI."""
        from pathlib import Path

        from rich.panel import Panel

        from src.services.agent_service import AgentService

        # For now, let's hardcode the values we know from the checkpoint
        # In production, we'd properly load and parse the checkpoint
        agent_step_name = "collect_data"
        session_id = None  # We'll find it from the artifact directory
        agent_name = "PII QA Agent"

        # Try to find the session ID from the agent sessions directory
        import json

        sessions_dir = Path("artifacts/agent_sessions")
        if sessions_dir.exists():
            # Find the most recent session file
            session_files = sorted(
                sessions_dir.glob("*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if session_files:
                with session_files[0].open() as f:
                    session_data = json.load(f)
                    if session_data.get("task_id") == task_id:
                        session_id = session_data.get("session_id")

        if not session_id:
            logger.error("Could not find agent session ID")
            return None

        # Display interactive session info
        console.print("\n" + "─" * 80)
        welcome_text = f"""
[bold]Pipeline Interactive Agent Session[/bold]

Agent: [cyan]{agent_name}[/cyan]
Session: [cyan]{session_id}[/cyan]
Step: [cyan]{agent_step_name}[/cyan]

Chat with the agent to complete the required task.
Type [cyan]/cancel[/cyan] to cancel the pipeline.
        """
        console.print(Panel(welcome_text.strip(), title=f"🤖 {agent_name}"))

        # Initialize agent service
        agent_config_name = self._resolve_agent_config_name(agent_name)
        agent_service = AgentService(
            agent_name=agent_config_name,
            agents_base_path=Path("agent_configs"),
            history_storage="memory",
            enable_mlflow=False,
        )

        try:
            # Conversation loop
            while True:
                try:
                    logger.debug("Waiting for user input...")
                    console.print("\n[bold blue]You[/bold blue]: ", end="")
                    user_input = input()  # Use standard input instead of Rich Prompt
                    logger.debug(f"Got user input: {user_input}")

                    if not user_input.strip():
                        continue

                    if user_input.lower() == "/cancel":
                        console.print("\n[yellow]Cancelling pipeline...[/yellow]")
                        return None

                    # Send message to agent
                    console.print("\n[bold green]Assistant[/bold green]: ", end="")

                    # Run conversation
                    response_data = await agent_service.run_conversation(
                        session_id=session_id,
                        user_message=user_input,
                        stream=False,
                    )

                    # Display response
                    if isinstance(response_data, dict):
                        response_text = response_data.get("content", str(response_data))
                        metadata = response_data.get("metadata", {})
                    else:
                        response_text = str(response_data)
                        metadata = {}

                    console.print(response_text)

                    # Check if agent signaled completion
                    if metadata.get("pipeline_resume_requested"):
                        console.print(
                            "\n[green]✓ Agent completed task. Resuming pipeline...[/green]"
                        )

                        # Format resume data
                        resume_data = {
                            agent_step_name: {
                                "message": user_input,
                                "complete": True,
                                "collected_data": metadata.get("collected_data", {}),
                            }
                        }
                        return resume_data

                except EOFError as e:
                    logger.error(f"EOFError in prompt: {e}")
                    console.print(
                        "\n[yellow]Session ended. Cancelling pipeline...[/yellow]"
                    )
                    return None
                except KeyboardInterrupt as e:
                    logger.error(f"KeyboardInterrupt in prompt: {e}")
                    console.print(
                        "\n[yellow]Interrupted. Type /cancel to exit or continue chatting.[/yellow]"
                    )
                    continue
                except Exception as e:
                    logger.error(f"Unexpected error in prompt: {type(e).__name__}: {e}")
                    console.print(f"\n[red]Input error: {e}[/red]")
                    return None

        except Exception as e:
            logger.error(f"Error in agent session: {e}", exc_info=True)
            console.print(f"\n[red]Error: {e}[/red]")
            return None
        finally:
            with contextlib.suppress(Exception):
                await agent_service.cleanup()

    def _resolve_agent_config_name(self, agent_name: str) -> str:
        """Resolve agent name to config directory."""
        name_lower = agent_name.lower()
        return name_lower.replace(" ", "-")


def _has_interactive_agent_steps(pipeline: PipelineDefinition) -> bool:
    """Check if pipeline has interactive agent steps."""
    for step in pipeline.steps:
        if step.plugin == "agent":
            # Check if mode is interactive
            config = step.config or {}
            if config.get("mode") == "interactive":
                return True
    return False


async def _run_interactive_pipeline(
    container: DependencyContainer, pipeline: PipelineDefinition, params: Dict[str, str]
) -> None:
    """Run pipeline with interactive executor."""
    from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor

    executor = InteractivePipelineExecutor(container)
    success, error = await executor.execute(pipeline, params)

    if not success:
        console.print(f"\n[red]Error:[/red] {error}")
        raise typer.Exit(1)

    console.print("\n[green]Pipeline completed successfully![/green]")


def print_step_progress(_pipeline_id: str, progress: StepProgress) -> None:
    """Print step progress in a user-friendly format."""

    # Handle final pipeline summary event
    if progress.step_name == "pipeline_summary":
        if progress.status == StepStatus.COMPLETED:
            # Print artifact details if available
            if progress.artifact_dir_path:
                console.print(
                    f"\n[bold blue]Artifact directory:[/bold blue] {progress.artifact_dir_path}"
                )
            if (
                progress.artifact_list is not None
            ):  # Check for None to distinguish from empty list
                if progress.artifact_list:
                    console.print(
                        f"[bold blue]Generated artifacts ({len(progress.artifact_list)}):[/bold blue]"
                    )
                    for filename in progress.artifact_list:
                        console.print(f"  - {filename}")
                else:
                    console.print("[bold blue]Generated artifacts:[/bold blue] None")
            # The final "Pipeline completed successfully!" is printed outside this callback
        # Do not print anything else for the summary event (no step progress needed)
        return

    status_colors = {
        "pending": "grey",
        "running": "yellow",
        "completed": "green",
        "failed": "red",
        "summary": "blue",
    }

    # Check if this is a nested step (contains →)
    is_nested = " → " in progress.step_name
    indent = "  " if is_nested else ""

    # Show step count and status (only for non-nested steps)
    if (
        not is_nested
        and progress.step_number is not None
        and progress.total_steps is not None
    ):
        console.print(f"[{progress.step_number}/{progress.total_steps}] ", end="")
    elif is_nested:
        console.print(indent, end="")

    # Show spinner/status icon
    icon = {"running": "⚡", "completed": "✓", "failed": "✗", "pending": "•"}.get(
        progress.status, "•"
    )

    # For nested steps, use a smaller icon
    if is_nested:
        icon = {"running": "→", "completed": "✓", "failed": "✗", "pending": "•"}.get(
            progress.status, "•"
        )

    # Print step name and status
    console.print(f"{icon} {progress.step_name}: ", end="")
    console.print(
        f"[{status_colors.get(progress.status, 'white')}]{progress.status.upper()}[/]",
        end="",
    )

    # Show duration for completed/failed steps
    if (
        progress.status in ["completed", "failed"]
        and progress.start_time
        and progress.end_time
    ):
        duration = progress.end_time - progress.start_time
        console.print(f" ({duration:.2f}s)")
    else:
        console.print()

    if progress.error:
        console.print(f"{indent}  [red]Error:[/red] {progress.error}")
        if progress.status != "failed":
            console.print(
                f"{indent}  This error is non-critical, continuing with pipeline..."
            )


@app.command(name="list")
def list_pipelines(
    format: str = typer.Option(
        "text",
        "--format",
        "-f",
        help="Output format: 'text' for human-readable table, 'json' for machine-readable output",
    ),
) -> None:
    """List all available pipelines with their descriptions and parameters.

    Examples:

    Show table format:
        $ praxis pipeline list

    Get JSON format:
        $ praxis pipeline list --format json"""
    if format not in ["text", "json"]:
        console.print("[red]Error: Format must be either 'text' or 'json'[/red]")
        raise typer.Exit(1) from None

    container = DependencyContainer()
    registry = container.get_pipeline_registry()
    pipelines = registry.get_all()

    if format == "json":
        output = {
            name: pipeline.to_dict() for name, pipeline in sorted(pipelines.items())
        }
        console.print(json.dumps(output, indent=2))
    else:
        table = Table(show_header=True, title="Available Pipelines")
        table.add_column("Name", style="green", no_wrap=True)
        table.add_column("Description", style="blue")
        table.add_column("Required Parameters", style="yellow")

        # Sort pipelines by name
        # Sort pipelines by name
        for name, pipeline in sorted(pipelines.items()):
            required_params = [p.name for p in pipeline.params if p.required]
            param_list = ", ".join(required_params) if required_params else "None"
            table.add_row(name, pipeline.description or "No description", param_list)

        console.print(table)
        console.print(
            "\nTip: Use 'praxis pipeline show <name>' for detailed information about a specific pipeline"
        )


@app.command(name="show")
def show_pipeline(
    pipeline_name: str = typer.Argument(
        ..., help="Name of the pipeline to show details for"
    ),
    format: str = typer.Option(
        "text",
        "--format",
        "-f",
        help="Output format: 'text' for human-readable output, 'json' for machine-readable output",
    ),
) -> None:
    """Show detailed information about a pipeline, including all parameters and execution steps.

    Examples:

    Show pipeline details:
        $ praxis pipeline show youtube_analysis

    Get JSON format:
        $ praxis pipeline show web_scrape --format json"""
    if format not in ["text", "json"]:
        console.print("[red]Error: Format must be either 'text' or 'json'[/red]")
        raise typer.Exit(1) from None

    container = DependencyContainer()
    registry = container.get_pipeline_registry()
    pipelines = registry.get_all()

    if pipeline_name not in pipelines:
        console.print(f"[red]Error: Pipeline '{pipeline_name}' not found[/red]")
        available = "\n  - " + "\n  - ".join(pipelines.keys())
        console.print(f"\nAvailable pipelines:{available}")
        raise typer.Exit(1) from None

    pipeline = pipelines[pipeline_name]

    if format == "json":
        console.print(json.dumps(pipeline.to_dict(), indent=2))
    else:
        console.print(f"\n[bold]{pipeline.name}[/bold]")
        if pipeline.description:
            console.print(f"\n{pipeline.description}")

        if pipeline.params:
            console.print("\n[bold]Parameters:[/bold]")
            param_table = Table(show_header=True)
            param_table.add_column("Name", style="green", no_wrap=True)
            param_table.add_column("Type", style="blue", no_wrap=True)
            param_table.add_column("Required", style="yellow", no_wrap=True)
            param_table.add_column("Description")
            param_table.add_column("Default", style="dim")

            for param in pipeline.params:
                param_table.add_row(
                    param.name,
                    param.type,
                    "Yes" if param.required else "No",
                    param.description or "",
                    str(param.default)
                    if hasattr(param, "default") and param.default is not None
                    else "",
                )
            console.print(param_table)

        console.print("\n[bold]Execution Steps:[/bold]")
        step_table = Table(show_header=True)
        step_table.add_column("#", style="dim")
        step_table.add_column("Name", style="green")
        step_table.add_column("Plugin", style="blue")
        step_table.add_column("Dependencies", style="yellow")

        for i, step in enumerate(pipeline.steps, 1):
            deps = (
                ", ".join(str(dep) for dep in step.depends_on)
                if step.depends_on
                else "None"
            )
            step_table.add_row(str(i), step.name, step.plugin, deps)
        console.print(step_table)

        console.print(
            "\nTip: Run this pipeline with 'praxis pipeline run " + pipeline_name + "'"
        )


def get_pipeline(
    container: DependencyContainer, pipeline_name: str
) -> Tuple[Optional[PipelineDefinition], Optional[str]]:
    """Get pipeline definition by name."""
    try:
        logger.debug(f"Getting pipeline registry for pipeline: {pipeline_name}")
        registry = container.get_pipeline_registry()
        logger.debug(
            f"Registry contains {len(registry.get_all())} pipelines: {list(registry.get_all().keys())}"
        )

        pipeline = registry.get(pipeline_name)
        if not pipeline:
            logger.debug(f"Pipeline '{pipeline_name}' not found in registry")
            return None, f"Pipeline '{pipeline_name}' not found"

        logger.debug(f"Successfully retrieved pipeline: {pipeline_name}")
        return pipeline, None
    except Exception as e:
        logger.exception(f"Error getting pipeline: {e}")
        return None, str(e)


@dataclass(frozen=True)
class RunConfig:
    """Configuration for pipeline execution."""

    pipeline_name: str
    parameters: Dict[str, str]
    interactive: bool
    dry_run: bool
    quiet: bool
    verbose: bool


def parse_parameters(params: List[str]) -> Tuple[Dict[str, str], str]:
    """Parse parameter strings into dictionary.

    Supports @ syntax for loading file contents:
    - dialogue=@dialogue.json
    - prompt=@prompt.txt
    """
    if not params:
        return {}, ""

    result: Dict[str, str] = {}
    for p in params:
        try:
            key, value = p.split("=", 1)
            # Strip quotes but preserve @ prefix for file loading
            cleaned_value = value.strip("\"'")
            result[key] = cleaned_value
        except ValueError:
            return (
                {},
                f"Invalid parameter format: {p}\nParameters must be in format: name=value",
            )

    return result, ""


async def process_file_parameters(
    params: Union[Dict[str, str], PipelineParameters],
    file_loader: Optional[FileLoaderProtocol] = None,
) -> Union[Dict[str, str], PipelineParameters]:
    """Process parameters with @ syntax to load file contents.

    Parameters starting with @ will have their file contents loaded.
    Examples:
        dialogue=@dialogue.json -> loads dialogue.json contents
        prompt=@prompt.txt -> loads prompt.txt contents

    Args:
        params: Parameter dictionary or PipelineParameters
        file_loader: Optional file loader (defaults to DefaultFileLoader)

    Returns:
        Same type as input with file contents loaded
    """
    from src.core.file_loader import DefaultFileLoader

    # Handle both dict and PipelineParameters
    if isinstance(params, PipelineParameters):
        # Type guard ensures params is PipelineParameters here
        loader = file_loader or params.file_loader or DefaultFileLoader()
        items = params.items()
    else:
        loader = file_loader or DefaultFileLoader()
        items = params.items()

    processed = {}

    for key, value in items:
        if value.startswith("@"):
            file_path = value[1:]  # Remove @ prefix
            try:
                file_path_obj = Path(file_path)

                # Load file contents using abstraction
                content = loader.load_file(file_path_obj)

                # For dialogue parameter, validate it's valid JSON array
                if key == "dialogue":
                    try:
                        json.loads(content)  # Validate JSON
                    except json.JSONDecodeError as e:
                        raise ValueError(
                            f"Invalid JSON in dialogue file {file_path}: {e}"
                        ) from e

                processed[key] = content
                logger.debug(f"Loaded parameter '{key}' from file: {file_path}")

                # Mark as file parameter if using PipelineParameters
                if isinstance(params, PipelineParameters):
                    # Type guard: params is PipelineParameters here
                    params.mark_as_file_parameter(key)

            except FileNotFoundError as e:
                raise ValueError(
                    f"File not found for parameter '{key}': {file_path}"
                ) from e
            except Exception as e:
                raise ValueError(
                    f"Failed to load file for parameter '{key}': {e}"
                ) from e
        else:
            processed[key] = value

    # Return same type as input
    if isinstance(params, PipelineParameters):
        result = params.copy()
        result.values = processed
        return result
    return processed


def process_file_parameters_sync(
    params: Union[Dict[str, str], PipelineParameters],
    file_loader: Optional[FileLoaderProtocol] = None,
) -> Union[Dict[str, str], PipelineParameters]:
    """Synchronous wrapper for process_file_parameters.

    This is needed because the pipeline run command is synchronous.

    Args:
        params: Parameter dictionary or PipelineParameters
        file_loader: Optional file loader (defaults to DefaultFileLoader)

    Returns:
        Same type as input with file contents loaded
    """

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(process_file_parameters(params, file_loader))
    finally:
        loop.close()


def validate_parameters(pipeline: PipelineDefinition, params: Dict[str, str]) -> str:
    """Validate parameters against pipeline definition."""
    missing: List[str] = []
    for p in pipeline.params:
        if p.required and p.name not in params:
            missing.append(f"{p.name}: {p.description}")

    if missing:
        return (
            "Missing required parameters:\n  - "
            + "\n  - ".join(missing)
            + "\n\nUse --interactive for guided input"
        )
    return ""


def collect_interactive_params(pipeline: PipelineDefinition) -> Dict[str, str]:
    """Collect parameters interactively."""
    params: Dict[str, str] = {}
    for p in pipeline.params:
        default = getattr(p, "default", None)
        prompt = f"{p.name}"
        if p.description:
            prompt += f" ({p.description})"
        if default:
            prompt += f" [default: {default}]"
        if not p.required:
            prompt += " (optional)"

        # Add hint about @ syntax for certain parameter types
        if p.name in ("dialogue", "prompt", "text", "content"):
            prompt += " (use @file to load from file)"

        prompt += ": "

        # Use path completion only for transcript_path
        if p.name == "file_path":
            value = questionary.path(
                prompt,
                default=default or "",
            ).ask()
        else:
            value = questionary.text(
                prompt,
                default=default or "",
            ).ask()

        if value:
            params[p.name] = value

    # Process @ syntax after collection
    if params:
        try:
            result = process_file_parameters_sync(params)
            # Convert back to dict if needed
            params = result if isinstance(result, dict) else result.to_dict()
        except ValueError as e:
            console.print(f"[red]Error processing file parameters:[/red] {str(e)}")
            raise typer.Exit(1) from None

    return params


def show_execution_plan(pipeline: PipelineDefinition, params: Dict[str, str]) -> None:
    """Display execution plan for dry run."""
    console.print("\n[bold]Execution Plan:[/bold]")
    console.print(f"Pipeline: {pipeline.name}")
    console.print(f"Description: {pipeline.description}")

    console.print("\n[bold]Parameters:[/bold]")
    for name, value in params.items():
        console.print(f"  {name} = {value}")

    console.print("\n[bold]Steps:[/bold]")
    for i, step in enumerate(pipeline.steps, 1):
        deps = (
            f" (depends on: {', '.join(str(dep) for dep in step.depends_on)})"
            if step.depends_on
            else ""
        )
        console.print(f"  {i}. {step.name}: {step.plugin}{deps}")


def get_available_pipelines() -> List[Tuple[str, str]]:
    """Get list of available pipelines with their descriptions."""
    pipelines_dir = Path(__file__).parent.parent / "pipelines"
    pipelines: List[Tuple[str, str]] = []

    for file in pipelines_dir.glob("*.yaml"):
        try:
            with file.open() as f:
                pipeline_def = yaml.safe_load(f)
                description = pipeline_def.get(
                    "description", "No description available"
                )
                pipelines.append((file.stem, description))
        except Exception as e:
            logger.warning(f"Failed to load pipeline {file}: {e}")

    return sorted(pipelines)


def select_pipeline(container: Optional[DependencyContainer] = None) -> Optional[str]:
    """Interactive pipeline selection using questionary."""
    # Use either the provided container or create a new one
    if container is None:
        container = DependencyContainer()

    logger.debug("Getting pipelines from registry for selection")
    registry = container.get_pipeline_registry()
    pipeline_dict = registry.get_all()

    if not pipeline_dict:
        # Fall back to reading from files if registry is empty
        logger.debug(
            "Registry is empty, falling back to reading pipeline files directly"
        )
        pipelines = get_available_pipelines()
    else:
        # Convert from registry dict to list of tuples (name, description)
        logger.debug(f"Using {len(pipeline_dict)} pipelines from registry")
        pipelines = [
            (p.id, p.description or "No description") for p in pipeline_dict.values()
        ]
        pipelines.sort()  # Sort by ID

    if not pipelines:
        logger.error("No pipelines found in registry or files")
        console.print("[red]No pipelines found[/red]")
        raise typer.Exit(1) from None

    choices: List[Dict[str, str]] = [
        {"name": f"{name} - {desc}", "value": name} for name, desc in pipelines
    ]

    result = questionary.select(
        "Select a pipeline to run:",
        choices=choices,
    ).ask()

    return result


def _collect_missing_params(
    pipeline: PipelineDefinition, provided_params: Dict[str, str]
) -> Dict[str, str]:
    """Collect missing parameters interactively while preserving existing ones."""
    params = provided_params.copy()

    for param in pipeline.params:
        if param.name not in params:
            # Only prompt for required params or if user wants to provide optional ones
            default = getattr(param, "default", None)
            prompt = f"{param.name}"
            if param.description:
                prompt += f" ({param.description})"
            if default:
                prompt += f" [default: {default}]"

            # Add hint about @ syntax for certain parameter types
            if param.name in ("dialogue", "prompt", "text", "content"):
                prompt += " (use @file to load from file)"

            prompt += ": "

            if param.required:
                # For required parameters, prompt directly
                if param.type == "boolean":
                    value = questionary.confirm(
                        prompt, default=default if default is not None else False
                    ).ask()
                elif param.name == "file_path":
                    value = questionary.path(prompt, default=default or "").ask()
                else:
                    value = questionary.text(prompt, default=default or "").ask()

                if value is not None:  # Allow False for boolean values
                    params[param.name] = (
                        str(value) if isinstance(value, bool) else value
                    )
            else:
                # For optional parameters, ask if they want to provide it first
                provide_param = questionary.confirm(
                    f"Would you like to provide optional parameter '{param.name}'?"
                ).ask()
                if provide_param:
                    if param.type == "boolean":
                        value = questionary.confirm(
                            prompt, default=default if default is not None else False
                        ).ask()
                    elif param.name == "file_path":
                        value = questionary.path(prompt, default=default or "").ask()
                    else:
                        value = questionary.text(prompt, default=default or "").ask()

                    if value is not None:  # Allow False for boolean values
                        params[param.name] = (
                            str(value) if isinstance(value, bool) else value
                        )

    # Process @ syntax after collection
    if params:
        try:
            result = process_file_parameters_sync(params)
            # Convert back to dict if needed
            params = result if isinstance(result, dict) else result.to_dict()
        except ValueError as e:
            console.print(f"[red]Error processing file parameters:[/red] {str(e)}")
            raise typer.Exit(1) from None

    return params


@app.command(name="run")
def run_pipeline(
    pipeline_name: Optional[str] = typer.Argument(
        None,
        help="Name of the pipeline to run. If not provided, shows an interactive selection menu.",
    ),
    param: Optional[List[str]] = typer.Option(
        None,
        "--param",
        "-p",
        help="Set a parameter value (format: name=value). Use @file to load from file. Examples: --param url=https://example.com --param dialogue=@dialogue.json",
    ),
    interactive: bool = typer.Option(
        True,
        "--interactive/--no-interactive",
        "-i",
        help="Enter parameters interactively, even when pipeline name is provided",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Show execution plan without running the pipeline"
    ),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress progress output"),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Show detailed execution information and enable debug logging",
    ),
    debug: bool = typer.Option(
        False, "--debug", help="Enable debug logging (same as -v)"
    ),
) -> None:
    """Run a pipeline with the specified parameters."""
    # Configure logging based on debug or verbose flag (they are now equivalent)
    setup_logging(debug or verbose)

    try:
        container = DependencyContainer()
    except Exception as e:
        print_error_with_traceback(e, "Error")
        raise typer.Exit(1) from None

    # If no pipeline name, use selection menu and force interactive mode
    if not pipeline_name:
        pipeline_name = select_pipeline(container)
        if not pipeline_name:
            console.print("[red]Error: No pipeline selected[/red]")
            raise typer.Exit(1) from None
        interactive = True

    # Get pipeline definition
    pipeline, error = get_pipeline(container, pipeline_name)
    if error or pipeline is None:
        console.print(f"[red]Error:[/red] {error or 'Pipeline not found'}")
        raise typer.Exit(1) from None

    # Parse parameters if provided via command line
    params: Dict[str, str] = {}
    if param:
        params, error = parse_parameters(param)
        if error:
            console.print(f"[red]Error:[/red] {error}")
            raise typer.Exit(1) from None

        # Process @ syntax for file loading
        try:
            result = process_file_parameters_sync(params)
            # Convert back to dict if needed
            params = result if isinstance(result, dict) else result.to_dict()
        except ValueError as e:
            console.print(f"[red]Error:[/red] {str(e)}")
            raise typer.Exit(1) from None

    # Validate parameters
    error = validate_parameters(pipeline, params)
    if error:
        if interactive:
            # Add null check for pipeline
            if pipeline:
                console.print(f"\nEnter parameters for {pipeline.name}")
                if pipeline.description:
                    console.print(f"Description: {pipeline.description}\n")
                # Use new _collect_missing_params function while preserving existing params
                params = _collect_missing_params(pipeline, params)
            else:
                console.print("[red]Error:[/red] Pipeline object is None")
                raise typer.Exit(1) from None
        else:
            console.print(f"[red]Error:[/red] {error}")
            raise typer.Exit(1) from None

    # Show execution plan for dry runs
    if dry_run:
        show_execution_plan(pipeline, params)
        return

    # Check if pipeline has interactive agent steps
    if _has_interactive_agent_steps(pipeline):
        # Use interactive executor for beautiful agent experience
        asyncio.run(_run_interactive_pipeline(container, pipeline, params))
    else:
        # Create standard executor and run pipeline
        executor = PipelineExecutor(container)
        try:
            success, error = executor.execute(pipeline, params, quiet, verbose)
            if not success:
                console.print(f"[red]Error:[/red] {error}")
                raise typer.Exit(1) from None
            if not quiet:
                console.print("\n[green]Pipeline completed successfully![/green]")
        except Exception as e:
            print_error_with_traceback(e, "Error")
            raise typer.Exit(1) from None
        finally:
            executor.close()


async def execute_pipeline(
    pipeline_id: str, params: Dict[str, Any], quiet: bool = False
) -> int:
    """Execute a pipeline with the given parameters."""
    try:
        container = DependencyContainer()
        orchestrator = container.get_orchestrator()
        task_manager = container.get_task_manager()

        # Get pipeline
        pipeline = orchestrator.get_pipeline(pipeline_id)
        if not pipeline:
            print(f"Error: Pipeline '{pipeline_id}' not found")
            return 1

        # Create task and context
        task_id = task_manager.create_task(pipeline.id, params)
        # Create execution context
        context = create_execution_context(
            task_id=task_id,
            container=container,
        )
        # Add parameters to context
        logger.debug(f"Adding parameters to context: {params}")
        for key, value in params.items():
            context[key] = value
            logger.debug(f"Added parameter {key}={value} to context")

        if not quiet:
            print("\nRunning Pipeline:")

        # Run pipeline
        # Extract PipelineContext from ExecutionContext
        if hasattr(context, "get_pipeline_context"):
            pipeline_context = context.get_pipeline_context()
        else:
            # context is already a PipelineContext
            from src.core.context import PipelineContext as PC

            assert isinstance(context, PC)
            pipeline_context = context
        await orchestrator.run_pipeline(pipeline.id, pipeline_context)

        if not quiet:
            print("\nPipeline completed successfully!")

        return 0
    except Exception as e:
        print(f"Error: {type(e).__name__}: {str(e)}")
        return 1


@app.command(name="history")
def list_task_history() -> None:
    """List all tasks from the task history."""
    try:
        container = DependencyContainer()
        task_manager = container.get_task_manager()

        tasks = task_manager.get_task_history()
        if not tasks:
            console.print("[yellow]No tasks found in history[/yellow]")
            return

        # Print header
        console.print(f"\nTasks ({len(tasks)} total)")
        console.print("=" * 14)
        console.print()

        # Print each task
        for task in tasks:
            # Format parameters
            params = task["params"]
            if params:
                param_strs = [f'{k}="{v}"' for k, v in params.items()]
                param_display = ", ".join(param_strs)
            else:
                param_display = "none"

            # Print task info
            console.print(f"● Task {task['id']} ({task['pipeline_id']})")
            console.print(f"  └─ Created: {task['created_at']}")
            console.print(f"  └─ Params: {param_display}")
            console.print()

    except ValueError as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from None
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from None


def select_task(task_manager: "TaskManager") -> Optional[str]:
    """Interactive task selection using questionary."""
    tasks = task_manager.get_task_history()
    if not tasks:
        console.print("[yellow]No tasks found in history[/yellow]")
        return None

    choices: List[Dict[str, str]] = []
    for task in tasks:
        # Format parameters for display
        params = task["params"]
        if params:
            param_strs = [f'{k}="{v}"' for k, v in params.items()]
            param_display = ", ".join(param_strs)
        else:
            param_display = "none"

        # Create choice display string
        display = (
            f"Task {task['id']} ({task['pipeline_id']}) - Created: {task['created_at']}"
        )
        if param_display != "none":
            display += f" - Params: {param_display}"

        choices.append(
            {
                "name": display,
                "value": task["task_id"],  # Store full task ID as value
            }
        )

    result = questionary.select(
        "Select a task to export:",
        choices=choices,
    ).ask()

    return result


@app.command(name="export")
def export_task(
    task_id: Optional[str] = typer.Argument(
        None,
        help="ID of the task to export. If not provided, shows an interactive selection menu.",
    ),
    destination: Optional[Path] = typer.Option(
        None,
        "--dest",
        "-d",
        help="Destination path for export. If not provided, will prompt for input.",
    ),
    compress: bool = typer.Option(
        False, "--zip", "-z", help="Create a zip archive instead of copying directory."
    ),
) -> None:
    """Export a task's artifact directory to a destination.

    If no task ID is provided, shows an interactive selection menu.
    If no destination is provided, prompts for path input.
    If compression is not specified, prompts for choice.

    Examples:
        Interactive mode:
            $ praxis pipeline export

        Export with task ID:
            $ praxis pipeline export abc123 --dest ./exports

        Export with compression:
            $ praxis pipeline export --zip
    """
    try:
        container = DependencyContainer()
        task_manager = container.get_task_manager()

        # If no task ID provided, use interactive selection
        if not task_id:
            task_id = select_task(task_manager)
            if not task_id:
                console.print("[yellow]No task selected[/yellow]")
                return  # Exit with success for user cancellation

        # At this point, task_id is guaranteed to be non-None
        assert task_id is not None

        # Get task details for confirmation
        task = task_manager.get_task_details(task_id)
        if not task:
            console.print(f"[red]Error: Task not found: {task_id}[/red]")
            raise typer.Exit(1) from None

        # Use the full task ID for export
        full_task_id = task.get("task_id")
        if not full_task_id:
            console.print("[red]Error: Task has no ID in details[/red]")
            raise typer.Exit(1) from None
        task_id = full_task_id
        # Type assertion for type checker
        assert task_id is not None

        # If no destination provided, prompt for it
        if not destination:
            destination_str = questionary.path(
                "Enter destination path:",
                default=str(Path.cwd() / f"task_{task['id']}"),
            ).ask()
            if not destination_str:
                console.print("\n[yellow]Export cancelled[/yellow]")
                return  # Exit with success for user cancellation
            destination = Path(destination_str)

        # If compression not specified, prompt for it
        if compress is False:  # Default value from the Option definition
            compress_response = questionary.select(
                "Create zip archive?",
                choices=[
                    {"name": "Yes - Create a zip archive", "value": True},
                    {"name": "No - Copy directory as is", "value": False},
                ],
            ).ask()
            if compress_response is None:  # User cancelled
                console.print("\n[yellow]Export cancelled[/yellow]")
                return  # Exit with success for user cancellation
            compress = compress_response

        # Show export plan
        console.print("\n[bold]Export Plan:[/bold]")
        console.print(f"Task: {task['id']} ({task['pipeline_id']})")
        console.print(f"Created: {task['created_at']}")
        if task["params"]:
            param_strs = [f'{k}="{v}"' for k, v in task["params"].items()]
            console.print(f"Params: {', '.join(param_strs)}")
        console.print(f"Destination: {destination}")
        console.print(f"Format: {'ZIP archive' if compress else 'Directory copy'}")

        # Perform export
        console.print("\nExporting task artifacts...")
        result_path = task_manager.export_task(task_id, destination, compress)

        console.print(f"\n[green]Successfully exported to: {result_path}[/green]")

    except ValueError as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from None
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from None


async def reconstruct_context(
    task_id: str, step_name: str, container: DependencyContainer
) -> Tuple[
    Optional[PipelineContext], Optional[PluginBase], Optional["StepConfig"], str
]:
    """
    Reconstruct the PipelineContext required to run a specific step from a past task.

    Args:
        task_id: The ID of the task to reconstruct from.
        step_name: The name of the step to reconstruct the context for.
        container: The dependency container.

    Returns:
        A tuple containing:
        - The reconstructed PipelineContext (or None on error).
        - The instantiated PluginBase for the step (or None on error).
        - The StepConfig for the step (or None on error).
        - An error message string (empty on success).
    """
    task_manager = container.get_task_manager()
    pipeline_registry = container.get_pipeline_registry()
    step_registry = container.get_step_registry()
    artifact_manager = container.get_artifact_manager()
    service_registry = container.get_service_registry()

    # 1. Get task details
    task_details = task_manager.get_task_details(task_id)
    if not task_details:
        return None, None, None, f"Task '{task_id}' not found."

    # 2. Get pipeline definition
    pipeline_id = task_details["pipeline_id"]
    pipeline = pipeline_registry.get(pipeline_id)
    if not pipeline:
        return None, None, None, f"Pipeline '{pipeline_id}' not found."

    # 3. Find the target step config
    target_step_config = next((s for s in pipeline.steps if s.name == step_name), None)
    if not target_step_config:
        return (
            None,
            None,
            None,
            f"Step '{step_name}' not found in pipeline '{pipeline_id}'.",
        )

    # 4. Get the plugin class
    plugin_name = target_step_config.plugin
    plugin_class = step_registry.get_plugin_class(plugin_name)
    if not plugin_class:
        return (
            None,
            None,
            None,
            f"Plugin '{plugin_name}' for step '{step_name}' not found.",
        )

    # Check if it's a modern plugin with an input model
    input_model = getattr(plugin_class, "input", None)
    if (
        not input_model
        or not isinstance(input_model, type)
        or not issubclass(input_model, BaseModel)
    ):
        return (
            None,
            None,
            None,
            f"Plugin '{plugin_name}' does not use the modern declarative input model required for rerun.",
        )

    # 5. Determine prerequisite artifacts
    prerequisite_artifacts: Dict[str, Dict[str, Any]] = {}
    if target_step_config.depends_on:
        if "step_progress" not in task_details:
            return (
                None,
                None,
                None,
                f"Task '{task_id}' has no step progress history, cannot determine prerequisite state.",
            )

        for dep_name in target_step_config.depends_on:
            dep_progress = task_details["step_progress"].get(dep_name)
            if not dep_progress or dep_progress.get("status") != "completed":
                return (
                    None,
                    None,
                    None,
                    f"Dependency step '{dep_name}' did not complete successfully in the original run.",
                )
            # Merge artifacts from this dependency
            # The 'artifacts' dict in step_progress maps artifact *names* to ArtifactInfo
            prerequisite_artifacts.update(dep_progress.get("artifacts", {}))

    # 6. Reconstruct Context
    # Create execution context
    context = create_execution_context(
        task_id=task_details["task_id"],
        container=container,
    )

    # Add original parameters
    original_params = task_details.get("params", {})
    for key, value in original_params.items():
        context[key] = value

    # Configure AI Provider
    provider_id = original_params.get("provider")  # Check if provider was specified
    language_model = original_params.get("language_model")  # Check specific model
    try:
        provider = service_registry.get_chat_provider(provider_id)
        context.set_provider(provider, language_model)
    except Exception as e:
        logger.warning(
            f"Could not set original provider '{provider_id}' for rerun: {e}. Using default."
        )
        # Attempt to set default provider
        try:
            default_provider = service_registry.get_chat_provider(None)
            context.set_provider(default_provider, language_model)
        except Exception as e_default:
            logger.error(f"Could not set default provider for rerun: {e_default}")
            # Proceed without a provider if default fails? Or error out? Let's error for now.
            return None, None, None, f"Failed to configure AI provider: {e_default}"

    # Load required inputs from artifacts
    # input_model is already defined above from getattr(plugin_class, "input", None)
    for field_name, field_info in input_model.model_fields.items():
        # Heuristic mapping: field_name -> artifact name
        # Add specific check for text/transcript common mismatch
        artifact_names_to_try = [field_name]
        if field_name == "text":
            artifact_names_to_try.append("transcript")

        found_artifact = False
        for artifact_name_to_try in artifact_names_to_try:
            if artifact_name_to_try not in prerequisite_artifacts:
                continue

            artifact_info = prerequisite_artifacts[artifact_name_to_try]
            artifact_path_str = artifact_info.get("path")
            if artifact_path_str:
                try:
                    # Attempt 1: Read using the path from history
                    try:
                        loaded_data = artifact_manager.read_artifact(
                            task_details["task_id"], artifact_path_str
                        )
                    except FileNotFoundError:
                        logger.warning(
                            f"Artifact not found at path from history: {artifact_path_str}. Trying default subdirs."
                        )
                        # Attempt 2: Try default subdirectories based on type
                        assumed_subdir = None
                        filename_only = Path(
                            artifact_path_str
                        ).name  # Define before try block
                        if artifact_path_str.endswith((".txt", ".md")):
                            assumed_subdir = "text"
                        elif artifact_path_str.endswith(".json"):
                            assumed_subdir = "json"

                        if assumed_subdir:
                            try:
                                # Pass filename only, let read_artifact use subdir
                                loaded_data = artifact_manager.read_artifact(
                                    task_details["task_id"],
                                    filename_only,
                                    subdir=assumed_subdir,
                                )
                            except FileNotFoundError:
                                logger.error(
                                    f"Artifact also not found in assumed subdir: {assumed_subdir}/{filename_only}"
                                )
                                # If both attempts fail, re-raise the initial FileNotFoundError
                                raise FileNotFoundError(
                                    f"Artifact file '{artifact_path_str}' (or equivalent in subdir) for input '{field_name}' not found."
                                ) from None
                            except Exception as e_subdir:
                                raise RuntimeError(
                                    f"Error loading artifact '{filename_only}' from subdir '{assumed_subdir}': {e_subdir}"
                                ) from e_subdir
                        else:
                            # If no assumed subdir, re-raise the original FileNotFoundError
                            raise FileNotFoundError(
                                f"Artifact file '{artifact_path_str}' for input '{field_name}' not found and no default subdir applicable."
                            ) from None

                    # Basic type check/coercion (can be expanded)
                    # Pydantic handles coercion later, but good to check basic types
                    # Simple check for now, Pydantic will do heavy lifting
                    # Add more complex checks if needed (e.g., List[Dict])

                    # Store the loaded data under the key the plugin *expects*
                    context[field_name] = loaded_data
                    found_artifact = True
                    logger.debug(
                        f"Loaded artifact '{artifact_path_str}' for context key '{field_name}'"
                    )
                    break  # Found artifact for this field, move to next field
                except FileNotFoundError as e:
                    # Error already logged, propagate specific message
                    return None, None, None, str(e)
                except Exception as e:
                    return (
                        None,
                        None,
                        None,
                        f"Error loading artifact '{artifact_path_str}' for input '{field_name}': {e}",
                    )

        if not found_artifact and field_info.is_required():
            # Check if the required field might be in the original params instead of artifacts
            if field_name in original_params:
                logger.debug(f"Using original parameter '{field_name}' for context.")
                # Context already updated with original params
            else:
                return (
                    None,
                    None,
                    None,
                    f"Required input '{field_name}' for step '{step_name}' could not be found in prerequisite artifacts or original parameters.",
                )

    # 7. Instantiate the plugin with its config from the step
    # The StepConfig dataclass doesn't have 'config'. We should fetch this from original params if needed,
    # or assume it's handled internally by the plugin based on context params.
    # Passing {} for now.
    plugin_config: Dict[str, Any] = {}
    try:
        # Pass necessary managers/clients if plugin constructor expects them
        # Modern plugins might take them via DependencyContainer later, but some might still expect them here.
        # This part might need refinement based on plugin patterns.
        plugin_instance = plugin_class(
            artifact_manager=artifact_manager,
            config=plugin_config,
            provider_manager=service_registry,  # Pass service registry if needed by constructor
        )
    except Exception as e:
        return None, None, None, f"Failed to instantiate plugin '{plugin_name}': {e}"

    # Return PipelineContext by extracting from ExecutionContext
    if hasattr(context, "get_pipeline_context"):
        pipeline_context = context.get_pipeline_context()
    else:
        # context is already a PipelineContext
        from src.core.context import PipelineContext as PC

        assert isinstance(context, PC)
        pipeline_context = context
    return pipeline_context, plugin_instance, target_step_config, ""


@app.command(name="rerun")
def rerun_pipeline_step(
    task_id: str = typer.Option(
        ..., "--task-id", "-t", help="Full Task ID of the pipeline run to modify."
    ),
    step_name: str = typer.Option(
        ..., "--step", "-s", help="Name of the step to rerun."
    ),
    debug: bool = typer.Option(False, "--debug", help="Enable debug logging."),
) -> None:
    """Rerun a specific step of a previously executed pipeline."""
    setup_logging(debug)
    logger.info(f"Attempting to rerun step '{step_name}' for task '{task_id}'")

    try:
        container = DependencyContainer()
        container.get_task_manager()

        # Use the refactored core logic function
        success, error = asyncio.run(execute_step_rerun(task_id, step_name, container))

        if error:
            console.print(f"[red]Error preparing rerun:[/red] {error}")
            raise typer.Exit(1) from None

        if not success:
            console.print(
                "[red]Internal error: Failed to get necessary components for rerun.[/red]"
            )
            raise typer.Exit(1) from None

        # Report result
        console.print(f"[green]Step '{step_name}' completed successfully.[/green]")

    except Exception as e:
        console.print(f"[red]An unexpected error occurred:[/red] {str(e)}")
        logger.exception("Unexpected error during pipeline step rerun.")
        raise typer.Exit(1) from None


@app.command(name="unlock")
def unlock(
    task_id: str = typer.Argument(..., help="Task ID to unlock"),
    checkpoint_id: Optional[str] = typer.Option(
        None, "--checkpoint", "-c", help="Specific checkpoint ID to unlock"
    ),
    force: bool = typer.Option(
        False, "--force", "-f", help="Force unlock even if recently active"
    ),
) -> None:
    """Unlock a stuck checkpoint to allow resume.

    This command removes stale locks that prevent pipeline resumption.
    Use --force to unlock even recently active checkpoints.
    """
    try:
        container = DependencyContainer()
        checkpoint_manager = container.get_checkpoint_manager()

        async def do_unlock() -> None:
            if checkpoint_id:
                # Unlock specific checkpoint
                if force:
                    success = await checkpoint_manager.force_unlock_checkpoint(
                        checkpoint_id
                    )
                    if success:
                        console.print(
                            f"[green]Successfully unlocked checkpoint {checkpoint_id}[/green]"
                        )
                    else:
                        console.print(
                            f"[red]Failed to unlock checkpoint {checkpoint_id}[/red]"
                        )
                        raise typer.Exit(1)
                else:
                    console.print(
                        "[yellow]Use --force to unlock a specific checkpoint[/yellow]"
                    )
                    raise typer.Exit(1)
            else:
                # Clean up all stale locks for the task
                await checkpoint_manager.cleanup_stale_locks(task_id)
                console.print(
                    f"[green]Cleaned up stale locks for task {task_id}[/green]"
                )

        asyncio.run(do_unlock())

    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from None


@app.command(name="resume")
def resume(
    task_id: str = typer.Argument(..., help="Task ID to resume"),
    checkpoint_id: Optional[str] = typer.Option(
        None, "--checkpoint", "-c", help="Specific checkpoint ID"
    ),
    data_file: Optional[Path] = typer.Option(
        None, "--data", "-d", help="JSON file with resume data"
    ),
    info_only: bool = typer.Option(
        False, "--info", "-i", help="Show suspension info without resuming"
    ),
    interactive: bool = typer.Option(
        True, "--interactive/--no-interactive", help="Interactive mode for data input"
    ),
    verbose: bool = typer.Option(
        False, "--verbose", "-v", help="Enable verbose output"
    ),
    debug: bool = typer.Option(False, "--debug", help="Enable debug logging"),
) -> None:
    """Resume a suspended pipeline execution."""
    setup_logging(debug or verbose)

    try:
        container = DependencyContainer()
        checkpoint_manager = container.get_checkpoint_manager()

        # Load checkpoint
        checkpoint = asyncio.run(
            checkpoint_manager.load_checkpoint(task_id, checkpoint_id)
        )
        if not checkpoint:
            console.print(f"[red]Error: No checkpoint found for task {task_id}[/red]")
            raise typer.Exit(1)

        # Show info if requested
        if info_only:
            display_checkpoint_info(checkpoint)
            return

        # Get resume data
        resume_data = get_resume_data(checkpoint, data_file, interactive)

        # Resume execution
        success = asyncio.run(resume_pipeline(checkpoint, resume_data, container))
        if not success:
            raise typer.Exit(1)

    except KeyboardInterrupt:
        console.print("\n[yellow]Resume cancelled by user[/yellow]")
        raise typer.Exit(1) from None
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from None


def display_checkpoint_info(checkpoint: Any) -> None:
    """Display checkpoint information."""
    console.print("\n[bold]Checkpoint Information:[/bold]")
    console.print(f"Checkpoint ID: {checkpoint.checkpoint_id}")
    console.print(f"Task ID: {checkpoint.task_id}")
    console.print(f"Pipeline ID: {checkpoint.pipeline_id}")
    console.print(f"Created: {checkpoint.created_at}")
    console.print(f"Expires: {checkpoint.expires_at}")

    if checkpoint.suspended_at_steps:
        console.print("\n[bold]Suspended Steps:[/bold]")
        for step in checkpoint.suspended_at_steps:
            reason = checkpoint.suspend_reasons.get(step, "No reason provided")
            console.print(f"  - {step}: {reason}")

            if step in checkpoint.suspend_data:
                suspend_info = checkpoint.suspend_data[step]
                if suspend_info:
                    console.print(
                        f"    Suspend Info: {json.dumps(suspend_info, indent=6)}"
                    )

                    # Check if resume_schema is in suspend_info
                    if "resume_schema" in suspend_info:
                        schema = suspend_info["resume_schema"]
                        console.print("    Expected Resume Data Schema:")
                        console.print(f"    {json.dumps(schema, indent=6)}")


def get_resume_data(
    checkpoint: Any, data_file: Optional[Path], interactive: bool
) -> Dict[str, Dict[str, Any]]:
    """Collect resume data for all suspended steps."""
    import sys

    resume_data = {}

    # Extract schemas from suspend_data
    schemas = {}
    for step_name in checkpoint.suspended_at_steps:
        suspend_info = checkpoint.suspend_data.get(step_name, {})
        if "resume_schema" in suspend_info:
            schemas[step_name] = suspend_info["resume_schema"]

    # Load from file if provided
    if data_file:
        if not data_file.exists():
            raise ValueError(f"Data file not found: {data_file}")
        with data_file.open() as f:
            file_data = json.load(f)
            # Validate against schemas
            if schemas:
                validate_resume_data(file_data, schemas)
            return file_data

    # Interactive collection
    if interactive and sys.stdin.isatty():
        for step_name in checkpoint.suspended_at_steps:
            suspend_info = checkpoint.suspend_data.get(step_name, {})
            message = suspend_info.get("message", f"Step {step_name} needs input:")

            console.print(f"\n[bold]{message}[/bold]")

            schema = schemas.get(step_name, {})
            if schema:
                console.print("Expected format:")
                console.print(json.dumps(schema, indent=2))

            # Collect input based on schema
            step_data = collect_step_input(step_name, schema)
            resume_data[step_name] = step_data

    else:
        # Read from stdin
        import sys

        resume_data = json.load(sys.stdin)
        if schemas:
            validate_resume_data(resume_data, schemas)

    return resume_data


def collect_step_input(step_name: str, schema: Dict[str, Any]) -> Dict[str, Any]:  # noqa: ARG001
    """Collect input for a single step based on schema."""
    step_data = {}

    # If no schema, ask for raw JSON
    if not schema:
        json_str = questionary.text(
            "Enter resume data as JSON:", validate=lambda x: validate_json(x)
        ).ask()
        return json.loads(json_str)

    # Collect each field based on schema
    for field_name, field_schema in schema.items():
        field_type = field_schema.get("type", "string")
        description = field_schema.get("description", field_name)
        required = field_schema.get("required", True)

        prompt = f"{description}"
        if not required:
            prompt += " (optional)"

        if field_type == "string":
            value = questionary.text(prompt).ask()
            if value or required:
                step_data[field_name] = value
        elif field_type == "number":
            value = questionary.text(
                prompt,
                validate=lambda x: x.replace(".", "").replace("-", "").isdigit()
                or "Must be a number",
            ).ask()
            if value:
                step_data[field_name] = float(value)
        elif field_type == "boolean":
            value = questionary.confirm(prompt).ask()
            step_data[field_name] = value
        elif field_type == "array":
            # Simple comma-separated input for arrays
            value = questionary.text(f"{prompt} (comma-separated)").ask()
            if value:
                step_data[field_name] = [v.strip() for v in value.split(",")]
        else:
            # Default to JSON input for complex types
            json_str = questionary.text(
                f"{prompt} (as JSON):", validate=lambda x: validate_json(x)
            ).ask()
            if json_str:
                step_data[field_name] = json.loads(json_str)

    return step_data


def validate_json(text: str) -> Union[bool, str]:
    """Validate JSON string."""
    try:
        json.loads(text)
        return True
    except json.JSONDecodeError as e:
        return f"Invalid JSON: {str(e)}"


def validate_resume_data(
    data: Dict[str, Dict[str, Any]], schemas: Dict[str, Dict[str, Any]]
) -> None:
    """Validate resume data against schemas."""
    for step_name, schema in schemas.items():
        if step_name not in data:
            raise ValueError(f"Missing resume data for step '{step_name}'")

        step_data = data[step_name]

        # Basic validation - check required fields
        for field_name, field_schema in schema.items():
            if field_schema.get("required", True) and field_name not in step_data:
                raise ValueError(
                    f"Missing required field '{field_name}' in resume data for step '{step_name}'"
                )

            # Type validation could be added here


async def resume_pipeline(
    checkpoint: Any,
    resume_data: Dict[str, Dict[str, Any]],
    container: DependencyContainer,
) -> bool:
    """Resume pipeline execution from checkpoint."""

    try:
        # Get orchestrator
        orchestrator = container.get_orchestrator()

        # Set up progress callback
        orchestrator.set_progress_callback(print_step_progress)

        console.print("\n[bold]Resuming Pipeline:[/bold]")

        # Resume execution - this will handle lock management internally
        await orchestrator.resume_from_checkpoint(checkpoint, resume_data)

        console.print("\n[green]Pipeline resumed successfully![/green]")
        return True

    except PipelineSuspendedException as e:
        # Pipeline suspended again
        console.print(f"\n⏸️  Pipeline suspended again: {str(e)}")
        if hasattr(e, "checkpoint_id"):
            console.print(f"New Checkpoint ID: {e.checkpoint_id}")
        console.print("\nTo resume, run:")
        console.print(f"  praxis pipeline resume {checkpoint.task_id}")
        return True  # This is expected behavior

    except Exception as e:
        logger.exception("Error resuming pipeline")
        print_error_with_traceback(e, "Error resuming pipeline")
        return False


@app.command(name="migrate-connections")
def migrate_connections(
    pipeline_name: Optional[str] = typer.Argument(
        None,
        help="Name of the pipeline to migrate. If not provided, shows an interactive selection menu.",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file path. If not provided, will create a file next to the original with a suffix.",
    ),
    force: bool = typer.Option(
        False, "--force", "-f", help="Overwrite existing output file"
    ),
) -> None:
    """Migrate a pipeline to use explicit connections.

    This command analyzes a pipeline and adds explicit connections between steps
    based on automatic compatibility detection. The modified pipeline definition
    is saved to a new file, preserving the original.

    Examples:

    Migrate a pipeline with interactive selection:
        $ praxis pipeline migrate-connections

    Migrate a specific pipeline:
        $ praxis pipeline migrate-connections youtube_analysis

    Specify output file:
        $ praxis pipeline migrate-connections web_scrape --output web_scrape_with_connections.yaml
    """
    # Get container
    container = DependencyContainer()
    registry = container.get_pipeline_registry()
    step_registry = container.get_step_registry()

    # If no pipeline name provided, show interactive selection
    if not pipeline_name:
        pipeline_name = select_pipeline(container)
        if not pipeline_name:
            console.print("[red]No pipeline selected[/red]")
            raise typer.Exit(1) from None

    # Get pipeline definition
    pipelines = registry.get_all()
    if pipeline_name not in pipelines:
        console.print(f"[red]Error: Pipeline '{pipeline_name}' not found[/red]")
        available = "\n  - " + "\n  - ".join(pipelines.keys())
        console.print(f"\nAvailable pipelines:{available}")
        raise typer.Exit(1) from None

    pipeline = pipelines[pipeline_name]

    # Import connection resolver
    from src.core.connections import suggest_connections

    # Analyze and suggest connections
    console.print(f"\n[bold]Analyzing pipeline '{pipeline_name}'...[/bold]")
    updated_pipeline = suggest_connections(step_registry, pipeline)

    # Define output file path
    if not output:
        # Get pipeline registry path
        try:
            # Try to determine the original file location by checking registry internals
            # This approach depends on how the registry loads files, adapt as needed
            registry_paths = getattr(registry, "_pipeline_files", {})
            original_path = registry_paths.get(pipeline_name)

            if not original_path:
                # Fallback: create a file in the default pipeline directory
                pipeline_dir = Path("pipelines")
                if not pipeline_dir.exists():
                    pipeline_dir.mkdir(parents=True, exist_ok=True)
                original_path = pipeline_dir / f"{pipeline_name}.yaml"
                console.print(
                    f"[yellow]Warning: Could not determine original file path, using: {original_path}[/yellow]"
                )

            # Create output path with suffix
            output = Path(f"{original_path}.connections.yaml")
        except Exception:
            # Fallback path if we can't access registry internals
            output = Path(f"pipelines/{pipeline_name}.connections.yaml")
            console.print(
                f"[yellow]Warning: Using default output path: {output}[/yellow]"
            )

    # Check if output file exists
    if output.exists() and not force:
        console.print(
            f"[red]Error: Output file '{output}' already exists. Use --force to overwrite.[/red]"
        )
        raise typer.Exit(1) from None

    # Save updated pipeline to output file
    try:
        # Convert to dict and save as YAML
        with output.open("w") as f:
            yaml.dump(updated_pipeline.to_dict(), f, default_flow_style=False)

        console.print(f"[green]Successfully migrated pipeline to: {output}[/green]")
        console.print(
            "\nReview the file and use it to replace your original pipeline definition if desired."
        )
    except Exception as e:
        console.print(f"[red]Error saving file: {str(e)}[/red]")
        raise typer.Exit(1) from None


if __name__ == "__main__":
    app()
