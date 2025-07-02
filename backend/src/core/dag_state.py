import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set

from src.core.condition_parser import ConditionParser
from src.core.step_config import LoopConfig, StepConfig

if TYPE_CHECKING:
    from src.core.dag_validator import ParsedDependency

logger = logging.getLogger(__name__)


@dataclass
class StepState:
    """State of a single step in the DAG execution."""

    name: str
    status: str = "pending"  # pending, running, completed, failed, skipped, suspended
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    error: Optional[Exception] = None
    artifacts: List[Any] = field(default_factory=list)


class DAGState:
    """
    Manages the execution state of a directed acyclic graph (DAG).

    This class centralizes state tracking during DAG execution, making it easier
    to reason about the execution flow and simplify the DAGExecutor.
    """

    def __init__(self, steps: List[StepConfig]) -> None:
        """
        Initialize the DAG state with a list of steps.

        Args:
            steps: List of step configurations to track
        """
        self.steps = steps
        self.step_states: Dict[str, StepState] = {
            step.name: StepState(name=step.name) for step in steps
        }

        self.completed_steps: Set[str] = set()
        self.failed_steps: Set[str] = set()
        self.running_steps: Set[str] = set()
        self.skipped_steps: Set[str] = set()
        self.suspended_steps: Set[str] = set()

        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.total_steps = len(steps)

        self.step_numbers: Dict[str, int] = {
            step.name: i + 1 for i, step in enumerate(steps)
        }

        # Initialize condition parser for inline conditions
        self._condition_parser = ConditionParser()

    def start_execution(self) -> None:
        """Mark the start of DAG execution."""
        self.start_time = time.time()

    def mark_step_running(self, step_name: str) -> None:
        """
        Mark a step as running.

        Args:
            step_name: Name of the step to mark as running
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        state = self.step_states[step_name]
        state.status = "running"
        state.start_time = time.time()

        self.running_steps.add(step_name)

    def mark_step_completed(
        self, step_name: str, artifacts: Optional[List[Any]] = None
    ) -> None:
        """
        Mark a step as completed.

        Args:
            step_name: Name of the step to mark as completed
            artifacts: Optional list of artifacts produced by the step
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        state = self.step_states[step_name]
        state.status = "completed"
        state.end_time = time.time()

        if artifacts:
            state.artifacts = artifacts

        self.completed_steps.add(step_name)
        self.running_steps.discard(step_name)

    def mark_step_failed(self, step_name: str, error: Exception) -> None:
        """
        Mark a step as failed.

        Args:
            step_name: Name of the step to mark as failed
            error: Exception that caused the failure
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        state = self.step_states[step_name]
        state.status = "failed"
        state.end_time = time.time()
        state.error = error

        self.failed_steps.add(step_name)
        self.running_steps.discard(step_name)

    def mark_step_skipped(
        self, step_name: str, reason: str = "conditional branch not taken"
    ) -> None:
        """
        Mark a step as skipped.

        Args:
            step_name: Name of the step to mark as skipped
            reason: Reason for skipping the step
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        state = self.step_states[step_name]
        state.status = "skipped"

        self.skipped_steps.add(step_name)

    def mark_step_suspended(self, step_name: str) -> None:
        """
        Mark a step as suspended.

        Args:
            step_name: Name of the step to mark as suspended
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        state = self.step_states[step_name]
        state.status = "suspended"
        # Keep start_time to track how long it ran before suspension

        self.suspended_steps.add(step_name)
        self.running_steps.discard(step_name)

    def mark_step_resumed(self, step_name: str) -> None:
        """
        Mark a suspended step as resumed (ready to run again).

        Args:
            step_name: Name of the step to mark as resumed
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        if step_name not in self.suspended_steps:
            raise ValueError(f"Step {step_name} is not suspended")

        state = self.step_states[step_name]
        state.status = "pending"  # Set to pending so it can be picked up as ready
        # Don't reset start_time to maintain overall execution time

        self.suspended_steps.discard(step_name)
        # Don't add to running_steps - let the executor do that when it actually starts

    def has_step(self, step_name: str) -> bool:
        """
        Check if a step exists in the DAG state.

        Args:
            step_name: Name of the step to check

        Returns:
            True if the step exists, False otherwise
        """
        return step_name in self.step_states

    def is_step_ready(
        self,
        step_name: str,
        parsed_dependencies: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Check if a step is ready to be executed.

        A step is ready if:
        1. It is not already completed, failed, or running
        2. All its non-conditional dependencies are completed
        3. All its conditional dependencies are completed and the inline condition evaluates to True

        Args:
            step_name: Name of the step to check
            parsed_dependencies: Dictionary mapping step names to parsed dependencies
            context: Optional context dictionary for evaluating inline conditions

        Returns:
            True if the step is ready, False otherwise
        """
        # Check if step is already processed
        if (
            step_name in self.completed_steps
            or step_name in self.failed_steps
            or step_name in self.running_steps
            or step_name in self.skipped_steps
            or step_name in self.suspended_steps
        ):
            return False

        # Get dependencies for this step
        step_deps = parsed_dependencies.get(step_name, [])

        for dep in step_deps:
            dep_name = dep.step_name

            if dep.is_conditional:
                # For conditional dependencies, check the outcome
                if dep_name not in self.completed_steps:
                    # If dependency not completed, step is not ready
                    return False

                # Evaluate inline condition expression
                if context is None:
                    logger.warning(
                        f"Context not provided for evaluating condition '{dep.condition_expr}' in step '{step_name}'"
                    )
                    return False

                try:
                    condition_result = self._condition_parser.evaluate(
                        dep.condition_expr, context
                    )
                    if not condition_result:
                        logger.debug(
                            f"Step '{step_name}' dependency on '{dep_name}' "
                            f"not satisfied: condition '{dep.condition_expr}' is False"
                        )
                        return False
                except Exception as e:
                    logger.error(
                        f"Error evaluating condition '{dep.condition_expr}' "
                        f"for step '{step_name}': {e}"
                    )
                    return False
            else:
                # For regular dependencies, just check completion
                if dep_name not in self.completed_steps:
                    return False

        # All dependencies satisfied
        return True

    def is_step_ready_for_finally(
        self,
        step_name: str,
        parsed_dependencies: Dict[str, List["ParsedDependency"]],
    ) -> bool:
        """
        Check if a finally step is ready to execute.

        Finally steps have different readiness rules than normal steps:
        1. It is not already completed, failed, or running
        2. All its dependencies have reached a terminal state (completed, failed, or skipped)

        Args:
            step_name: Name of the finally step to check
            parsed_dependencies: Dictionary mapping step names to parsed dependencies

        Returns:
            True if the finally step is ready, False otherwise
        """
        # Check if step is already processed or running
        if (
            step_name in self.completed_steps
            or step_name in self.failed_steps
            or step_name in self.running_steps
            or step_name in self.suspended_steps
        ):
            return False

        # Get dependencies for this step
        step_deps = parsed_dependencies.get(step_name, [])

        for dep in step_deps:
            dep_name = dep.step_name

            # For finally steps, we only care that dependencies have reached a terminal state
            if not (
                dep_name in self.completed_steps
                or dep_name in self.failed_steps
                or dep_name in self.skipped_steps
            ):
                # Dependency hasn't reached terminal state yet
                return False

        # All dependencies have reached terminal state
        return True

    def finish_execution(self) -> None:
        """Mark the end of DAG execution."""
        self.end_time = time.time()

    def get_execution_time(self) -> float:
        """
        Get the total execution time in seconds.

        Returns:
            Total execution time, or 0 if execution hasn't finished
        """
        if self.start_time is None:
            return 0

        end = self.end_time or time.time()
        return end - self.start_time

    def get_step_execution_time(self, step_name: str) -> float:
        """
        Get the execution time of a specific step in seconds.

        Args:
            step_name: Name of the step

        Returns:
            Step execution time, or 0 if step hasn't started or finished
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        state = self.step_states[step_name]

        if state.start_time is None:
            return 0

        end = state.end_time or time.time()
        return end - state.start_time

    def get_remaining_steps(self) -> Set[str]:
        """
        Get the set of steps that have not been processed yet.

        Returns:
            Set of step names that are not completed, failed, running, or skipped
        """
        all_steps = {step.name for step in self.steps}
        processed_steps = (
            self.completed_steps
            | self.failed_steps
            | self.running_steps
            | self.skipped_steps
            | self.suspended_steps
        )
        return all_steps - processed_steps

    def is_execution_complete(self) -> bool:
        """
        Check if DAG execution is complete.

        Execution is complete when all steps are either completed, failed, or skipped.

        Returns:
            True if execution is complete, False otherwise
        """
        return len(self.get_remaining_steps()) == 0

    def _serialize_connections(self, connections: Any) -> Any:
        """
        Serialize connections to a format that can be properly deserialized.

        Args:
            connections: StepConnections object or None

        Returns:
            Serialized connections dictionary or None
        """
        if not connections:
            return None

        from src.core.step_config import ConnectionInput, StepConnections

        if isinstance(connections, StepConnections):
            result: Dict[str, Any] = {"inputs": {}}
            for target_field, connection in connections.inputs.items():
                if isinstance(connection, ConnectionInput):
                    # Convert to string format ${step.field}
                    result["inputs"][target_field] = (
                        f"${{{connection.source_step}.{connection.source_field}}}"
                    )
                else:
                    # Already in string format or other format
                    result["inputs"][target_field] = connection
            return result
        # Return as-is if not a StepConnections object
        return connections

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize DAG state to dictionary for checkpointing.

        Returns:
            Dictionary representation of DAG state
        """
        return {
            "steps": [
                {
                    "name": step.name,
                    "plugin": step.plugin,
                    "depends_on": step.depends_on,
                    "config": step.config,
                    "connections": self._serialize_connections(step.connections),
                    "loop_config": (
                        step.loop_config.to_dict()
                        if isinstance(step.loop_config, LoopConfig)
                        else (
                            step.loop_config
                            if isinstance(step.loop_config, dict)
                            else None
                        )
                    ),
                    "fail_on_error": step.fail_on_error,
                }
                for step in self.steps
            ],
            "step_states": {
                name: {
                    "name": state.name,
                    "status": state.status,
                    "start_time": state.start_time,
                    "end_time": state.end_time,
                    "error": str(state.error) if state.error else None,
                    "artifacts": state.artifacts,
                }
                for name, state in self.step_states.items()
            },
            "completed_steps": list(self.completed_steps),
            "failed_steps": list(self.failed_steps),
            "running_steps": list(self.running_steps),
            "skipped_steps": list(self.skipped_steps),
            "suspended_steps": list(self.suspended_steps),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "total_steps": self.total_steps,
            "step_numbers": self.step_numbers,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DAGState":
        """
        Deserialize DAG state from dictionary.

        Args:
            data: Dictionary representation of DAG state

        Returns:
            Restored DAGState instance
        """
        from src.core.step_config import LoopConfig, StepConfig

        # Reconstruct steps
        steps = []
        for step_data in data["steps"]:
            loop_config = None
            if step_data.get("loop_config"):
                loop_config = LoopConfig(**step_data["loop_config"])

            step = StepConfig(
                name=step_data["name"],
                plugin=step_data["plugin"],
                depends_on=step_data.get("depends_on", []),
                config=step_data.get("config", {}),
                connections=step_data.get("connections"),
                loop_config=loop_config,
                fail_on_error=step_data.get("fail_on_error", True),
            )
            steps.append(step)

        # Create DAGState instance
        dag_state = cls(steps)

        # Restore state
        dag_state.completed_steps = set(data["completed_steps"])
        dag_state.failed_steps = set(data["failed_steps"])
        dag_state.running_steps = set(data["running_steps"])
        dag_state.skipped_steps = set(data["skipped_steps"])
        dag_state.suspended_steps = set(data.get("suspended_steps", []))
        dag_state.start_time = data["start_time"]
        dag_state.end_time = data["end_time"]
        dag_state.total_steps = data["total_steps"]
        dag_state.step_numbers = data["step_numbers"]

        # Restore step states
        for name, state_data in data["step_states"].items():
            # Handle case where step exists in checkpoint but not in current pipeline
            if name not in dag_state.step_states:
                logger.warning(
                    f"Step '{name}' found in checkpoint but not in current pipeline steps, creating it"
                )
                dag_state.step_states[name] = StepState(name=name)
                # Also add to step_numbers if not present
                if name not in dag_state.step_numbers:
                    dag_state.step_numbers[name] = len(dag_state.step_numbers) + 1

            state = dag_state.step_states[name]
            state.status = state_data["status"]
            state.start_time = state_data["start_time"]
            state.end_time = state_data["end_time"]
            state.artifacts = state_data["artifacts"]
            if state_data["error"]:
                state.error = Exception(state_data["error"])

        return dag_state

    def mark_step_completed_from_suspension(
        self, step_name: str, clear_error: bool = True
    ) -> None:
        """Mark a suspended step as completed, optionally clearing error state.

        This method is used when resuming from a checkpoint and a suspended step
        was completed while the pipeline was suspended (e.g., by an agent).

        Args:
            step_name: Name of the step to mark as completed
            clear_error: Whether to clear any error state (default: True)

        Raises:
            ValueError: If step doesn't exist
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")

        self.suspended_steps.discard(step_name)
        self.completed_steps.add(step_name)

        state = self.step_states[step_name]
        state.status = "completed"
        if clear_error:
            state.error = None
        state.end_time = time.time()

    def clear_step_error(self, step_name: str) -> None:
        """Clear error state for a step.

        This is useful when retrying a failed step or when resuming
        from suspension where the error is no longer relevant.

        Args:
            step_name: Name of the step to clear error for
        """
        if step_name in self.step_states:
            self.step_states[step_name].error = None
