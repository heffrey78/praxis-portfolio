from typing import Dict, List, Set, Any, Callable, Optional, TYPE_CHECKING, Union
import asyncio
import logging
from enum import Enum
from src.core.step_config import StepConfig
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
                        plugin = self._step_registry.getPlugin(step.plugin)
                        # Report step is running before starting task
                        self._report_progress(step.name, StepStatus.RUNNING)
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
                        await task
                        self._completed_steps.add(step_name)
                        # Report step completion status
                        self._report_progress(step_name, StepStatus.COMPLETED)
                    except DAGExecutionError:
                        # Re-raise DAGExecutionError directly
                        raise
                    except Exception as e:
                        # Non-critical step failed - continue with others
                        self._failed_steps.add(step_name)
                        # Report step failure status
                        self._report_progress(step_name, StepStatus.FAILED, e)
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
