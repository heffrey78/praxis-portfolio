from typing import Dict, List, Set, Any, Callable, Optional
import asyncio
import logging
from enum import Enum
from avct.core.step_config import StepConfig
from avct.core.step_registry import StepRegistry
from avct.core.context import AVCTContext
from avct.core.dependency_container import DependencyContainer
from dataclasses import dataclass
import os
import time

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
    """Exception raised when a critical step fails in the DAG execution."""
    def __init__(self, step_name: str, original_error: Exception):
        self.step_name = step_name
        self.original_error = original_error
        super().__init__(f"Critical step '{step_name}' failed: {str(original_error)}")

class DAGExecutor:
    """Executes steps in dependency order with retries and partial execution support."""

    def __init__(self, container: DependencyContainer | StepRegistry, max_workers: Optional[int] = None) -> None:
        """Initialize the executor."""
        self._container = container
        if isinstance(container, DependencyContainer):
            self._step_registry = container.get_step_registry()
        else:
            self._step_registry = container
        self._progress_callback = None
        self.max_workers = max_workers or os.cpu_count() or 4
        self._semaphore = asyncio.Semaphore(self.max_workers)
        self._running_tasks: Set[str] = set()
        self._completed_steps: Set[str] = set()
        self._failed_steps: Set[str] = set()
        self._step_timings: Dict[str, Dict[str, float]] = {}
        self._total_steps = 0
        self._step_numbers: Dict[str, int] = {}  # Map step names to their position in the pipeline
        self._step_groups: Dict[str, str] = {}  # Map step names to their group names
        self.logger = logging.getLogger(__name__)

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
                    self._step_groups[step_name] = group_name
            else:
                # Single step = sequential
                self._step_groups[step_names[0]] = "sequential"

    def _report_progress(self, step_name: str, status: str, error: Optional[Exception] = None) -> None:
        """Report progress through the callback if one is set."""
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
                group_name=self._step_groups.get(step_name)
            )
            self._progress_callback(progress)

    async def _run_with_retries(self, plugin, context: AVCTContext, step: StepConfig, max_retries: int = 3) -> None:
        """Run a plugin with retries on failure."""
        retries = max_retries
        last_error = None

        self._report_progress(step.name, StepStatus.RUNNING)

        async with self._semaphore:
            while retries >= 0:
                try:
                    await plugin.run(context)
                    self._report_progress(step.name, StepStatus.COMPLETED)
                    return  # Success
                except Exception as e:
                    last_error = e
                    if retries > 0:
                        self.logger.warning(f"Step '{step.name}' failed, retrying ({retries} attempts left): {str(e)}")
                        retries -= 1
                        await asyncio.sleep(1)  # Add delay between retries
                    else:
                        break

            # If we get here, all retries failed
            self._report_progress(step.name, StepStatus.FAILED, last_error)
            if step.fail_on_error:
                self._failed_steps.add(step.name)
                raise DAGExecutionError(step.name, last_error)
            else:
                self.logger.error(f"Non-critical step '{step.name}' failed: {str(last_error)}")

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

    async def executeDAG(self, context: AVCTContext, steps: List[StepConfig] | Dict[str, Any]) -> None:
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
            
        self._total_steps = len(step_configs)
        # Assign fixed step numbers based on position in original step list
        self._step_numbers = {step.name: i + 1 for i, step in enumerate(step_configs)}
        # Identify parallel execution groups
        self._identify_parallel_groups(step_configs)
        self._step_timings.clear()
            
        # Build dependency graph and check for cycles
        graph = self._build_graph(step_configs)
        if self._has_cycle(graph):
            raise ValueError("Pipeline contains circular dependencies")
            
        tasks: Dict[str, asyncio.Task] = {}
        pipeline_start_time = time.time()
        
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
                    try:
                        plugin = self._step_registry.getPlugin(step.plugin)
                    except ValueError as e:
                        if step.fail_on_error:
                            raise ValueError(f"Unknown plugin '{step.plugin}' referenced in step '{step.name}'")
                        self._failed_steps.add(step.name)
                        continue
                        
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
                except DAGExecutionError:
                    # Re-raise DAGExecutionError directly
                    raise
                except Exception as e:
                    # Non-critical step failed - continue with others
                    self._failed_steps.add(step_name)
                finally:
                    del tasks[step_name]
        
        pipeline_end_time = time.time()
        pipeline_duration = pipeline_end_time - pipeline_start_time
        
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
            timing_report += f"Total Duration: {pipeline_duration:.2f}s\n"
            timing_report += f"Completed Steps: {len(self._completed_steps)}/{self._total_steps}\n"
            if self._failed_steps:
                timing_report += f"Failed Steps: {len(self._failed_steps)}\n"
            
            # Send timing report as a special progress update
            self._progress_callback(StepProgress(
                step_name="pipeline_summary",
                status="summary",
                error=None,
                start_time=pipeline_start_time,
                end_time=pipeline_end_time
            ))
            
            # Log the timing report
            logger.info(timing_report)
