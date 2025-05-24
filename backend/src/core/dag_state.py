from dataclasses import dataclass, field
from typing import Dict, Set, Any, Optional, List
import time

from src.core.step_config import StepConfig

@dataclass
class StepState:
    """State of a single step in the DAG execution."""
    name: str
    status: str = "pending"  # pending, running, completed, failed, skipped
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    error: Optional[Exception] = None
    outcome: Optional[bool] = None  # For conditional steps
    artifacts: List[Any] = field(default_factory=list)


class DAGState:
    """
    Manages the execution state of a directed acyclic graph (DAG).
    
    This class centralizes state tracking during DAG execution, making it easier
    to reason about the execution flow and simplify the DAGExecutor.
    """
    
    def __init__(self, steps: List[StepConfig]):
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
        
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        self.total_steps = len(steps)
        
        self.step_numbers: Dict[str, int] = {
            step.name: i + 1 for i, step in enumerate(steps)
        }
    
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
    
    def mark_step_completed(self, step_name: str, artifacts: Optional[List[Any]] = None) -> None:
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
    
    def mark_step_skipped(self, step_name: str, reason: str = "conditional branch not taken") -> None:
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
    
    def set_conditional_outcome(self, step_name: str, outcome: bool) -> None:
        """
        Set the outcome of a conditional step.
        
        Args:
            step_name: Name of the conditional step
            outcome: Boolean outcome of the condition
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")
            
        state = self.step_states[step_name]
        state.outcome = outcome
    
    def get_conditional_outcome(self, step_name: str) -> Optional[bool]:
        """
        Get the outcome of a conditional step.
        
        Args:
            step_name: Name of the conditional step
            
        Returns:
            Boolean outcome if set, None otherwise
        """
        if step_name not in self.step_states:
            raise ValueError(f"Unknown step: {step_name}")
            
        return self.step_states[step_name].outcome
    
    def has_step(self, step_name: str) -> bool:
        """
        Check if a step exists in the DAG state.
        
        Args:
            step_name: Name of the step to check
            
        Returns:
            True if the step exists, False otherwise
        """
        return step_name in self.step_states
    
    def is_step_ready(self, step_name: str, parsed_dependencies: Dict[str, Any]) -> bool:
        """
        Check if a step is ready to be executed.
        
        A step is ready if:
        1. It is not already completed, failed, or running
        2. All its non-conditional dependencies are completed
        3. All its conditional dependencies are either:
           a. Completed with the required outcome, or
           b. Failed/skipped with the inverse of the required outcome
        
        Args:
            step_name: Name of the step to check
            parsed_dependencies: Dictionary mapping step names to parsed dependencies
            
        Returns:
            True if the step is ready, False otherwise
        """
        # Check if step is already processed
        if (step_name in self.completed_steps or 
            step_name in self.failed_steps or 
            step_name in self.running_steps or
            step_name in self.skipped_steps):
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
                
                # Get the actual outcome
                actual_outcome = self.get_conditional_outcome(dep_name)
                if actual_outcome is None:
                    # No outcome recorded, step is not ready
                    return False
                
                # Check if outcome matches requirement
                if actual_outcome != dep.required_outcome:
                    return False
            else:
                # For regular dependencies, just check completion
                if dep_name not in self.completed_steps:
                    return False
        
        # All dependencies satisfied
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
        processed_steps = self.completed_steps | self.failed_steps | self.running_steps | self.skipped_steps
        return all_steps - processed_steps
    
    def is_execution_complete(self) -> bool:
        """
        Check if DAG execution is complete.
        
        Execution is complete when all steps are either completed, failed, or skipped.
        
        Returns:
            True if execution is complete, False otherwise
        """
        return len(self.get_remaining_steps()) == 0 