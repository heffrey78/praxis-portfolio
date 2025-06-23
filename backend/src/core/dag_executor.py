from __future__ import annotations

import asyncio
import logging
import os
import time
from dataclasses import dataclass
from enum import Enum
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Protocol,
    Tuple,
    TypeAlias,
    Union,
)

from src.core.connections import ConnectionResolver, EnhancedContext
from src.core.dag_state import DAGState  # Import new DAGState
from src.core.dag_validator import (
    DAGValidator,
)  # Import ParsedDependency from dag_validator
from src.core.errors import (
    PipelineSuspendedException,
    PluginError,
    PluginInputError,
    PluginSuspendedException,
    RetryablePluginError,
)
from src.core.loop_execution_strategy import (
    LoopExecutionStrategy,
)  # Import new LoopExecutionStrategy
from src.core.pipeline_definition import PipelineDefinition

# Import the new resolver
from src.core.plugin_input_resolver import PluginInputResolver
from src.core.plugin_invoker import PluginInvoker  # New import

# Import PluginOutputHandler
from src.core.plugin_output_handler import PluginOutputHandler
from src.core.step_config import StepConfig
from src.core.step_registry import StepRegistry
from src.core.suspend_context import SuspendContext

if TYPE_CHECKING:
    from src.core.context import PipelineContext  # noqa: F401 (typing-only)
    from src.core.dag_validator import (
        ParsedDependency,
    )
    from src.plugins.plugin_base import PluginBase  # noqa: F401 (typing-only)

logger = logging.getLogger(__name__)


