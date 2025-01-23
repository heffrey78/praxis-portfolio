from typing import Dict, List, Set
from collections import defaultdict
import concurrent.futures
from .step_config import StepConfig
from .step_registry import StepRegistry
from .context import AVCTContext

class DAGExecutor:
    def __init__(self, max_workers: int = 4):
        self.max_workers = max_workers
        self._completed_steps: Set[str] = set()

    def executeDAG(self, steps: List[StepConfig], registry: StepRegistry, context: AVCTContext) -> None:
        """Execute steps in dependency order, potentially in parallel."""
        # Build adjacency list and in-degree count
        graph = self._build_graph(steps)
        
        # Validate no cycles
        if self._has_cycle(dict(graph)):  # Convert defaultdict to dict for safety
            raise ValueError("Pipeline contains circular dependencies")

        # Execute using thread pool
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {}
            
            while len(self._completed_steps) < len(steps):
                # Find all ready steps (dependencies satisfied)
                ready_steps = [
                    step for step in steps
                    if step.name not in self._completed_steps
                    and all(dep in self._completed_steps for dep in step.depends_on)
                ]
                
                # Submit ready steps to thread pool
                for step in ready_steps:
                    if step.name not in futures:
                        plugin = registry.getPlugin(step.plugin)
                        futures[step.name] = executor.submit(plugin.run, context)
                
                # Wait for any step to complete
                if futures:
                    done, _ = concurrent.futures.wait(
                        futures.values(),
                        return_when=concurrent.futures.FIRST_COMPLETED
                    )
                    
                    # Mark completed steps
                    completed = [
                        name for name, future in futures.items()
                        if future in done
                    ]
                    for name in completed:
                        self._completed_steps.add(name)
                        del futures[name]

    def _build_graph(self, steps: List[StepConfig]) -> Dict[str, List[str]]:
        """Build adjacency list representation of the DAG."""
        graph = defaultdict(list)
        for step in steps:
            for dep in step.depends_on:
                graph[dep].append(step.name)
            if not step.depends_on:
                graph[step.name] = []
        return graph

    def _calculate_in_degree(self, steps: List[StepConfig]) -> Dict[str, int]:
        """Calculate number of dependencies for each step."""
        in_degree = defaultdict(int)
        for step in steps:
            in_degree[step.name] = len(step.depends_on)
            for dep in step.depends_on:
                if dep not in in_degree:
                    in_degree[dep] = 0
        return in_degree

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
