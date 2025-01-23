from typing import Dict, List
from collections import defaultdict

class DAGExecutor:
    def _build_graph(self, steps: Dict[str, StepConfig]) -> Dict[str, List[str]]:
        """Build adjacency list representation of the DAG."""
        graph = defaultdict(list)
        step_configs = []

        # Convert dictionary to StepConfig objects
        for name, config in steps.items():
            step_configs.append(StepConfig(
                name=name,
                plugin=config["plugin"],
                dependencies=config["dependencies"]
            ))

        # Build graph from step configs
        for step in step_configs:
            for dep in step.dependencies:
                graph[step.name].append(dep)

        return graph 