class StepStatus(str, Enum):
    """Status of a pipeline step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    SUSPENDED = "suspended"


@dataclass
class StepProgress:
    """Progress information for a step."""

    step_name: str
    status: StepStatus
    error: Optional[Exception] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    step_number: Optional[int] = None
    total_steps: Optional[int] = None
    group_name: Optional[str] = None  # Name of the parallel execution group
    # Add fields for final summary reporting via callback
    artifact_dir_path: Optional[str] = None
    artifact_list: Optional[List[str]] = None
    task_id: Optional[str] = None  # Add task_id to match the callback usage


@dataclass
class StepExecutionResult:
    """Result of a step execution."""

    status: str
    error: Optional[str] = None
    output: Optional[Any] = None
    saved_artifacts: Optional[List[Any]] = None
    is_critical: bool = False


class DAGExecutionError(Exception):
    """Error raised when a critical step fails."""

    def __init__(self, step_name: str, error: Exception):
        self.step_name = step_name
        self.error = error
        super().__init__(f"Step '{step_name}' failed: {str(error)}")


# Define constants for retry logic
RETRY_DELAY = 1.0  # Default retry delay in seconds

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

# Tuple returned by plugin execution helpers: (plugin_output, saved_artifacts)
PluginRunResult: TypeAlias = Tuple[Optional[Any], List[Any]]


class DAGExecutor:
    """Executes steps in dependency order with retries and partial execution support."""

    def __init__(
        self,
        container: Union[ContainerLike, StepRegistry],
        max_workers: Optional[int] = None,
        use_connections: bool = True,
        checkpoint_manager: Optional[Any] = None,
    ) -> None:
        """Initialize the DAG executor."""
        logger.info(
            f"DAGExecutor.__init__: Initializing with container of type: {type(container)}"
        )

        if isinstance(container, StepRegistry):
            self._step_registry = container
            self._container: Optional[ContainerLike] = None
            logger.info(
                "DAGExecutor.__init__: Initialized with StepRegistry. self._container is None."
            )
        else:
            self._step_registry = container.get_step_registry()
            self._container = container
            logger.info(
                "DAGExecutor.__init__: Initialized with DependencyContainer. self._container is SET."
            )

        self.max_workers = max_workers or min(32, (os.cpu_count() or 4))
        self._semaphore = asyncio.Semaphore(self.max_workers)
        self._progress_callback: Optional[Callable[[StepProgress], None]] = None

        # Initialize components
        self._dag_validator = DAGValidator(self._step_registry)
        self._plugin_input_resolver = PluginInputResolver()
        self._plugin_invoker = PluginInvoker()
        self.output_handler = PluginOutputHandler()
        # Initialize LoopExecutionStrategy, passing necessary parts of DAGExecutor's config/state
        self._loop_executor_strategy = LoopExecutionStrategy(
            parent_executor_container=self._container
            if self._container
            else self._step_registry,
            parent_executor_max_workers=self.max_workers,
            parent_executor_use_connections=use_connections,
            progress_callback=self._progress_callback,  # Will be updated if set_progress_callback is called
            checkpoint_manager=checkpoint_manager,
        )

        # Setup other attributes
        self._use_connections = use_connections
        self._connection_resolver = (
            ConnectionResolver(self._step_registry) if use_connections else None
        )
        self._current_context: Optional[PipelineContext] = None
        self._steps: List[StepConfig] = []
        self._loop_states: Dict[str, Dict[str, Any]] = {}
        self._step_results: Dict[str, StepExecutionResult] = {}
        self._parallel_groups: Dict[str, str] = {}
        self._step_timings: Dict[str, Dict[str, float]] = {}
        # Parsed dependencies are only available *after* validate_steps is called.
        # Use forward reference for ParsedDependency to avoid runtime import costs
        self._parsed_dependencies: Dict[str, List["ParsedDependency"]] = {}

        # Initialize with an empty DAGState so the attribute is always non-optional
        # for static analysis.  This placeholder is replaced with the real state in
        # executeDAG.
        self._state: DAGState = DAGState([])

        # Checkpoint manager for suspend/resume support
        self._checkpoint_manager = checkpoint_manager
        self._suspend_context: Optional[Any] = None

    @property
    def max_concurrent_steps(self) -> int:
        """Return the maximum number of concurrent steps allowed."""
        return self.max_workers

    def set_progress_callback(self, callback: Callable[[StepProgress], None]) -> None:
        """Set a callback to be called when step progress changes."""
        self._progress_callback = callback
        # Also update the loop executor strategy if it exists
        if hasattr(self, "_loop_executor_strategy") and self._loop_executor_strategy:
            self._loop_executor_strategy.progress_callback = callback

    def _identify_parallel_groups(self, steps: List[StepConfig]) -> None:
        """Identify groups of steps that can run in parallel based on dependencies."""
        dependency_groups: Dict[str, List[str]] = {}

        # Group steps by their dependencies
        for step in steps:
            # Convert dependencies to strings for grouping
            dep_strs: List[str] = []
            for dep in step.depends_on:
                if isinstance(dep, str):
                    dep_strs.append(dep)
                elif hasattr(dep, "step"):
                    # ConditionalDependency or similar
                    dep_strs.append(dep.step)
            deps_key = ",".join(sorted(dep_strs))
            if deps_key not in dependency_groups:
                dependency_groups[deps_key] = []
            dependency_groups[deps_key].append(step.name)

        # Assign group names to steps
        for deps_key, step_names in dependency_groups.items():
            if len(step_names) > 1:
                # Multiple steps with same dependencies = parallel group
                group_name = (
                    f"parallel_after_{deps_key.replace(',', '_')}"
                    if deps_key
                    else "initial_parallel"
                )
                for step_name in step_names:
                    self._parallel_groups[step_name] = group_name
            else:
                # Single step = sequential
                self._parallel_groups[step_names[0]] = "sequential"

    async def _execute_loop(
        self, context: PipelineContext, step: StepConfig
    ) -> PluginRunResult:
        """Delegates loop execution to LoopExecutionStrategy."""
        logger.info(
            f"DAGExecutor: Delegating loop execution for step '{step.name}' to LoopExecutionStrategy."
        )
        try:
            await self._loop_executor_strategy.execute_loop(context, step)
            # LoopExecutionStrategy handles context updates internally and re-raises on failure.
            # If it completes without error, the loop is considered successful from DAGExecutor's perspective.
            # Loop steps don't typically return a direct "plugin output"; results are in context.
            return (
                None,
                [],
            )  # Match signature for _run_with_retries, indicating no direct output/artifacts from the loop step itself
        except PipelineSuspendedException:
            # Allow suspension to propagate - will be handled by executeDAG
            logger.info(f"DAGExecutor: Loop step '{step.name}' requested suspension")
            raise
        except Exception as e:
            logger.error(
                f"DAGExecutor: Loop step '{step.name}' failed during execution via LoopExecutionStrategy: {e}",
                exc_info=True,
            )
            # LoopExecutionStrategy should raise if any iteration fails and fail_fast is on, or a summary exception.
            # This exception will be caught by the main task processing loop in executeDAG.
            raise  # Re-raise to be caught by the task handler in executeDAG

    def _report_progress(
        self,
        step_name: str,
        status: Union[StepStatus, str],
        error: Optional[Exception] = None,
        artifacts: Optional[List[Any]] = None,
    ) -> None:
        """Report progress through the callback if one is set."""
        logger.info(
            f"DAGExecutor._report_progress: Reporting progress for step '{step_name}': {status}"
        )

        # Call the generic progress callback if it's set (e.g., for CLI updates)
        if self._progress_callback:
            logger.info(
                f"DAGExecutor._report_progress: self._progress_callback is SET for step '{step_name}'. Calling it."
            )
            current_time = time.time()

            if (
                status == StepStatus.RUNNING
            ):  # Assuming StepStatus.RUNNING is comparable to string status
                self._step_timings[step_name] = {"start": current_time}
            elif (
                status
                in [
                    StepStatus.COMPLETED,
                    StepStatus.FAILED,
                    str(StepStatus.COMPLETED),
                    str(StepStatus.FAILED),
                ]
                and step_name in self._step_timings
            ):  # Compare with string form too
                self._step_timings[step_name]["end"] = current_time

            # Construct the StepProgress object for the generic callback
            # Ensure all fields are correctly sourced
            step_number_val = (
                self._state.step_numbers.get(step_name)
                if hasattr(self, "_state") and self._state
                else None
            )
            total_steps_val = (
                self._state.total_steps
                if hasattr(self, "_state") and self._state
                else None
            )
            task_id_val_generic = (
                self._current_context.task_id
                if self._current_context and hasattr(self._current_context, "task_id")
                else "UNKNOWN_TASK_ID_GenericCallback"
            )

            # Normalize to StepStatus enum (enum subclass of str, so direct cast is safe)
            step_status: StepStatus = StepStatus(status)

            progress_for_generic_callback = StepProgress(
                step_name=step_name,
                status=step_status,
                error=error,
                start_time=self._step_timings.get(step_name, {}).get("start"),
                end_time=self._step_timings.get(step_name, {}).get("end"),
                step_number=step_number_val,
                total_steps=total_steps_val,
                group_name=self._parallel_groups.get(step_name),
                task_id=task_id_val_generic,
            )
            self._progress_callback(progress_for_generic_callback)
        else:
            logger.warning(
                f"DAGExecutor._report_progress: self._progress_callback is None for step '{step_name}'. Skipping generic callback."
            )

        # ALWAYS attempt to update TaskManager if the container is available
        if self._container is not None:
            logger.info(
                f"DAGExecutor._report_progress: self._container is SET for step '{step_name}'. Attempting to update TaskManager."
            )
            task_manager = self._container.get_task_manager()
            context = self._current_context

            # DETAILED CONTEXT AND TASK_ID LOGGING
            logger.info(
                f"DAGExecutor._report_progress: For step '{step_name}', status '{status}': Checking context. Context is {'None' if context is None else 'Present'}."
            )
            if context:
                logger.info(
                    f"DAGExecutor._report_progress: For step '{step_name}', status '{status}': hasattr(context, 'task_id') is {hasattr(context, 'task_id')}."
                )
                if hasattr(context, "task_id"):
                    logger.info(
                        f"DAGExecutor._report_progress: For step '{step_name}', status '{status}': context.task_id is '{context.task_id}' (type: {type(context.task_id)})."
                    )
                    if context.task_id:  # Check if it's non-empty, not None
                        logger.info(
                            f"DAGExecutor._report_progress: All checks PASSED for step '{step_name}', status '{status}'. Calling TaskManager.update_step_progress."
                        )
                        plugin_name = "unknown"
                        if hasattr(self, "_steps") and self._steps:
                            for step_config_item in self._steps:
                                if step_config_item.name == step_name:
                                    plugin_name = step_config_item.plugin
                                    break
                        else:
                            logger.warning(
                                f"DAGExecutor._report_progress: self._steps not available or empty, plugin_name set to 'unknown' for step '{step_name}'."
                            )

                        artifacts_dict_list = []
                        if artifacts:
                            for art in artifacts:
                                if hasattr(art, "__dict__"):
                                    artifacts_dict_list.append(art.__dict__)
                                elif isinstance(art, dict):
                                    artifacts_dict_list.append(art)
                                else:
                                    logger.warning(
                                        f"DAGExecutor._report_progress: Artifact for step '{step_name}' is not a dict or object with __dict__: {type(art)}"
                                    )

                        task_manager.update_step_progress(
                            task_id=context.task_id,
                            step_name=step_name,
                            status=str(status),
                            error=str(error) if error else None,
                            start_time=self._step_timings.get(step_name, {}).get(
                                "start"
                            ),
                            end_time=self._step_timings.get(step_name, {}).get("end"),
                            plugin=plugin_name,
                            artifacts=artifacts_dict_list,
                        )
                    else:
                        logger.warning(
                            f"DAGExecutor._report_progress: context.task_id is None or empty for step '{step_name}', status '{status}'. CANNOT update TaskManager."
                        )
                else:
                    logger.warning(
                        f"DAGExecutor._report_progress: context does NOT have task_id attribute for step '{step_name}', status '{status}'. CANNOT update TaskManager."
                    )
            else:
                logger.warning(
                    f"DAGExecutor._report_progress: context is None for step '{step_name}', status '{status}'. CANNOT update TaskManager."
                )
        else:
            logger.warning(
                f"DAGExecutor._report_progress: self._container is None for step '{step_name}'. Cannot get TaskManager to update step progress (this should not happen if DAGExecutor was initialized with a DependencyContainer)."
            )

    async def _run_with_retries(
        self,
        plugin_instance: PluginBase,
        context_arg: PipelineContext,
        step: StepConfig,
        attempt: int = 0,
        max_retries: int = 3,
    ) -> PluginRunResult:
        """Run a plugin with retries. Output processing is delegated to PluginOutputHandler."""
        saved_artifacts: List[Any] = []
        assert (
            self._current_context is not None
        ), "_current_context cannot be None in _run_with_retries"

        if step.name not in self._step_timings:
            self._step_timings[step.name] = {"start": time.time()}

        context_for_plugin_run_final = self._current_context

        try:
            # Clear saved artifacts for current step
            if hasattr(context_for_plugin_run_final, "clear_saved_artifacts"):
                context_for_plugin_run_final.clear_saved_artifacts()

            # If using EnhancedContext with connections, prepare the plugin context with resolved inputs
            if isinstance(self._current_context, EnhancedContext):
                # Use prepare_context_for_plugin which resolves connections
                prepared_context = self._current_context.prepare_context_for_plugin(
                    step.name
                )
                # The prepared context is a regular PipelineContext, but we need EnhancedContext for resolver
                # Create a minimal EnhancedContext from the prepared context
                context_for_plugin_run_final = EnhancedContext(
                    task_id=prepared_context.task_id,
                    connection_map={},  # Empty since connections are already resolved
                    artifact_manager=prepared_context.artifact_manager,
                    step_registry=self._step_registry,
                )
                # Use public APIs to copy prepared context data without touching protected members
                context_for_plugin_run_final.update(prepared_context.get_data())
                # Copy loop context if present
                if hasattr(prepared_context, "_loop_iteration_index"):
                    context_for_plugin_run_final._loop_iteration_index = (
                        prepared_context._loop_iteration_index
                    )
                if hasattr(prepared_context, "_loop_step_name"):
                    context_for_plugin_run_final._loop_step_name = (
                        prepared_context._loop_step_name
                    )
                logger.debug(
                    f"Step {step.name}: Using prepared context with resolved connections"
                )

            # Ensure context is EnhancedContext for plugin input resolver (legacy path)
            elif not isinstance(context_for_plugin_run_final, EnhancedContext):
                # If connections are not used, create a minimal EnhancedContext
                context_for_plugin_run_final = EnhancedContext(
                    task_id=context_for_plugin_run_final.task_id,
                    connection_map={},
                    artifact_manager=context_for_plugin_run_final.artifact_manager,
                    step_registry=self._step_registry,
                    # Pass other necessary attributes
                )
                # Copy over other attributes
                for attr in [
                    "metadata",
                    "step_outputs",
                    "_loop_iteration_index",
                    "_loop_step_name",
                ]:
                    if hasattr(context_arg, attr):
                        setattr(
                            context_for_plugin_run_final,
                            attr,
                            getattr(context_arg, attr),
                        )

            actual_plugin_payload = self._plugin_input_resolver.resolve_inputs(
                plugin_instance=plugin_instance,
                step_config=step,
                context=context_for_plugin_run_final,
            )

            if (
                plugin_instance.InputModel
                and actual_plugin_payload is None
                and not getattr(plugin_instance, "allow_empty_input", False)
            ):
                logger.error(  # Using module logger
                    f"Step {step.name}: Pydantic InputModel '{plugin_instance.InputModel.__name__}' was expected, "
                    f"but input validation failed (resolved payload is None) and allow_empty_input is not True. Cannot invoke plugin."
                )
                raise PluginInputError(
                    f"Input validation failed for Pydantic model '{plugin_instance.InputModel.__name__}' in step {step.name}"
                )

            async with self._semaphore:
                logger.debug(
                    f"Step {step.name}: Acquired semaphore. Current concurrency: {self._semaphore._value + 1}/{self.max_concurrent_steps}"
                )
                self._report_progress(step.name, StepStatus.RUNNING)

                plugin_output = (
                    await self._plugin_invoker.invoke(  # Using self._plugin_invoker
                        plugin=plugin_instance,
                        context=context_for_plugin_run_final,
                        inputs=actual_plugin_payload,
                        step_name=step.name,
                    )
                )

                if hasattr(context_for_plugin_run_final, "get_saved_artifacts"):
                    saved_artifacts.extend(
                        context_for_plugin_run_final.get_saved_artifacts()
                    )

            logger.debug(
                f"Step {step.name}: Released semaphore. Current concurrency: {self._semaphore._value}/{self.max_concurrent_steps}"
            )

            if step.name in self._step_timings:
                self._step_timings[step.name]["end"] = time.time()

            # Delegate output processing and context merging to PluginOutputHandler
            await self.output_handler.handle_output(
                raw_plugin_output=plugin_output,
                plugin_instance=plugin_instance,
                step=step,
                context=context_for_plugin_run_final,
            )

            # Propagate outputs from plugin context back to main context
            if isinstance(self._current_context, EnhancedContext) and hasattr(
                context_for_plugin_run_final, "get_data"
            ):
                # Get the step output data from the plugin context
                plugin_context_data = context_for_plugin_run_final.get_data()

                # Update the main context with any new data from the plugin context
                for key, value in plugin_context_data.items():
                    self._current_context[key] = value
                    logger.debug(
                        f"Propagated '{key}' from plugin context to main context for step {step.name}"
                    )

            # Also update saved artifacts if needed
            if hasattr(context_for_plugin_run_final, "get_saved_artifacts"):
                saved_artifacts.extend(
                    context_for_plugin_run_final.get_saved_artifacts()
                )

            return plugin_output, saved_artifacts

        except PluginSuspendedException as e:
            logger.info(f"Step {step.name} requested suspension: {str(e)}")

            # IMPORTANT: Propagate context changes before suspension
            # This ensures plugin state updates are preserved in checkpoints
            if isinstance(self._current_context, EnhancedContext) and hasattr(
                context_for_plugin_run_final, "get_data"
            ):
                plugin_context_data = context_for_plugin_run_final.get_data()
                for key, value in plugin_context_data.items():
                    self._current_context[key] = value
                    logger.debug(
                        f"Propagated '{key}' from plugin context to main context before suspension for step {step.name}"
                    )

            self._state.mark_step_suspended(step.name)
            self._report_progress(step.name, StepStatus.SUSPENDED, error=e)

            # Initialize suspend context if needed
            if self._suspend_context is None:
                self._suspend_context = SuspendContext()

            # Record suspension details
            self._suspend_context.request_suspend(
                step_name=step.name, reason=str(e), data=e.suspend_info
            )

            # Re-raise to be handled by executeDAG
            raise

        except PluginInputError as e:
            logger.error(f"Input error in step {step.name}: {e}", exc_info=True)
            self._state.mark_step_failed(step.name, e)
            self._report_progress(step.name, StepStatus.FAILED, error=e)
            if step.name in self._step_timings:
                self._step_timings[step.name]["end"] = time.time()
            if step.fail_on_error:
                raise
            return None, saved_artifacts  # Return a tuple
        except RetryablePluginError as e:
            if attempt < max_retries - 1:
                logger.warning(
                    f"Retryable error in step {step.name} (attempt {attempt + 1}/{max_retries}): {e}. Retrying..."
                )
                await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                return await self._run_with_retries(
                    plugin_instance, context_arg, step, attempt + 1, max_retries
                )
            logger.error(
                f"Failed step {step.name} after {attempt + 1} attempts (retryable error): {e}",
                exc_info=True,
            )
            self._state.mark_step_failed(step.name, e)
            self._report_progress(step.name, StepStatus.FAILED, error=e)
            if step.name in self._step_timings:
                self._step_timings[step.name]["end"] = time.time()
            if step.fail_on_error:
                raise
            return None, saved_artifacts  # Return a tuple
        except PluginError as e:
            logger.error(f"Plugin error in step {step.name}: {e}", exc_info=True)
            self._state.mark_step_failed(step.name, e)
            self._report_progress(step.name, StepStatus.FAILED, error=e)
            if step.name in self._step_timings:
                self._step_timings[step.name]["end"] = time.time()
            if step.fail_on_error:
                raise
            return None, saved_artifacts  # Return a tuple
        except Exception as e:
            if step.name in self._step_timings:
                self._step_timings[step.name]["end"] = time.time()
            logger.error(
                f"Step '{step.name}' failed with an unexpected error: {str(e)}",
                exc_info=True,
            )
            self._state.mark_step_failed(step.name, e)
            self._report_progress(step.name, StepStatus.FAILED, error=e)
            if step.fail_on_error:
                raise DAGExecutionError(step.name, e) from e
            return None, saved_artifacts  # Return a tuple

    def _build_pipeline_definition(self, steps: List[StepConfig]) -> PipelineDefinition:
        """Build a PipelineDefinition object from a list of StepConfig objects."""
        return PipelineDefinition(
            id="temporary-pipeline",
            name="Temporary Pipeline",
            description="Temporary pipeline for connection resolution",
            params=[],
            steps=steps,
        )

    async def executeDAG(
        self, context: PipelineContext, steps: List[StepConfig] | Dict[str, Any]
    ) -> None:
        """Execute steps in dependency order with retries and partial execution support."""
        # Convert dictionary to StepConfig list if needed
        if isinstance(steps, dict):
            # Simplified conversion - assumes basic structure
            step_configs = [
                StepConfig(
                    name=name,
                    plugin=config.get("plugin", ""),
                    depends_on=config.get("depends_on", []),
                )
                for name, config in steps.items()
            ]
        else:
            step_configs = steps

        # Store original steps
        self._steps = step_configs

        # Validate the DAG structure using our DAGValidator
        try:
            self._parsed_dependencies = self._dag_validator.validate_steps(step_configs)
        except ValueError as e:
            logger.error(f"Pipeline validation failed: {e}")
            raise

        # Initialize the DAGState for tracking execution state
        self._state = DAGState(step_configs)
        self._state.start_execution()

        # Resolve connections if enabled
        if self._use_connections and self._connection_resolver:
            try:
                pipeline_def = self._build_pipeline_definition(step_configs)
                current_scope_connection_map = (
                    self._connection_resolver.resolve_connections(pipeline_def)
                )

                step_connections_for_current_scope: Dict[
                    str, Dict[str, Tuple[str, str]]
                ] = {}
                for (target_step, target_field), (
                    source_step,
                    source_field,
                ) in current_scope_connection_map.items():
                    if target_step not in step_connections_for_current_scope:
                        step_connections_for_current_scope[target_step] = {}
                    step_connections_for_current_scope[target_step][target_field] = (
                        source_step,
                        source_field,
                    )

                # Get essential properties from the incoming context
                task_id_for_new_context = getattr(context, "task_id", "unknown")
                artifact_manager_for_new_context = getattr(
                    context, "artifact_manager", None
                )
                if artifact_manager_for_new_context is None:
                    raise ValueError("Incoming context is missing artifact_manager")

                # Create a new EnhancedContext specifically for this executor's scope,
                # using the connection_map derived from *its* steps (step_configs).
                new_enhanced_context_for_this_scope = EnhancedContext(
                    task_id=task_id_for_new_context,
                    connection_map=step_connections_for_current_scope,  # Use the map for *this* scope
                    artifact_manager=artifact_manager_for_new_context,
                    step_registry=self._step_registry,  # Pass step registry for plugin detection
                )

                # Copy data from the incoming context to this new_enhanced_context_for_this_scope
                # This ensures data like loop variables ('current_url') are available.
                if hasattr(context, "get_data"):
                    for (
                        key_in_original_ctx,
                        value_in_original_ctx,
                    ) in context.get_data().items():
                        new_enhanced_context_for_this_scope[key_in_original_ctx] = (
                            value_in_original_ctx
                        )

                # Also copy other important attributes from the original context
                for attr_name in [
                    "_provider",
                    "_model",
                    "_container",
                    "_current_step",
                    "_loop_iteration_index",
                    "_loop_step_name",
                ]:
                    if hasattr(context, attr_name):
                        attr_value = getattr(context, attr_name)
                        setattr(
                            new_enhanced_context_for_this_scope,
                            attr_name,
                            attr_value,
                        )

                # The context used internally by this DAGExecutor instance will be this new one.
                self._current_context = new_enhanced_context_for_this_scope
                logger.info(
                    f"Created/Replaced EnhancedContext for scope. Task ID: {task_id_for_new_context}. Connection map keys: {list(step_connections_for_current_scope.keys()) if step_connections_for_current_scope else 'empty'}"
                )

            except Exception as e:
                logger.error(f"Connection resolution failed: {e}", exc_info=True)
                raise ValueError(f"Pipeline connection resolution failed: {e}") from e
        else:  # Connections not used, or no resolver
            self._current_context = context  # Use the passed-in context directly

        # Setup for execution
        self._identify_parallel_groups(step_configs)
        self._step_timings.clear()

        tasks: Dict[str, asyncio.Task[PluginRunResult]] = {}

        try:
            while True:
                # Get ready steps from the DAGState
                ready_steps: List[StepConfig] = []
                for step in step_configs:
                    if self._state.is_step_ready(
                        step.name,
                        self._parsed_dependencies,
                        self._current_context.get_data()
                        if hasattr(self._current_context, "get_data")
                        else None,
                    ):
                        ready_steps.append(step)

                if not ready_steps and not tasks:
                    # No steps ready and no tasks running
                    remaining = self._state.get_remaining_steps()
                    if not remaining:
                        logger.info("Pipeline execution complete.")
                        break  # Finished
                    # Check for steps waiting on unmet conditional branches
                    waiting_on_condition: List[str] = []
                    for r_step_name in remaining:
                        for dep in self._parsed_dependencies.get(r_step_name, []):
                            if (
                                dep.is_conditional
                                and dep.step_name in self._state.completed_steps
                            ):
                                waiting_on_condition.append(r_step_name)
                                break
                    if waiting_on_condition:
                        logger.info(
                            f"Pipeline execution complete. Steps waiting on unmet conditions: {waiting_on_condition}"
                        )
                        # Mark these steps as skipped in the state
                        for skip_step in waiting_on_condition:
                            self._state.mark_step_skipped(skip_step)
                        break  # Normal completion, some branches not taken
                    logger.error(
                        f"Pipeline stalled unexpectedly. Remaining steps: {remaining}"
                    )
                    raise ValueError(f"Pipeline stalled. Remaining steps: {remaining}")

                # Start new tasks for ready steps
                for step in ready_steps:
                    # Mark step as running in state
                    self._state.mark_step_running(step.name)

                    # Check if this is a loop step
                    is_loop_step = (
                        hasattr(step, "loop_config") and step.loop_config is not None
                    )

                    if is_loop_step:
                        # Loop steps don't need a plugin instance
                        logger.info(
                            f"Step '{step.name}' is a loop step. Executing with _execute_loop."
                        )
                        task = asyncio.create_task(
                            self._execute_loop(self._current_context, step),
                            name=step.name,
                        )
                    else:
                        # Regular plugin execution
                        try:
                            # Get step-specific configuration
                            step_config_params = step.config or {}

                            # Use the registry's get_plugin method
                            plugin_instance = self._step_registry.get_plugin(
                                name=step.plugin, config=step_config_params
                            )

                        except Exception as init_error:
                            logger.error(
                                f"Failed to get or initialize plugin '{step.plugin}' for step '{step.name}': {init_error}",
                                exc_info=True,
                            )
                            self._state.mark_step_failed(step.name, init_error)
                            self._report_progress(step.name, "failed", init_error)
                            if step.fail_on_error:
                                raise DAGExecutionError(
                                    step.name, init_error
                                ) from init_error
                            continue  # Skip this step if initialization fails

                        logger.info(
                            f"Step '{step.name}' is a regular step. Executing with _run_with_retries."
                        )
                        task = asyncio.create_task(
                            self._run_with_retries(
                                plugin_instance, self._current_context, step
                            ),
                            name=step.name,
                        )
                    tasks[step.name] = task

                if not tasks:
                    # If no tasks could be created, avoid busy waiting
                    await asyncio.sleep(0.01)
                    continue

                # Wait for any task to complete
                done, _ = await asyncio.wait(
                    tasks.values(), return_when=asyncio.FIRST_COMPLETED
                )

                # Process completed tasks
                for task in done:
                    step_name = task.get_name()
                    try:
                        # Unpack result and artifacts
                        _, saved_artifacts = await task

                        # Only mark step as completed if it exists in our DAG state
                        if self._state.has_step(step_name):
                            self._state.mark_step_completed(step_name, saved_artifacts)
                            self._report_progress(
                                step_name, "completed", artifacts=saved_artifacts
                            )
                        else:
                            # This might be a sub-step from a composite plugin, ignore it
                            logger.debug(
                                f"Step '{step_name}' not found in DAG state, likely a sub-step from composite plugin"
                            )

                    except PluginSuspendedException as suspend_error:
                        logger.info(f"Step '{step_name}' suspended: {suspend_error}")
                        # State and suspend context already updated in _run_with_retries
                        # Continue processing other tasks

                    except PipelineSuspendedException as pipeline_suspend:
                        logger.info(
                            f"Pipeline suspended during step '{step_name}': {pipeline_suspend}"
                        )
                        # Re-raise to trigger checkpoint creation in finally block
                        raise

                    except DAGExecutionError as dag_error:
                        logger.error(
                            f"DAG execution error in step '{step_name}': {dag_error.error}"
                        )
                        if self._state.has_step(step_name):
                            self._state.mark_step_failed(step_name, dag_error.error)
                            self._report_progress(
                                step_name, "failed", dag_error.error, artifacts=[]
                            )
                        raise  # Propagate critical failures
                    except Exception as e:
                        logger.error(
                            f"Exception processing completed step '{step_name}': {str(e)}",
                            exc_info=True,
                        )
                        if self._state.has_step(step_name):
                            self._state.mark_step_failed(step_name, e)
                            self._report_progress(step_name, "failed", e, artifacts=[])
                            # Check fail_on_error for the original step config
                            original_step_config = next(
                                (s for s in step_configs if s.name == step_name), None
                            )
                            if (
                                original_step_config
                                and original_step_config.fail_on_error
                            ):
                                raise DAGExecutionError(
                                    step_name, e
                                ) from e  # Reraise if critical
                    finally:
                        del tasks[step_name]
        finally:
            # Mark execution as complete
            self._state.finish_execution()

            # Check if we need to create a checkpoint for suspended steps
            if self._suspend_context and self._suspend_context.suspended_steps:
                await self._create_suspension_checkpoint()

            # Validate connections were properly used
            if isinstance(context, EnhancedContext):
                warnings = context.validate_all_connections_used()
                for warning in warnings:
                    logger.warning(warning)

            # Generate summary and report progress
            self._print_summary()
            if self._progress_callback:
                self._report_summary_progress()

            # Propagate final context state back to original context
            if (
                hasattr(self._current_context, "get_data")
                and context is not self._current_context
            ):
                logger.info(
                    f"Final state propagation: Updating original context (id={id(context)}) with data from _current_context (id={id(self._current_context)})"
                )
                context.update(self._current_context.get_data())

                # Also propagate saved artifacts if the original context can hold them
                if hasattr(context, "get_saved_artifacts") and hasattr(
                    self._current_context, "get_saved_artifacts"
                ):
                    current_artifacts = self._current_context.get_saved_artifacts()
                    if hasattr(context, "set_saved_artifacts"):
                        context.set_saved_artifacts(current_artifacts)
                        logger.info(
                            f"Propagated {len(current_artifacts)} artifacts to original context."
                        )

            logger.info("Finished DAG execution.")

    async def _create_suspension_checkpoint(self) -> None:
        """Create checkpoint when all parallel steps have completed or suspended."""
        if not self._checkpoint_manager or not self._suspend_context:
            logger.warning(
                "Cannot create checkpoint: checkpoint manager or suspend context not available"
            )
            return

        # Check if all running steps are done (completed/failed/suspended)
        if self._state.running_steps:
            logger.info(
                f"Not creating checkpoint yet, still have running steps: {self._state.running_steps}"
            )
            return

        logger.info("Creating suspension checkpoint")

        try:
            task_id = getattr(self._current_context, "task_id", None)
            if not task_id:
                logger.error("Cannot create checkpoint: no task_id in context")
                return

            checkpoint_id = await self._checkpoint_manager.create_checkpoint(
                task_id=task_id,
                pipeline_id=getattr(self._current_context, "pipeline_id", "unknown"),
                dag_state=self._state,
                context=self._current_context,
                suspended_at_steps=self._suspend_context.suspended_steps,
                suspend_data=self._suspend_context.suspend_data,
                suspend_reasons=self._suspend_context.suspend_reasons,
            )

            logger.info(f"Created checkpoint: {checkpoint_id}")

            # Update task status to suspended
            if self._container:
                try:
                    task_manager = self._container.get_task_manager()
                    task_manager.update_task_status(task_id, "suspended")
                except Exception as e:
                    logger.warning(f"Failed to update task status to suspended: {e}")

            # Raise PipelineSuspendedException to signal suspension
            raise PipelineSuspendedException(
                message=f"Pipeline suspended at steps: {', '.join(self._suspend_context.suspended_steps)}",
                checkpoint_id=checkpoint_id,
                suspended_steps=self._suspend_context.suspended_steps,
            )

        except PipelineSuspendedException:
            # Re-raise pipeline suspension - this is expected
            raise
        except Exception as e:
            logger.error(f"Failed to create checkpoint: {e}", exc_info=True)
            raise

    async def resume_from_checkpoint(
        self,
        context: PipelineContext,
        steps: List[StepConfig],
        checkpoint_id: Optional[str] = None,
    ) -> None:
        """Resume pipeline execution from a checkpoint.

        Args:
            context: Pipeline context (will be populated from checkpoint)
            steps: Pipeline steps configuration
            checkpoint_id: Specific checkpoint to resume from (latest if None)
        """
        if not self._checkpoint_manager:
            raise ValueError("Checkpoint manager not configured")

        logger.info(f"Resuming from checkpoint: {checkpoint_id or 'latest'}")

        # Load checkpoint
        checkpoint = await self._checkpoint_manager.load_checkpoint(
            task_id=context.task_id, checkpoint_id=checkpoint_id
        )

        if not checkpoint:
            raise ValueError(f"Checkpoint not found: {checkpoint_id}")

        # Start resume process
        if not await self._checkpoint_manager.start_resume(checkpoint.checkpoint_id):
            raise RuntimeError("Another resume is already in progress")

        # Update task status to running
        if self._container and hasattr(context, "task_id"):
            try:
                task_manager = self._container.get_task_manager()
                task_manager.update_task_status(context.task_id, "running")
            except Exception as e:
                logger.warning(f"Failed to update task status to running: {e}")

        try:
            # Restore DAG state
            self._state = await self._checkpoint_manager.restore_dag_state(checkpoint)

            # Restore context
            await self._checkpoint_manager.restore_context(checkpoint, context)

            # Inject resume data for suspended steps
            for step_name in checkpoint.suspended_at_steps:
                resume_data_key = f"{step_name}_resume_data"
                if resume_data_key in context:
                    logger.info(f"Found resume data for step {step_name}")
                    # Mark step as resumed (back to running)
                    self._state.mark_step_resumed(step_name)

            # Continue execution
            await self.executeDAG(context, steps)

            # Complete checkpoint on successful resume
            await self._checkpoint_manager.complete_resume(checkpoint.checkpoint_id)

        except Exception as e:
            logger.error(f"Resume failed: {e}", exc_info=True)
            raise

    def _report_summary_progress(self) -> None:
        """Helper to send the final summary via progress callback."""
        if not self._progress_callback:
            return

        final_status = (
            StepStatus.COMPLETED if not self._state.failed_steps else StepStatus.FAILED
        )
        artifact_dir_path = None
        artifact_list = None

        # Attempt to get artifact details only on success
        if final_status == StepStatus.COMPLETED:
            if self._current_context and self._container:
                try:
                    task_id = self._current_context.task_id
                    artifact_manager = self._container.get_artifact_manager()
                    task_manager = self._container.get_task_manager()

                    # Get artifact directory path
                    artifact_dir = artifact_manager.get_task_dir(task_id)
                    artifact_dir_path = str(artifact_dir.resolve())

                    # Get list of generated artifacts
                    task_details = task_manager.get_task_details(task_id)
                    if task_details:
                        artifacts_dict = task_details.get("artifacts")
                        if artifacts_dict:
                            artifact_list = sorted(artifacts_dict.keys())
                        else:
                            artifact_list = []  # Explicitly empty list if no artifacts key/dict
                    else:
                        logger.warning(
                            f"Could not retrieve task details for task ID {task_id} to list artifacts for summary."
                        )

                except Exception as e:
                    logger.warning(
                        f"Failed to retrieve artifact details for summary report: {e}",
                        exc_info=True,
                    )
            else:
                logger.warning(
                    "Could not retrieve artifact details for summary: Context or Container not available."
                )

        # Send timing report as a special progress update
        self._progress_callback(
            StepProgress(
                step_name="pipeline_summary",
                status=final_status,
                error=None,  # Summary error isn't really applicable here
                start_time=self._state.start_time,
                end_time=self._state.end_time,
                artifact_dir_path=artifact_dir_path,  # Include artifact path
                artifact_list=artifact_list,  # Include artifact list
            )
        )

    def _print_summary(self) -> None:
        """Print execution summary (to debug log)."""
        if not self._steps:
            return

        summary = "\nPipeline Execution Summary:\n"
        summary += "=" * 60 + "\n"
        summary += f"{'Step':<30} {'Status':<10} {'Duration'}\n"
        summary += "-" * 60 + "\n"

        for step_name, step_state in self._state.step_states.items():
            status = step_state.status.upper()
            duration = "-"
            if step_state.start_time is not None:
                end_time = step_state.end_time or time.time()
                duration = f"{end_time - step_state.start_time:.2f}s"

            summary += f"{step_name:<30} {status:<10} {duration}\n"

        summary += "-" * 60 + "\n"
        execution_time = self._state.get_execution_time()
        summary += f"Total Duration: {execution_time:.2f}s\n"
        summary += f"Completed Steps: {len(self._state.completed_steps)}/{self._state.total_steps}\n"
        if self._state.failed_steps:
            summary += f"Failed Steps: {len(self._state.failed_steps)}\n"
        if self._state.skipped_steps:
            summary += f"Skipped Steps: {len(self._state.skipped_steps)}\n"

        # Only log at debug level
        logger.debug(summary)

    # The rest of the file (loop execution methods, etc.) stays the same
    # I'm showing only the changed methods above


# ---------------------------------------------------------------------------
# Local helper protocols / error types
# ---------------------------------------------------------------------------


# Define container protocol for type safety
class ContainerLike(Protocol):
    """Protocol for dependency containers used with DAGExecutor."""

    def get_step_registry(self) -> StepRegistry: ...

    def get_artifact_manager(self) -> Any: ...

    def get_task_manager(self) -> Any: ...
