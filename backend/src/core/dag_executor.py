from typing import Dict, List, Set, Any, Callable, Optional, TYPE_CHECKING, Union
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

class DAGExecutionError(Exception):
    """Error raised when a critical step fails."""
    def __init__(self, step_name: str, error: Exception):
        self.step_name = step_name
        self.error = error
        super().__init__(f"Step '{step_name}' failed: {str(error)}")

class DAGExecutor:
    """Executes steps in dependency order with retries and partial execution support."""

    def __init__(self, container: Union["DependencyContainer", StepRegistry], max_workers: Optional[int] = None) -> None:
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

    def _report_progress(self, step_name: str, status: str, error: Optional[Exception] = None) -> None:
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
                    task_manager.update_step_progress(
                        task_id=context.task_id,
                        step_name=step_name,
                        status=status,
                        error=str(error) if error else None,
                        start_time=self._step_timings.get(step_name, {}).get("start"),
                        end_time=self._step_timings.get(step_name, {}).get("end"),
                        plugin=plugin_name  # Add plugin name to step progress
                    )
                else:
                    logger.warning(f"Cannot update task manager: context missing task_id")

    async def _run_with_retries(self, plugin: PluginBase, context: PipelineContext, step: StepConfig) -> None:
        """Run a plugin with retries."""
        try:
            async with self._semaphore:
                # Still record timing but don't report status (already reported in executeDAG)
                self._step_timings[step.name] = {"start": time.time()}
                
                # Set current step in context for progress tracking
                if hasattr(context, "set_current_step"):
                    context.set_current_step(step.name)
                else:
                    # Fallback if set_current_step doesn't exist
                    context["_current_step"] = step.name
                
                # Set container reference in context if available
                if hasattr(context, "set_container") and self._container is not None:
                    context.set_container(self._container)
                
                await plugin.run(context)
                
                self._step_timings[step.name]["end"] = time.time()
        except Exception as e:
            self._step_timings[step.name]["end"] = time.time()
            # Still report the error for logging purposes, but actual status will be updated in executeDAG
            logger.error(f"Step '{step.name}' failed: {str(e)}")
            
            if step.fail_on_error:
                raise DAGExecutionError(step.name, e)
            else:
                logger.warning(f"Non-critical step '{step.name}' failed: {str(e)}")

    def _get_ready_steps(self, steps: List[StepConfig]) -> List[StepConfig]:
        """Get steps that are ready to execute (all dependencies completed)."""
        return [
            step for step in steps
            if step.name not in self._completed_steps
            and step.name not in self._failed_steps
            and all(dep in self._completed_steps for dep in step.depends_on)
        ]

    def _build_graph(self, steps: List[StepConfig] | Dict[str, Any]) -> Dict[str, List[str]]:
        """Build a dependency graph from step configurations."""
        graph: Dict[str, List[str]] = {}
        
        # Convert dictionary to StepConfig list if needed
        if isinstance(steps, dict):
            step_configs = [
                StepConfig(
                    name=name,
                    plugin=config["plugin"],
                    depends_on=config.get("depends_on", []),
                    fail_on_error=config.get("fail_on_error", True)
                )
                for name, config in steps.items()
            ]
        else:
            step_configs = steps
            
        for step in step_configs:
            graph[step.name] = step.depends_on
        return graph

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
        graph = self._build_graph(steps)
        if self._has_cycle(graph):
            raise ValueError("Pipeline contains circular dependencies")

    async def _execute_loop(self, context: PipelineContext, step: StepConfig) -> None:
        """Execute a loop step."""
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
                    
                    # Set the current item in the loop context
                    if loop_config.item_name:
                        logger.info(f"Setting item '{loop_config.item_name}' to: {item}")
                        loop_context[loop_config.item_name] = item
                        
                    # Set the current iteration index if needed
                    if loop_config.index_name:
                        logger.info(f"Setting index '{loop_config.index_name}' to: {i}")
                        loop_context[loop_config.index_name] = i
                        
                    # Create a new executor for each iteration
                    local_executor = DAGExecutor(self._step_registry)
                    local_executor.set_progress_callback(self._progress_callback)
                    
                    try:
                        logger.info(f"Executing body steps for iteration {i+1} of {step.name}")
                        await local_executor.executeDAG(loop_context, loop_config.body)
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
                
            # Mark the step as completed or failed based on iterations
            if any_iteration_failed:
                logger.warning(f"Some iterations failed in loop step {step.name}")
                self._report_progress(step.name, "failed", 
                                     ValueError("One or more loop iterations failed"))
            else:
                logger.info(f"All iterations completed successfully for {step.name}")
                self._report_progress(step.name, "completed")
                
        except Exception as e:
            logger.error(f"Error executing loop step {step.name}: {str(e)}")
            self._report_progress(step.name, "failed", e)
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
        """Execute a loop that's based on a condition.
        
        Args:
            parent_context: The parent pipeline context
            step: The step configuration
            loop_context: A copy of the context for loop iterations
            loop_config: The loop configuration
        """
        logger.info(f"Executing condition-based loop for step {step.name} with condition: {loop_config.condition}")
        
        # Set current step in context
        if hasattr(loop_context, "set_current_step"):
            loop_context.set_current_step(step.name)
        else:
            # Fallback if set_current_step doesn't exist
            loop_context["_current_step"] = step.name
            
        # Set up condition evaluation
        iterations = 0
        max_iterations = loop_config.max_iterations
        any_iteration_failed = False
        
        # Initialize loop state in the context
        loop_context["loop_state"] = {
            "iterations": iterations,
            "variables": {}
        }
        
        # Check if we need a loop_controller plugin to evaluate the condition
        # The loop_controller plugin is used when the step's plugin is "loop_controller"
        use_loop_controller = step.plugin == "loop_controller"
        loop_controller = None
        
        if use_loop_controller:
            # Get the loop_controller plugin from the registry
            try:
                loop_controller = self._step_registry.getPlugin("loop_controller")
            except Exception as e:
                logger.error(f"Error getting loop_controller plugin: {str(e)}")
                raise ValueError(f"Loop condition '{loop_config.condition}' specified but loop_controller plugin not found")
        
        # Track loop completion status
        loop_completed = False
        
        # Execute the loop until the condition is met or max iterations reached
        while iterations < max_iterations and not loop_completed:
            iterations += 1
            loop_context["loop_state"]["iterations"] = iterations
            
            logger.info(f"Starting loop iteration {iterations} for conditional loop {step.name}")
            
            # Evaluate completion condition if condition is defined
            if use_loop_controller and loop_controller is not None:
                # Let the loop_controller plugin evaluate the condition
                try:
                    logger.info(f"Running loop_controller to evaluate condition")
                    # Make sure the loop controller has the condition
                    if hasattr(loop_controller, 'cfg') and loop_config.condition is not None:
                        # Setting the condition on the plugin's config if possible
                        # This is done safely with checks to avoid type errors
                        try:
                            if hasattr(loop_controller.cfg, 'condition'):
                                loop_controller.cfg.condition = loop_config.condition  # type: ignore
                        except (AttributeError, TypeError):
                            # If we can't set it directly, log and continue
                            logger.warning(f"Could not set condition on loop_controller.cfg, continuing with existing condition")
                    
                    # Run the loop controller
                    await loop_controller.run(loop_context)
                    
                    # Get the result
                    loop_completed = loop_context.get("loop_completed", False)
                    logger.info(f"Loop controller evaluated condition: loop_completed={loop_completed}")
                except Exception as e:
                    logger.error(f"Error executing loop_controller: {str(e)}")
                    raise
            else:
                # Evaluate built-in conditions - we only support a few basic conditions for now
                if loop_config.condition == "count":
                    # Count-based loop completes after a fixed number of iterations
                    loop_completed = iterations >= loop_config.count if loop_config.count else True
                    logger.info(f"Evaluated 'count' condition: loop_completed={loop_completed}")
                elif loop_config.condition is None:
                    # Count-based loop with count of 1
                    loop_completed = True
                    logger.info("No condition specified, running single iteration")
                else:
                    # Unknown condition - we log a warning but continue with one iteration
                    logger.warning(f"Unknown loop condition: {loop_config.condition}")
                    loop_completed = True
            
            # Break if the condition is already met
            if loop_completed:
                logger.info(f"Loop condition evaluated to completed=True, stopping loop after {iterations} iterations")
                break
                
            # Execute the loop body
            try:
                # Create a new executor for this iteration
                local_executor = DAGExecutor(self._step_registry)
                local_executor.set_progress_callback(self._progress_callback)
                
                # Execute the loop body steps
                logger.info(f"Executing body steps for iteration {iterations} of {step.name}")
                await local_executor.executeDAG(loop_context, loop_config.body)
                logger.info(f"Completed body steps for iteration {iterations} of {step.name}")
                
                # Propagate essential context variables back to parent context after each iteration
                if "answers" in loop_context:
                    logger.info(f"Propagating answers from loop to parent context: {loop_context['answers']}")
                    parent_context["answers"] = loop_context["answers"]
            except Exception as e:
                logger.error(f"Error in loop iteration {iterations} for {step.name}: {str(e)}")
                any_iteration_failed = True
                if loop_config.fail_fast:
                    logger.warning(f"Fail-fast enabled, stopping loop execution for {step.name}")
                    raise
            
            # Optional delay between iterations
            if loop_config.delay:
                logger.info(f"Delaying {loop_config.delay}ms before next iteration")
                await asyncio.sleep(loop_config.delay / 1000)
        
        # Check if we hit the max iterations limit
        if iterations >= max_iterations and not loop_completed:
            logger.warning(f"Loop {step.name} reached max iterations ({max_iterations}) without completing")
        
        # Update the parent context with loop results if needed
        if loop_config.result_name:
            logger.info(f"Setting loop results to: {loop_config.result_name}")
            results = loop_context.get(loop_config.result_name)
            parent_context[loop_config.result_name] = results
            
        # Make sure variables from the last iteration are propagated back to the parent context
        parent_context.update({
            "loop_state": loop_context.get("loop_state", {}),
            "loop_completed": loop_context.get("loop_completed", True),
            "loop_iterations": iterations,
            "_dag_executed_loop": True  # Flag to indicate the loop was executed by the DAG executor
        })
        
        # Ensure critical context variables are copied from loop to parent context
        for key in ["answers", "template", "remaining_questions", "total_questions"]:
            if key in loop_context and key not in parent_context:
                logger.info(f"Copying {key} from loop context to parent context")
                parent_context[key] = loop_context[key]
            elif key in loop_context:
                logger.info(f"Updating {key} in parent context from loop context")
                parent_context[key] = loop_context[key]
        
        # Any iteration failures are handled by the calling method

    async def executeDAG(self, context: PipelineContext, steps: List[StepConfig] | Dict[str, Any]) -> None:
        """Execute steps in dependency order with retries and partial execution support."""
        # Convert dictionary to StepConfig list if needed
        if isinstance(steps, dict):
            step_configs = [
                StepConfig(
                    name=name,
                    plugin=config["plugin"],
                    depends_on=config.get("depends_on", []),
                    fail_on_error=config.get("fail_on_error", True)
                )
                for name, config in steps.items()
            ]
        else:
            step_configs = steps
            
        # Store current context and steps
        self._current_context = context
        self._steps = step_configs
            
        # Validate steps before execution
        self._validate_steps(step_configs)
            
        self._total_steps = len(step_configs)
        # Assign fixed step numbers based on position in original step list
        self._step_numbers = {step.name: i + 1 for i, step in enumerate(step_configs)}
        # Identify parallel execution groups
        self._identify_parallel_groups(step_configs)
        self._step_timings.clear()
        
        # Log all steps with their configurations
        for i, step in enumerate(step_configs):
            loop_config_info = "with loop_config" if hasattr(step, "loop_config") and step.loop_config is not None else "no loop_config"
            logger.info(f"Step {i+1}/{len(step_configs)}: {step.name} (plugin: {step.plugin}, {loop_config_info})")
            if hasattr(step, "loop_config") and step.loop_config is not None:
                condition_info = f"condition: {step.loop_config.condition}" if step.loop_config.condition else "no condition"
                body_count = len(step.loop_config.body) if hasattr(step.loop_config, "body") else 0
                logger.info(f"  Loop config for {step.name}: {condition_info}, body steps: {body_count}")
                if hasattr(step.loop_config, "body") and body_count > 0:
                    logger.info(f"  Loop body steps: {[b.name for b in step.loop_config.body]}")
        
        # Record start time
        self._start_time = time.time()
            
        tasks: Dict[str, asyncio.Task] = {}
        
        try:
            while True:
                # Find steps that are ready to execute (all dependencies completed)
                ready_steps = [
                    step for step in step_configs
                    if step.name not in self._completed_steps
                    and step.name not in self._failed_steps
                    and step.name not in tasks
                    and all(dep in self._completed_steps for dep in step.depends_on)
                ]
                
                if not ready_steps and not tasks:
                    # No steps ready and no tasks running - we're stuck or done
                    remaining = set(s.name for s in step_configs) - self._completed_steps - self._failed_steps
                    if remaining:
                        raise ValueError(f"Unable to complete pipeline. Remaining steps: {remaining}")
                    break
                
                # Start new tasks for ready steps
                for step in ready_steps:
                    if step.name not in tasks:
                        # Check if this is a loop step by checking if loop_config exists and is not None
                        is_loop_step = hasattr(step, 'loop_config') and step.loop_config is not None
                        if is_loop_step:
                            logger.info(f"Creating task for loop step: {step.name}")
                            # Check loop_config.body safely
                            if step.loop_config is not None and hasattr(step.loop_config, 'body') and step.loop_config.body:
                                body_names = [b.name for b in step.loop_config.body]
                                logger.info(f"Loop body contains steps: {body_names}")
                            else:
                                logger.warning(f"Loop step {step.name} has no body steps defined")
                                
                            task = asyncio.create_task(
                                self._execute_loop(context, step),
                                name=step.name
                            )
                        else:
                            plugin = self._step_registry.getPlugin(step.plugin)
                            self._report_progress(step.name, "running")
                            task = asyncio.create_task(
                                self._run_with_retries(plugin, context, step),
                                name=step.name
                            )
                        tasks[step.name] = task
                
                if not tasks:
                    break
                    
                # Wait for any task to complete
                done, pending = await asyncio.wait(
                    tasks.values(),
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                # Process completed tasks
                for task in done:
                    step_name = task.get_name()
                    try:
                        logger.info(f"Task completed: {step_name}")
                        await task
                        self._completed_steps.add(step_name)
                        self._report_progress(step_name, "completed")
                    except DAGExecutionError:
                        logger.error(f"DAG execution error in step: {step_name}")
                        raise
                    except Exception as e:
                        logger.error(f"Exception in step {step_name}: {str(e)}")
                        self._failed_steps.add(step_name)
                        self._report_progress(step_name, "failed", e)
                    finally:
                        del tasks[step_name]
        finally:
            # Record end time
            self._end_time = time.time()
            
            # Generate final timing report
            if self._progress_callback:
                timing_report = "\nPipeline Execution Summary:\n"
                timing_report += "=" * 60 + "\n"
                timing_report += f"{'Step':<30} {'Status':<10} {'Duration':<10}\n"
                timing_report += "-" * 60 + "\n"
                
                for step in step_configs:
                    status = "COMPLETED" if step.name in self._completed_steps else "FAILED" if step.name in self._failed_steps else "SKIPPED"
                    duration = "-"
                    if step.name in self._step_timings:
                        start = self._step_timings[step.name].get("start", 0)
                        end = self._step_timings[step.name].get("end", start)
                        duration = f"{end - start:.2f}s"
                    
                    timing_report += f"{step.name:<30} {status:<10} {duration:<10}\n"
                
                timing_report += "-" * 60 + "\n"
                pipeline_duration = self._end_time - self._start_time if self._end_time and self._start_time else 0
                timing_report += f"Total Duration: {pipeline_duration:.2f}s\n"
                timing_report += f"Completed Steps: {len(self._completed_steps)}/{self._total_steps}\n"
                if self._failed_steps:
                    timing_report += f"Failed Steps: {len(self._failed_steps)}\n"
                
                # Send timing report as a special progress update
                self._progress_callback(StepProgress(
                    step_name="pipeline_summary",
                    status="summary",
                    error=None,
                    start_time=self._start_time,
                    end_time=self._end_time
                ))
                
                # Log the timing report
                logger.info(timing_report)

    def _print_summary(self) -> None:
        """Print execution summary."""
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
