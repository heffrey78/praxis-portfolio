import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Union

from src.core.step_config import ConditionalDependency, StepConfig
from src.core.step_registry import StepRegistry

logger = logging.getLogger(__name__)


@dataclass
class ParsedDependency:
    """Represents a parsed dependency from a step configuration."""

    step_name: str
    is_conditional: bool = False
    condition_expr: Optional[str] = None  # Inline condition expression


class DAGValidator:
    """
    Validates the structure of a directed acyclic graph (DAG) of steps.

    This class encapsulates the logic for validating the pipeline structure, including:
    - Checking for cycles in the dependency graph
    - Ensuring all referenced dependencies exist
    - Validating referenced plugins exist in the registry
    - Parsing conditional dependencies
    """

    def __init__(self, step_registry: StepRegistry) -> None:
        """
        Initialize the DAG validator.

        Args:
            step_registry: The registry to validate plugin existence against
        """
        self._step_registry = step_registry

    def validate_steps(
        self, steps: List[StepConfig]
    ) -> Dict[str, List[ParsedDependency]]:
        """
        Validate a list of step configurations for structural integrity.

        Args:
            steps: List of step configurations to validate

        Returns:
            Dictionary mapping step names to their parsed dependencies

        Raises:
            ValueError: If validation fails
        """
        # Build set of all step names for O(1) lookup
        step_names = {step.name for step in steps}
        parsed_dependencies: Dict[str, List[ParsedDependency]] = {}
        graph: Dict[str, List[str]] = {}  # Graph for cycle detection

        # Validate each step
        for step in steps:
            # Parse and validate dependencies
            parsed_deps = [self._parse_dependency(dep) for dep in step.depends_on]
            parsed_dependencies[step.name] = parsed_deps

            # Build graph using only the base step names for cycle detection
            graph[step.name] = [p_dep.step_name for p_dep in parsed_deps]

            # Check that all referenced dependencies exist
            for p_dep in parsed_deps:
                if p_dep.step_name not in step_names:
                    raise ValueError(
                        f"Unknown step dependency '{p_dep.step_name}' referenced in step '{step.name}'"
                    )

            # Verify plugin exists
            try:
                self._step_registry.get_plugin_class(step.plugin)
            except ValueError:
                if step.fail_on_error:
                    raise ValueError(
                        f"Unknown plugin '{step.plugin}' referenced in step '{step.name}'"
                    ) from None
                logger.warning(
                    f"Plugin '{step.plugin}' not found for step '{step.name}', "
                    f"but fail_on_error is False"
                )

        # Check for cycles
        if self._has_cycle(graph):
            raise ValueError("Pipeline contains circular dependencies")

        return parsed_dependencies

    def _parse_dependency(
        self, dep: Union[str, ConditionalDependency, Dict[str, Any]]
    ) -> ParsedDependency:
        """
        Parse a dependency into a ParsedDependency object.

        Args:
            dep: String representation of a dependency (e.g. "step1")
                 or a ConditionalDependency object

        Returns:
            Parsed dependency object
        """
        if isinstance(dep, ConditionalDependency):
            return ParsedDependency(
                step_name=dep.step,
                is_conditional=bool(dep.when),
                condition_expr=dep.when,
            )
        if isinstance(dep, dict):
            # Handle dict-based conditional dependency
            return ParsedDependency(
                step_name=dep.get("step", ""),
                is_conditional=bool(dep.get("when")),
                condition_expr=dep.get("when"),
            )

        return ParsedDependency(step_name=dep)

    def _has_cycle(self, graph: Dict[str, List[str]]) -> bool:
        """
        Detect cycles in the dependency graph using DFS.

        Args:
            graph: Adjacency list representation of the graph

        Returns:
            True if a cycle is detected, False otherwise
        """
        visited: Set[str] = set()
        rec_stack: Set[str] = set()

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

        return any(node not in visited and dfs(node) for node in graph)
