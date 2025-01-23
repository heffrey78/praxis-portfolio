from typing import Dict, List, Set, Any
from collections import defaultdict
import asyncio
import logging
from .step_config import StepConfig
from .step_registry import StepRegistry
from .context import AVCTContext
from dataclasses import dataclass

logger = logging.getLogger(__name__)

class DAGExecutionError(Exception):
    """Exception raised when a critical step fails in the DAG execution."""
    def __init__(self, step_name: str, original_error: Exception):
        self.step_name = step_name
        self.original_error = original_error
        super().__init__(f"Critical step '{step_name}' failed: {str(original_error)}")

class DAGExecutor:
    def __init__(self, step_registry: StepRegistry, max_workers: int = 4):
        self.step_registry = step_registry
        self.max_workers = max_workers
        self._semaphore = asyncio.Semaphore(max_workers)
        self._failed_steps = {}
        self.logger = logging.getLogger(__name__)
        self._completed_steps: Set[str] = set()

    async def _run_with_retries(self, plugin, context: AVCTContext, step: StepConfig, max_retries: int = 3) -> None:
        """Run a plugin with retries on failure."""
        retries = max_retries
        last_error = None

        async with self._semaphore:
            while retries >= 0:
                try:
                    await plugin.run(context)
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
            if step.critical:
                raise DAGExecutionError(step.name, last_error)
            else:
                self.logger.error(f"Non-critical step '{step.name}' failed after {max_retries} retries: {str(last_error)}")
                self._failed_steps[step.name] = last_error

    def _get_ready_steps(self, steps: List[StepConfig]) -> List[StepConfig]:
        """Get steps that are ready to execute (all dependencies completed)."""
        return [
            step for step in steps
            if step.name not in self._completed_steps
            and step.name not in self._failed_steps
            and all(dep in self._completed_steps for dep in step.depends_on)
        ]

    async def executeDAG(self, context: AVCTContext, steps: Dict[str, Any]) -> None:
        """Execute steps in dependency order with retries and partial execution support."""
        # Convert dictionary to StepConfig objects
        step_configs = [
            StepConfig(
                name=name,
                plugin=config["plugin"],
                depends_on=config.get("depends_on", []),
                critical=config.get("critical", True)
            )
            for name, config in steps.items()
        ]

        # Build graph and check for cycles first
        graph = self._build_graph(step_configs)
        if self._has_cycle(graph):
            raise ValueError("Pipeline contains circular dependencies")

        self._completed_steps.clear()
        self._failed_steps.clear()
        tasks: Dict[str, asyncio.Task] = {}

        try:
            while len(self._completed_steps) + len(self._failed_steps) < len(steps):
                # Get steps ready to execute
                ready_steps = self._get_ready_steps(step_configs)
                if not ready_steps and not tasks:
                    # No steps ready and no tasks running - we're stuck
                    remaining = set(s.name for s in step_configs) - self._completed_steps - set(self._failed_steps.keys())
                    raise ValueError(f"Unable to complete pipeline. Remaining steps: {remaining}")

                # Start new tasks for ready steps
                for step in ready_steps:
                    if step.name not in tasks:
                        plugin = self.step_registry.getPlugin(step.plugin)
                        task = asyncio.create_task(
                            self._run_with_retries(plugin, context, step),
                            name=step.name
                        )
                        tasks[step.name] = task

                if not tasks:
                    # No tasks to wait for - we're done
                    break

                # Wait for at least one task to complete
                done, _ = await asyncio.wait(
                    tasks.values(),
                    return_when=asyncio.FIRST_COMPLETED
                )

                # Process completed tasks
                for task in done:
                    step_name = task.get_name()
                    try:
                        await task  # Will raise exception if task failed
                        self._completed_steps.add(step_name)
                    except DAGExecutionError as e:
                        # Critical step failed - abort everything
                        for t in tasks.values():
                            t.cancel()
                        raise
                    except Exception as e:
                        # Non-critical step failed - continue with others
                        self._failed_steps[step_name] = e
                    finally:
                        del tasks[step_name]

        except Exception as e:
            # Cancel any remaining tasks
            for task in tasks.values():
                task.cancel()
            raise

        # Report any non-critical failures
        if self._failed_steps:
            self.logger.warning(f"Pipeline completed with {len(self._failed_steps)} non-critical failures:")
            for step_name, error in self._failed_steps.items():
                self.logger.warning(f"  - {step_name}: {str(error)}")

    def _build_graph(self, steps: List[StepConfig]) -> Dict[str, List[str]]:
        """Build adjacency list representation of the DAG where edges point from dependency to dependent step."""
        graph = defaultdict(list)
        
        # Build graph from step configs with reversed direction
        for step in steps:
            for dep in step.depends_on:
                # Edge direction: dependency → dependent step
                graph[dep].append(step.name)
                
        return graph

    def _has_cycle(self, graph: Dict[str, List[str]]) -> bool:
        """Detect if the graph has any cycles using DFS."""
        visited = set()
        rec_stack = set()
        
        def dfs(node: str) -> bool:
            if node in rec_stack:
                return True
            if node in visited:
                return False
                
            visited.add(node)
            rec_stack.add(node)
            
            for neighbor in graph.get(node, []):
                if dfs(neighbor):
                    return True
            
            rec_stack.remove(node)
            return False
        
        # Convert graph nodes to a list to avoid modification during iteration
        nodes = list(graph.keys())
        for node in nodes:
            if node not in visited:
                if dfs(node):
                    return True
        return False
