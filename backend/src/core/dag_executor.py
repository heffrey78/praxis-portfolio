from typing import Dict, List, Set, Any, Callable, Optional, TYPE_CHECKING, Union, Tuple
import asyncio
import logging
from enum import Enum
from src.core.step_config import StepConfig, LoopConfig
from src.core.step_registry import StepRegistry
from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase
from dataclasses import dataclass
import os
import time
import re
from src.core.connections import ConnectionResolver, EnhancedContext
from src.core.pipeline_definition import PipelineDefinition
from pydantic import BaseModel # Import BaseModel

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer

logger = logging.getLogger(__name__)

class StepStatus(str, Enum):
    """Status of a pipeline step."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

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

class DAGExecutionError(Exception):
    """Error raised when a critical step fails."""
    def __init__(self, step_name: str, error: Exception):
        self.step_name = step_name
        self.error = error
        super().__init__(f"Step '{step_name}' failed: {str(error)}")

# Regex to parse conditional dependencies (step_name.true or step_name.false)
CONDITIONAL_DEP_REGEX = re.compile(r"^([a-zA-Z0-9_\-]+)\.(true|false)$", re.IGNORECASE)

@dataclass
class ParsedDependency:
    step_name: str
    is_conditional: bool = False
    required_outcome: Optional[bool] = None # True or False if conditional

class DAGExecutor:
    """Executes steps in dependency order with retries and partial execution support."""

    def __init__(self, container: Union["DependencyContainer", StepRegistry], max_workers: Optional[int] = None, use_connections: bool = True) -> None:
        """Initialize the DAG executor."""
        if isinstance(container, StepRegistry):
            self._step_registry = container
            self._container = None
        else:
            self._step_registry = container.get_step_registry()
            self._container = container
        
        self.max_workers = max_workers or min(32, (os.cpu_count() or 4))
        self._semaphore = asyncio.Semaphore(self.max_workers)
        self._progress_callback: Optional[Callable[[StepProgress], None]] = None
        self._completed_steps: Set[str] = set()
        self._failed_steps: Set[str] = set()
        self._total_steps = 0
        self._step_numbers: Dict[str, int] = {}
        self._parallel_groups: Dict[str, str] = {}
        self._step_timings: Dict[str, Dict[str, float]] = {}
        self._current_context: Optional[PipelineContext] = None
        self._start_time: Optional[float] = None
        self._end_time: Optional[float] = None
        self._steps: List[StepConfig] = []
        self._loop_states: Dict[str, Dict[str, Any]] = {}
        self._running_steps: Set[str] = set()
        self._step_outcomes: Dict[str, bool] = {} # Stores outcome of conditional plugins
        self._parsed_dependencies: Dict[str, List[ParsedDependency]] = {} # Stores parsed deps for each step
        self._use_connections: bool = use_connections
        self._connection_resolver = ConnectionResolver(self._step_registry) if use_connections else None

    def set_progress_callback(self, callback: Callable[[StepProgress], None]) -> None:
        """Set a callback to be called when step progress changes."""
        self._progress_callback = callback

    def _identify_parallel_groups(self, steps: List[StepConfig]) -> None:
        """Identify groups of steps that can run in parallel based on dependencies."""
        dependency_groups: Dict[str, List[str]] = {}
        
        # Group steps by their dependencies
        for step in steps:
            deps_key = ",".join(sorted(step.depends_on))
            if deps_key not in dependency_groups:
                dependency_groups[deps_key] = []
            dependency_groups[deps_key].append(step.name)
        
        # Assign group names to steps
        for deps_key, step_names in dependency_groups.items():
            if len(step_names) > 1:
                # Multiple steps with same dependencies = parallel group
                group_name = f"parallel_after_{deps_key.replace(',', '_')}" if deps_key else "initial_parallel"
                for step_name in step_names:
                    self._parallel_groups[step_name] = group_name
            else:
                # Single step = sequential
                self._parallel_groups[step_names[0]] = "sequential"

    def _report_progress(self, step_name: str, status: str, error: Optional[Exception] = None, artifacts: Optional[List[Any]] = None) -> None:
        """Report progress through the callback if one is set."""
        logger.info(f"Reporting progress for step '{step_name}': {status}")
        if self._progress_callback:
            current_time = time.time()
            
            if status == StepStatus.RUNNING:
                self._step_timings[step_name] = {"start": current_time}
            elif status in [StepStatus.COMPLETED, StepStatus.FAILED]:
                if step_name in self._step_timings:
                    self._step_timings[step_name]["end"] = current_time
                    
            progress = StepProgress(
                step_name=step_name,
                status=status,
                error=error,
                start_time=self._step_timings.get(step_name, {}).get("start"),
                end_time=self._step_timings.get(step_name, {}).get("end"),
                step_number=self._step_numbers.get(step_name),
                total_steps=self._total_steps,
                group_name=self._parallel_groups.get(step_name)
            )
            logger.info(f"Calling progress_callback for step '{step_name}'")
            self._progress_callback(progress)
            
            # Update task manager with step progress
            if self._container is not None:
                task_manager = self._container.get_task_manager()
                context = self._current_context
                if context and hasattr(context, "task_id"):
                    # Find the step configuration to get the plugin name
                    plugin_name = "unknown"
                    for step in self._steps:
                        if step.name == step_name:
                            plugin_name = step.plugin
                            break
                    
                    logger.info(f"Updating task manager for step '{step_name}', task '{context.task_id}'")
                    # Convert ArtifactInfo objects to dicts for JSON serialization
                    artifacts_dict_list = [a.__dict__ for a in artifacts] if artifacts else None
                    task_manager.update_step_progress(
                        task_id=context.task_id,
                        step_name=step_name,
                        status=status,
                        error=str(error) if error else None,
                        start_time=self._step_timings.get(step_name, {}).get("start"),
                        end_time=self._step_timings.get(step_name, {}).get("end"),
                        plugin=plugin_name,  # Add plugin name to step progress
                        artifacts=artifacts_dict_list # Pass artifacts
                    )
                else:
                    logger.warning(f"Cannot update task manager: context missing task_id")

    async def _run_with_retries(self, plugin: PluginBase, context: PipelineContext, step: StepConfig) -> Any:
        """Run a plugin with retries. Handles context update from returned model."""
        result = None
        plugin_output_model_instance: Optional[BaseModel] = None # To store the returned model
        try:
            async with self._semaphore:
                self._step_timings[step.name] = {"start": time.time()}
                
                if hasattr(context, "set_current_step"):
                    context.set_current_step(step.name)
                else:
                    context["_current_step"] = step.name
                
                if hasattr(context, "set_container") and self._container is not None:
                    context.set_container(self._container)
                
                # Prepare step inputs (EnhancedContext handles this)
                if isinstance(context, EnhancedContext):
                    _ = context.get_step_input(step.name) # Ensure inputs are pulled

                # ---> ADDED: Clear artifact list before running plugin <--- 
                if hasattr(context, '_saved_artifacts'):
                    logger.debug(f"Clearing saved artifact list in context before running step '{step.name}'")
                    context._saved_artifacts.clear()
                # ---> END ADDED <--- 

                # Run the plugin - it might modify context OR return a model
                plugin_output = await plugin.run(context)
                
                # --- Merge returned Pydantic model back into context --- 
                if isinstance(plugin_output, BaseModel):
                    # This now handles models returned by modern plugins AND the adapter
                    logger.debug(f"Plugin '{step.plugin}' returned a Pydantic model. Merging into context.")
                    try:
                        output_data = plugin_output.model_dump(exclude_unset=True)
                        logger.debug(f"Merging data from model: {output_data}")
                        if output_data:
                            context.update(output_data)
                            logger.debug(f"Context after merge: {context._data}")
                        else:
                            logger.debug("Returned model dump was empty, skipping context update.")
                    except Exception as merge_err:
                        logger.error(f"Failed to merge Pydantic output model into context for step '{step.name}': {merge_err}", exc_info=True)
                elif plugin_output is not None:
                     # Log if a non-None, non-BaseModel value was returned (unexpected)
                     logger.warning(f"Plugin '{step.plugin}' returned a non-BaseModel object: {type(plugin_output)}. Not merging.")
                # --- End Merge Logic --- 
                
                # Store step outputs if using enhanced context
                # The context now contains merged data from model + direct mutations
                if isinstance(context, EnhancedContext):
                    context.set_step_output(step.name, context._data)
                
                self._step_timings[step.name]["end"] = time.time()
                
                # --- Get saved artifacts from context ---
                saved_artifacts = []
                if hasattr(context, 'get_saved_artifacts'):
                    saved_artifacts = context.get_saved_artifacts()
                    logger.debug(f"Step '{step.name}' saved {len(saved_artifacts)} artifacts.")
                # --- End Get saved artifacts ---

            # --- Return the ACTUAL result from plugin.run AND saved artifacts ---
            return plugin_output, saved_artifacts
            # --- End Fix ---

        except Exception as e:
            self._step_timings[step.name]["end"] = time.time()
            logger.error(f"Step '{step.name}' failed: {str(e)}")
            
            if step.fail_on_error:
                raise DAGExecutionError(step.name, e)
            else:
                logger.warning(f"Non-critical step '{step.name}' failed: {str(e)}")
                # Return a default tuple to prevent unpacking errors
                return None, [] 

    def _get_ready_steps(self) -> List[StepConfig]:
        """Get steps whose direct non-conditional dependencies are met."""
        return [
            step for step in self._steps
            if step.name not in self._completed_steps
            and step.name not in self._failed_steps
            and step.name not in self._running_steps
            and all(
                dep.step_name in self._completed_steps 
                for dep in self._parsed_dependencies.get(step.name, []) 
                if not dep.is_conditional
            )
        ]

    def _parse_dependency(self, dep_str: str) -> ParsedDependency:
        """Parses a dependency string into a ParsedDependency object."""
        match = CONDITIONAL_DEP_REGEX.match(dep_str)
        if match:
            step_name, outcome_str = match.groups()
            return ParsedDependency(
                step_name=step_name,
                is_conditional=True,
                required_outcome=outcome_str.lower() == 'true'
            )
        else:
            return ParsedDependency(step_name=dep_str)

    def _build_and_validate_graph(self, steps: List[StepConfig]) -> None:
        """Build dependency graph, parse dependencies, validate structure and plugins."""
        graph: Dict[str, List[str]] = {}
        self._parsed_dependencies.clear()
        step_names = {step.name for step in steps}

        for step in steps:
            parsed_deps = [self._parse_dependency(dep) for dep in step.depends_on]
            self._parsed_dependencies[step.name] = parsed_deps
            
            # Build graph using only the base step names for cycle detection
            graph[step.name] = [p_dep.step_name for p_dep in parsed_deps]

            # Validate dependencies and plugin existence
            for p_dep in parsed_deps:
                if p_dep.step_name not in step_names:
                    raise ValueError(f"Unknown step dependency '{p_dep.step_name}' referenced in step '{step.name}'")
            
            try:
                self._step_registry.getPlugin(step.plugin)
            except ValueError as e:
                 # Allow conditional steps to potentially fail later if branch isn't taken
                 # But critical steps must have valid plugins if their branch is taken
                 pass # Validation moved to runtime check before execution

        # Check for cycles in the base graph
        if self._has_cycle(graph):
            raise ValueError("Pipeline contains circular dependencies")

    def _has_cycle(self, graph: Dict[str, List[str]]) -> bool:
        """Detect cycles in the dependency graph using DFS."""
        visited = set()
        rec_stack = set()

        def dfs(node: str) -> bool:
            if node in rec_stack:
                return True
            if node in visited:
                return False

            visited.add(node)
            rec_stack.add(node)

            for neighbor in graph[node]:
                if dfs(neighbor):
                    return True

            rec_stack.remove(node)
            return False

        for node in graph:
            if node not in visited:
                if dfs(node):
                    return True
        return False

    def _validate_steps(self, steps: List[StepConfig]) -> None:
        """Validate step dependencies and plugins."""
        # Build set of all step names for O(1) lookup
        step_names = {step.name for step in steps}
        
        # Validate each step's dependencies and plugin
        for step in steps:
            # Check that all dependencies exist
            for dep in step.depends_on:
                if dep not in step_names:
                    raise ValueError(f"Unknown step dependency '{dep}' referenced in step '{step.name}'")
            
            # Verify plugin exists
            try:
                self._step_registry.getPlugin(step.plugin)
            except ValueError as e:
                if step.fail_on_error:
                    raise ValueError(f"Unknown plugin '{step.plugin}' referenced in step '{step.name}'")
                logger.warning(f"Plugin '{step.plugin}' not found for step '{step.name}', but fail_on_error is False")
        
        # Check for cycles
        graph = self._build_and_validate_graph(steps)
        if self._has_cycle(graph):
            raise ValueError("Pipeline contains circular dependencies")

    async def _execute_loop(self, context: PipelineContext, step: StepConfig) -> None:
        """Run a loop step."""
        logger.info(f"Entering _execute_loop for step: {step.name}")
        try:
            # Clone the context for isolation
            loop_context = context.copy()
            
            if not hasattr(step, 'loop_config') or step.loop_config is None:
                logger.error(f"Loop step {step.name} missing loop_config")
                raise ValueError(f"Loop step {step.name} is missing loop configuration")
                
            # Extract loop configuration
            loop_config = step.loop_config
            logger.info(f"Loop config for {step.name}: {loop_config.__dict__ if hasattr(loop_config, '__dict__') else 'not available'}")
            
            # Add step name to the list of running steps during the loop
            self._running_steps.add(step.name)
            self._report_progress(step.name, "running")
            
            # Track if any iteration failed
            any_iteration_failed = False
            
            # Handle different loop types:
            # 1. Collection-based: iterate over a collection
            # 2. Count-based: fixed number of iterations
            # 3. Condition-based: loop until a condition is met
            
            # Determine if this is a condition-based loop
            is_condition_based = loop_config.condition is not None
            
            if is_condition_based:
                await self._execute_condition_based_loop(context, step, loop_context, loop_config)
            else:
                # Collection or count-based loop
                # Get items to iterate over
                items = []
                if loop_config.collection:
                    logger.info(f"Getting collection from context: {loop_config.collection}")
                    items = context.get(loop_config.collection, [])
                    logger.info(f"Collection items count: {len(items)} - First few: {items[:3] if len(items) > 0 else 'empty'}")
                
                if not items and loop_config.count:
                    logger.info(f"Using count-based iteration: {loop_config.count}")
                    items = list(range(loop_config.count))
                    
                if not items:
                    logger.warning(f"No items to iterate over in loop step {step.name}")
                    self._report_progress(step.name, "completed")
                    return
                    
                # Execute loop body for each item
                for i, item in enumerate(items):
                    logger.info(f"Starting loop iteration {i+1}/{len(items)} for step {step.name}")
                    
                    # --- Corrected Context Handling for Iteration ---
                    # Create a copy of the loop context for this specific iteration
                    iteration_context = loop_context.copy()
                    
                    # Set the current item in the iteration context
                    if loop_config.item_name:
                        logger.info(f"Setting item '{loop_config.item_name}' to: {item} in iteration context")
                        iteration_context[loop_config.item_name] = item
                        
                    # Set the current iteration index if needed
                    if loop_config.index_name:
                        logger.info(f"Setting index '{loop_config.index_name}' to: {i} in iteration context")
                        iteration_context[loop_config.index_name] = i
                        
                    # Set the internal loop index for artifact naming
                    iteration_context._loop_iteration_index = i
                    # --- End Corrected Context Handling ---
                        
                    try:
                        logger.info(f"Executing body steps for iteration {i+1} of {step.name}")
                        # Create a new executor for each iteration
                        # --- Refactor: Use a separate executor for loop body ---
                        # Pass the registry or container reference from the parent
                        executor_arg: Union["DependencyContainer", StepRegistry]
                        if self._container:
                             executor_arg = self._container
                        elif self._step_registry:
                             executor_arg = self._step_registry
                        else:
                             # This case should ideally not happen if parent is initialized correctly
                             raise RuntimeError("DAGExecutor has no registry or container reference to pass to loop body executor")
                        
                        body_executor = DAGExecutor(executor_arg, self.max_workers, use_connections=self._use_connections) # Use parent settings
                        # Propagate the progress callback to the body executor
                        if self._progress_callback:
                             body_executor.set_progress_callback(self._progress_callback)
                        # --- End Refactor ---
                        
                        # Execute body using the NEW executor and iteration-specific context
                        await body_executor.executeDAG(iteration_context, loop_config.body)
                        logger.info(f"Completed iteration {i+1} of {step.name}")
                    except Exception as e:
                        logger.error(f"Error in loop iteration {i+1} for {step.name}: {str(e)}")
                        any_iteration_failed = True
                        if loop_config.fail_fast:
                            logger.warning(f"Fail-fast enabled, stopping loop execution for {step.name}")
                            raise
                        
                    # Optional delay between iterations
                    if loop_config.delay and i < len(items) - 1:
                        logger.info(f"Delaying {loop_config.delay}ms before next iteration")
                        await asyncio.sleep(loop_config.delay / 1000)
                
                # Update the parent context with loop results if needed
                if loop_config.result_name:
                    logger.info(f"Setting loop results to: {loop_config.result_name}")
                    results = loop_context.get(loop_config.result_name)
                    context[loop_config.result_name] = results
                
            # --- Add: Merge final loop_context state back to parent context ---
            # This ensures mutations made within the loop (like updating 'answers') 
            # are reflected in the context seen by subsequent steps.
            # We merge carefully, only updating keys that were present in loop_context.
            # Avoid overwriting parent context keys not touched by the loop.
            # This assumes loop_context holds the final state after all iterations.
            # Note: This merges the *entire* loop_context state. If finer control is needed,
            # the loop logic would need to explicitly return only the intended outputs.
            logger.debug(f"Merging final loop context state back into parent context for loop '{step.name}'")
            context.update(loop_context._data)
            # --- End Add ---

            # Mark the step as completed or failed based on iterations
            if any_iteration_failed:
                logger.warning(f"Some iterations failed in loop step {step.name}")
                self._report_progress(step.name, "failed", 
                                     ValueError("One or more loop iterations failed"))
            else:
                logger.info(f"All iterations completed successfully for {step.name}")
                self._report_progress(step.name, "completed")
                self._completed_steps.add(step.name) # Mark loop step as completed in main executor state
                
        except Exception as e:
            logger.error(f"Error executing loop step {step.name}: {str(e)}")
            self._report_progress(step.name, "failed", e)
            self._failed_steps.add(step.name) # Mark loop step as failed in main executor state
            raise
        finally:
            # Remove from running steps list
            self._running_steps.discard(step.name)
            
    async def _execute_condition_based_loop(
        self, 
        parent_context: PipelineContext,
        step: StepConfig, 
        loop_context: PipelineContext,
        loop_config: LoopConfig
    ) -> None:
        """Handles loops driven by a condition."""
        loop_counter = 0
        max_iterations = loop_config.max_iterations
        # loop_results = {} # Removed - results are accumulated directly in loop_context
        
        while loop_counter < max_iterations:
            logger.info(f"Starting condition-based loop iteration {loop_counter + 1}/{max_iterations} for step {step.name}")
            
            # Re-evaluate the condition using the *current* loop_context
            condition_value = loop_context.get(loop_config.condition)
            if not condition_value:
                logger.info(f"Condition '{loop_config.condition}' is false. Exiting loop.")
                break

            # Prepare context for *this specific iteration*
            iteration_context = loop_context.copy() 
            # --- Add loop index to context for artifact naming ---
            iteration_context._loop_iteration_index = loop_counter
            # --- End Add ---
            
            try:
                # --- Refactor: Use separate executor for loop body --- 
                executor_arg: Union["DependencyContainer", StepRegistry]
                if self._container:
                     executor_arg = self._container
                elif self._step_registry:
                     executor_arg = self._step_registry
                else:
                     raise RuntimeError("DAGExecutor has no registry or container reference to pass to loop body executor")
                
                body_executor = DAGExecutor(executor_arg, self.max_workers, use_connections=self._use_connections) # Use parent settings
                if self._progress_callback:
                     body_executor.set_progress_callback(self._progress_callback)
                # --- End Refactor ---
                
                # Execute body steps with the iteration-specific context using the NEW executor
                await body_executor.executeDAG(iteration_context, loop_config.body)
                
                # Update the main loop_context with results from the iteration context
                # This allows the condition to be re-evaluated based on body step outputs
                loop_context.update(iteration_context._data) 
                
            except Exception as e:
                logger.error(f"Error in condition-based loop iteration {loop_counter + 1} for {step.name}: {e}", exc_info=True)
                if loop_config.fail_fast:
                    raise
                # Otherwise, log and continue (or maybe break? depends on desired behavior)
                # For now, we continue to potentially meet the exit condition later
                # but mark the overall loop step as failed eventually.
                self._failed_steps.add(step.name) # Mark the parent loop step as failed
            
            loop_counter += 1

        if loop_counter >= max_iterations:
            logger.warning(f"Loop '{step.name}' reached max iterations ({max_iterations}).")

        # Store collected results if configured
        if loop_config.result_name:
            # parent_context[loop_config.result_name] = loop_results # Removed
            # The parent context update now happens in _execute_loop after this returns
            # Ensure the result is actually in loop_context if needed
            if loop_config.result_name not in loop_context:
                 logger.warning(f"Loop '{step.name}' specified result_name '{loop_config.result_name}' but it was not found in the final loop context.")
            # The update in _execute_loop will handle transferring it.
            pass # Handled by merge in _execute_loop
            
    def _build_pipeline_definition(self, steps: List[StepConfig]) -> PipelineDefinition:
        """Build a PipelineDefinition object from a list of StepConfig objects."""
        return PipelineDefinition(
            id="temporary-pipeline",
            name="Temporary Pipeline",
            description="Temporary pipeline for connection resolution",
            params=[],
            steps=steps
        )

    async def executeDAG(self, context: PipelineContext, steps: List[StepConfig] | Dict[str, Any]) -> None:
        """Execute steps in dependency order with retries and partial execution support."""
        # Convert dictionary to StepConfig list if needed
        if isinstance(steps, dict):
            # Simplified conversion - assumes basic structure
            step_configs = [
                StepConfig(name=name, plugin=config.get("plugin", ""), depends_on=config.get("depends_on", []))
                for name, config in steps.items()
            ]
        else:
            step_configs = steps
            
        # Store current context and steps
        self._current_context = context
        self._steps = step_configs # Store original list
        self._completed_steps.clear()
        self._failed_steps.clear()
        self._running_steps.clear()
        self._step_outcomes.clear() # Clear outcomes for new run
        
        # Resolve connections if enabled
        if self._use_connections and self._connection_resolver:
            try:
                # Build pipeline definition from steps for resolver
                pipeline_def = self._build_pipeline_definition(step_configs)
                connection_map = self._connection_resolver.resolve_connections(pipeline_def)
                
                # Group connections by target step
                step_connections: Dict[str, Dict[str, Tuple[str, str]]] = {}
                for (target_step, target_field), (source_step, source_field) in connection_map.items():
                    if target_step not in step_connections:
                        step_connections[target_step] = {}
                    step_connections[target_step][target_field] = (source_step, source_field)
                
                # Create enhanced context with connection map if needed
                if not isinstance(context, EnhancedContext):
                    # Get artifact_manager from the original context
                    artifact_manager = getattr(context, "artifact_manager", None)
                    if artifact_manager is None:
                        # This shouldn't happen if context is properly initialized
                        raise ValueError("Original PipelineContext is missing artifact_manager")
                    
                    enhanced_context = EnhancedContext(
                        task_id=getattr(context, "task_id", "unknown"), # Get task_id correctly
                        connection_map=step_connections,
                        artifact_manager=artifact_manager 
                    )
                    # Copy existing context data to enhanced context
                    for key in list(context._data.keys()):
                        enhanced_context[key] = context._data[key]
                    
                    # Replace the context with the enhanced version
                    # --- Problem: This replaces the reference locally, caller doesn't see changes --- 
                    # context = enhanced_context 
                    # Store the enhanced context internally if needed, but run plugins with original context
                    self._current_context = enhanced_context 
                    logger.info("Created EnhancedContext with connection map, stored internally.")
                else:
                    # If it's already an EnhancedContext, ensure self._current_context points to it
                    self._current_context = context 

            except Exception as e:
                logger.error(f"Connection resolution failed: {e}")
                logger.exception(e)
                # Re-raise the exception to halt execution
                raise ValueError(f"Pipeline connection resolution failed: {e}") from e
        
        # Build graph, parse dependencies, and perform initial validation
        try:
             self._build_and_validate_graph(step_configs)
        except ValueError as e:
             logger.error(f"Pipeline validation failed: {e}")
             raise
            
        self._total_steps = len(step_configs)
        self._step_numbers = {step.name: i + 1 for i, step in enumerate(step_configs)}
        self._identify_parallel_groups(step_configs)
        self._step_timings.clear()
        
        # Log steps...
        
        self._start_time = time.time()
        tasks: Dict[str, asyncio.Task] = {}
        
        try:
            while True:
                # Identify steps whose non-conditional deps are met
                potentially_ready = self._get_ready_steps()
                
                ready_steps = []
                for step in potentially_ready:
                    # Now check conditional dependencies
                    all_deps_met = True
                    for p_dep in self._parsed_dependencies.get(step.name, []):
                        if p_dep.is_conditional:
                             # Check if parent step finished and outcome matches
                             parent_name = p_dep.step_name
                             if parent_name not in self._completed_steps:
                                  all_deps_met = False
                                  break # Parent not done
                             if parent_name not in self._step_outcomes:
                                 logger.error(f"Conditional step '{parent_name}' completed but outcome not recorded!")
                                 all_deps_met = False
                                 break # Outcome missing (shouldn't happen)
                             if self._step_outcomes[parent_name] != p_dep.required_outcome:
                                 all_deps_met = False
                                 # Don't break here, just mark as not ready due to outcome mismatch
                                 # We might still run other ready steps
                        # Non-conditional deps already checked by _get_ready_steps
                    
                    if all_deps_met:
                        ready_steps.append(step)
                
                if not ready_steps and not tasks:
                    # No steps ready and no tasks running
                    remaining = set(s.name for s in step_configs) - self._completed_steps - self._failed_steps
                    if remaining:
                         # Identify steps waiting on unmet conditional branches
                         waiting_on_condition = []
                         
                         # --- Reverted: Removed Filtering Logic --- 
                         # top_level_step_names = {s.name for s in step_configs}
                         # filtered_completed = self._completed_steps.intersection(top_level_step_names)
                         # filtered_failed = self._failed_steps.intersection(top_level_step_names)
                         # remaining = top_level_step_names - filtered_completed - filtered_failed 
                         # logger.debug(f"Stall Check - ... ") # Removed logs
                         # --- End Reverted ---
                         
                         # Check if remaining is empty
                         if not remaining:
                             logger.info("Pipeline execution complete (stall check).")
                             break # Finished
                             
                         for r_step_name in remaining:
                             for dep in self._parsed_dependencies.get(r_step_name, []):
                                 if dep.is_conditional and dep.step_name in self._completed_steps:
                                     waiting_on_condition.append(r_step_name)
                                     break
                         if waiting_on_condition:
                              logger.info(f"Pipeline execution complete. Steps waiting on unmet conditions: {waiting_on_condition}")
                              break # Normal completion, some branches not taken
                         else:
                             # Pipeline stalled - Use original remaining set for error message
                             logger.error(f"Stall Check: Completed={self._completed_steps}, Failed={self._failed_steps}, Remaining={remaining}")
                             logger.error(f"Pipeline stalled unexpectedly. Remaining steps: {remaining}")
                             raise ValueError(f"Pipeline stalled. Remaining steps: {remaining}") 
                    else: # No remaining steps
                         logger.info("Pipeline execution complete (no remaining steps).")
                    break # Finished
                
                # Start new tasks for ready steps
                for step in ready_steps:
                    # Get plugin CLASS from registry using the new method
                    # ... (try/except block for get_plugin_class removed as instantiation handles errors)
                         
                    # Instantiate the plugin using the registry method, which handles adapters
                    try:
                        # Get step-specific configuration from the correct attribute
                        step_config_params = step.config or {} # Use step.config

                        # Use the registry's get_plugin method
                        # NOTE: For loop steps, the instance is primarily needed inside _execute_loop
                        # to potentially get requirements/outputs, but the core loop logic controls execution.
                        # Instantiating here ensures validation but might be slightly redundant if _execute_loop re-fetches.
                        # Let's keep instantiation here for consistency for now.
                        plugin_instance = self._step_registry.get_plugin(
                            name=step.plugin, 
                            config=step_config_params
                        )
                        
                    except Exception as init_error:
                        logger.error(f"Failed to get or initialize plugin '{step.plugin}' for step '{step.name}': {init_error}", exc_info=True)
                        self._failed_steps.add(step.name)
                        self._report_progress(step.name, "failed", init_error)
                        if step.fail_on_error:
                            raise DAGExecutionError(step.name, init_error)
                        continue # Skip this step if initialization fails

                    # Remove the old task_data structure
                    # task_data = {
                    #     "plugin": plugin_instance,
                    #     "step": step,
                    #     "context": context,  # Pass the main context
                    #     "result": None,
                    #     "task_id": current_task_id # Add task_id if available
                    # }

                    self._running_steps.add(step.name)
                    self._report_progress(step.name, "running")
                    
                    # --- Restored Loop Handling ---
                    is_loop_step = hasattr(step, 'loop_config') and step.loop_config is not None
                    if is_loop_step:
                         # Call the dedicated loop execution method
                         logger.info(f"Step '{step.name}' is a loop step. Executing with _execute_loop.")
                         task = asyncio.create_task(
                             self._execute_loop(context, step),
                             name=step.name # Use step.name for task name consistency
                         )
                    else:
                         # Create asyncio task to run the regular plugin step
                         logger.info(f"Step '{step.name}' is a regular step. Executing with _run_with_retries.")
                         task = asyncio.create_task(
                             self._run_with_retries(plugin_instance, context, step),
                             name=step.name # Use step.name for task name consistency
                         )
                    # --- End Restored Loop Handling ---
                    tasks[step.name] = task
                
                if not tasks:
                    # If no tasks could be created (e.g., all ready steps had plugin errors)
                    if not self._completed_steps and not self._failed_steps:
                         # Check if we never started, maybe all initial steps failed plugin check
                         pass # Allow loop to potentially break above if remaining exist
                    elif not ready_steps and not (set(s.name for s in step_configs) - self._completed_steps - self._failed_steps):
                         break # All done or failed
                    # Avoid busy-waiting if no tasks are running and none can be started
                    await asyncio.sleep(0.01)
                    continue 
                    
                # Wait for any task to complete
                done, pending = await asyncio.wait(
                    tasks.values(),
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # Process completed tasks
                for task in done:
                    step_name = task.get_name()
                    # Check if the step is in the running set before removing
                    if step_name in self._running_steps:
                        self._running_steps.remove(step_name) # Remove from running set
                    else:
                        # Log a warning if the step was expected but not found, might indicate an issue
                        logger.warning(f"Attempted to remove step '{step_name}' from running steps, but it was not found.")
                    try:
                        # Unpack result and artifacts
                        task_result, saved_artifacts = await task
                        self._completed_steps.add(step_name)
                        
                        # Check if the completed step was a conditional plugin and store its outcome
                        original_step_config = next((s for s in step_configs if s.name == step_name), None)
                        if original_step_config and original_step_config.plugin == "condition_if":
                             if isinstance(task_result, bool):
                                 self._step_outcomes[step_name] = task_result
                                 logger.info(f"Stored outcome for conditional step '{step_name}': {task_result}")
                             else:
                                 # This indicates an issue with the ConditionIfPlugin's run method signature
                                 logger.error(f"Conditional step '{step_name}' did not return a boolean value! Got: {type(task_result)}")
                                 # Treat as failure? Or default outcome?
                                 self._failed_steps.add(step_name)
                                 self._report_progress(step_name, "failed", TypeError("Conditional plugin did not return boolean"))
                                 if original_step_config.fail_on_error:
                                      raise DAGExecutionError(step_name, TypeError("Conditional plugin did not return boolean"))
                        else:
                             # Pass saved artifacts to report_progress
                             self._report_progress(step_name, "completed", artifacts=saved_artifacts)
                             
                    except DAGExecutionError as dag_error:
                        logger.error(f"DAG execution error in step '{step_name}': {dag_error.error}")
                        self._failed_steps.add(step_name)
                        # Pass empty artifacts list on failure
                        self._report_progress(step_name, "failed", dag_error.error, artifacts=[])
                        raise # Propagate critical failures
                    except Exception as e:
                        logger.error(f"Exception processing completed step '{step_name}': {str(e)}", exc_info=True)
                        self._failed_steps.add(step_name)
                        # Pass empty artifacts list on failure
                        self._report_progress(step_name, "failed", e, artifacts=[])
                        # Check fail_on_error for the original step config
                        original_step_config = next((s for s in step_configs if s.name == step_name), None)
                        if original_step_config and original_step_config.fail_on_error:
                             raise DAGExecutionError(step_name, e) # Reraise if critical
                    finally:
                        del tasks[step_name]
        finally:
            # Validate connections were properly used
            if isinstance(context, EnhancedContext):
                warnings = context.validate_all_connections_used()
                for warning in warnings:
                    logger.warning(warning)
            
            # Cleanup, summary reporting etc.
            self._end_time = time.time()
            self._print_summary() # Use internal summary method
            # Ensure callback gets final summary if used
            if self._progress_callback:
                self._report_summary_progress()
                
    def _report_summary_progress(self) -> None:
        """Helper to send the final summary via progress callback."""
        if not self._progress_callback:
            return
            
        final_status = StepStatus.COMPLETED if not self._failed_steps else StepStatus.FAILED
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
                            artifact_list = [] # Explicitly empty list if no artifacts key/dict
                    else:
                        logger.warning(f"Could not retrieve task details for task ID {task_id} to list artifacts for summary.")
                        
                except Exception as e:
                    logger.warning(f"Failed to retrieve artifact details for summary report: {e}", exc_info=True)
            else:
                 logger.warning("Could not retrieve artifact details for summary: Context or Container not available.")

        # Send timing report as a special progress update
        self._progress_callback(StepProgress(
            step_name="pipeline_summary",
            status=final_status, 
            error=None, # Summary error isn't really applicable here
            start_time=self._start_time,
            end_time=self._end_time,
            artifact_dir_path=artifact_dir_path, # Include artifact path
            artifact_list=artifact_list          # Include artifact list
        ))

    def _print_summary(self) -> None:
        """Print execution summary (to debug log)."""
        if not self._steps:
            return

        summary = "\nPipeline Execution Summary:\n"
        summary += "=" * 60 + "\n"
        summary += f"{'Step':<30} {'Status':<10} {'Duration'}\n"
        summary += "-" * 60 + "\n"

        for step in self._steps:
            status = "COMPLETED" if step.name in self._completed_steps else "FAILED" if step.name in self._failed_steps else "SKIPPED"
            duration = "-"
            if step.name in self._step_timings:
                start = self._step_timings[step.name].get("start", 0)
                end = self._step_timings[step.name].get("end", start)
                duration = f"{end - start:.2f}s"
            
            summary += f"{step.name:<30} {status:<10} {duration}\n"

        summary += "-" * 60 + "\n"
        pipeline_duration = self._end_time - self._start_time if self._end_time and self._start_time else 0
        summary += f"Total Duration: {pipeline_duration:.2f}s\n"
        summary += f"Completed Steps: {len(self._completed_steps)}/{len(self._steps)}\n"
        if self._failed_steps:
            summary += f"Failed Steps: {len(self._failed_steps)}\n"

        # Only log at debug level
        logger.debug(summary)
        
        # NOTE: Artifact details logging removed from here, now handled by _report_summary_progress callback
