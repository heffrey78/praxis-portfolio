import pytest
import time
from unittest.mock import Mock

from src.core.dag_state import DAGState, StepState
from src.core.step_config import StepConfig
from src.core.dag_validator import ParsedDependency


class TestDAGState:
    """Test suite for the DAGState class."""

    @pytest.fixture
    def sample_steps(self):
        """Create a list of sample steps for testing."""
        return [
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="test_plugin", depends_on=["step1"]),
            StepConfig(name="step3", plugin="test_plugin", depends_on=["step1", "step2"])
        ]
    
    @pytest.fixture
    def dag_state(self, sample_steps):
        """Create a DAGState instance with sample steps."""
        return DAGState(sample_steps)

    @pytest.fixture
    def parsed_dependencies(self):
        """Create a sample dictionary of parsed dependencies."""
        return {
            "step1": [],
            "step2": [ParsedDependency(step_name="step1")],
            "step3": [
                ParsedDependency(step_name="step1"),
                ParsedDependency(step_name="step2")
            ],
            "step4": [
                ParsedDependency(step_name="step2", is_conditional=True, required_outcome=True)
            ],
            "step5": [
                ParsedDependency(step_name="step2", is_conditional=True, required_outcome=False)
            ]
        }
    
    def test_initialization(self, dag_state, sample_steps):
        """Test that DAGState is initialized correctly."""
        # Assert
        assert dag_state.total_steps == 3
        assert len(dag_state.step_states) == 3
        assert set(dag_state.step_states.keys()) == {"step1", "step2", "step3"}
        assert dag_state.step_numbers == {"step1": 1, "step2": 2, "step3": 3}
        
        for step_name, state in dag_state.step_states.items():
            assert isinstance(state, StepState)
            assert state.name == step_name
            assert state.status == "pending"
    
    def test_start_and_finish_execution(self, dag_state):
        """Test starting and finishing execution."""
        # Act - Start execution
        dag_state.start_execution()
        start_time = dag_state.start_time
        
        # Assert - Execution has started
        assert start_time is not None
        assert dag_state.end_time is None
        
        # Act - Finish execution
        dag_state.finish_execution()
        
        # Assert - Execution has finished
        assert dag_state.end_time is not None
        assert dag_state.end_time >= start_time
    
    def test_mark_step_running(self, dag_state):
        """Test marking a step as running."""
        # Arrange
        step_name = "step1"
        
        # Act
        dag_state.mark_step_running(step_name)
        
        # Assert
        assert step_name in dag_state.running_steps
        assert step_name not in dag_state.completed_steps
        assert step_name not in dag_state.failed_steps
        assert step_name not in dag_state.skipped_steps
        
        state = dag_state.step_states[step_name]
        assert state.status == "running"
        assert state.start_time is not None
    
    def test_mark_step_completed(self, dag_state):
        """Test marking a step as completed."""
        # Arrange
        step_name = "step1"
        artifacts = ["artifact1", "artifact2"]
        
        # Act
        dag_state.mark_step_running(step_name)
        dag_state.mark_step_completed(step_name, artifacts)
        
        # Assert
        assert step_name in dag_state.completed_steps
        assert step_name not in dag_state.running_steps
        assert step_name not in dag_state.failed_steps
        assert step_name not in dag_state.skipped_steps
        
        state = dag_state.step_states[step_name]
        assert state.status == "completed"
        assert state.end_time is not None
        assert state.artifacts == artifacts
    
    def test_mark_step_failed(self, dag_state):
        """Test marking a step as failed."""
        # Arrange
        step_name = "step1"
        error = ValueError("Test error")
        
        # Act
        dag_state.mark_step_running(step_name)
        dag_state.mark_step_failed(step_name, error)
        
        # Assert
        assert step_name in dag_state.failed_steps
        assert step_name not in dag_state.running_steps
        assert step_name not in dag_state.completed_steps
        assert step_name not in dag_state.skipped_steps
        
        state = dag_state.step_states[step_name]
        assert state.status == "failed"
        assert state.end_time is not None
        assert state.error is error
    
    def test_mark_step_skipped(self, dag_state):
        """Test marking a step as skipped."""
        # Arrange
        step_name = "step1"
        reason = "Test skip reason"
        
        # Act
        dag_state.mark_step_skipped(step_name, reason)
        
        # Assert
        assert step_name in dag_state.skipped_steps
        assert step_name not in dag_state.running_steps
        assert step_name not in dag_state.completed_steps
        assert step_name not in dag_state.failed_steps
        
        state = dag_state.step_states[step_name]
        assert state.status == "skipped"
    
    def test_conditional_outcome(self, dag_state):
        """Test setting and getting conditional outcomes."""
        # Arrange
        step_name = "step1"
        outcome = True
        
        # Act - Set outcome
        dag_state.set_conditional_outcome(step_name, outcome)
        
        # Assert - Outcome is set
        assert dag_state.get_conditional_outcome(step_name) is True
        
        # Act - Change outcome
        dag_state.set_conditional_outcome(step_name, False)
        
        # Assert - Outcome is updated
        assert dag_state.get_conditional_outcome(step_name) is False
    
    def test_is_step_ready_basic(self, dag_state, parsed_dependencies):
        """Test basic step readiness checks."""
        # Arrange
        # Mark step1 as completed
        dag_state.mark_step_completed("step1")
        
        # Act & Assert - step1 should not be ready (already completed)
        assert dag_state.is_step_ready("step1", parsed_dependencies) is False
        
        # Act & Assert - step2 should be ready (depends on step1 which is complete)
        assert dag_state.is_step_ready("step2", parsed_dependencies) is True
        
        # Act & Assert - step3 should not be ready (depends on step2 which is not complete)
        assert dag_state.is_step_ready("step3", parsed_dependencies) is False
    
    def test_is_step_ready_with_multiple_dependencies(self, dag_state, parsed_dependencies):
        """Test step readiness with multiple dependencies."""
        # Arrange - Complete all dependencies
        dag_state.mark_step_completed("step1")
        dag_state.mark_step_completed("step2")
        
        # Act & Assert - step3 should be ready (all dependencies complete)
        assert dag_state.is_step_ready("step3", parsed_dependencies) is True
        
        # Arrange - Mark step3 as running
        dag_state.mark_step_running("step3")
        
        # Act & Assert - step3 should not be ready (already running)
        assert dag_state.is_step_ready("step3", parsed_dependencies) is False
    
    def test_is_step_ready_with_conditional_dependencies_true(self, dag_state, parsed_dependencies):
        """Test step readiness with conditional dependencies requiring true outcome."""
        # Arrange
        dag_state.mark_step_completed("step2")
        dag_state.set_conditional_outcome("step2", True)
        
        # Act & Assert - step4 should be ready (depends on step2.true, and step2 is complete with outcome=True)
        assert dag_state.is_step_ready("step4", parsed_dependencies) is True
        
        # Arrange - Change outcome to False
        dag_state.set_conditional_outcome("step2", False)
        
        # Act & Assert - step4 should not be ready (outcome doesn't match requirement)
        assert dag_state.is_step_ready("step4", parsed_dependencies) is False
    
    def test_is_step_ready_with_conditional_dependencies_false(self, dag_state, parsed_dependencies):
        """Test step readiness with conditional dependencies requiring false outcome."""
        # Arrange
        dag_state.mark_step_completed("step2")
        dag_state.set_conditional_outcome("step2", False)
        
        # Act & Assert - step5 should be ready (depends on step2.false, and step2 is complete with outcome=False)
        assert dag_state.is_step_ready("step5", parsed_dependencies) is True
        
        # Arrange - Change outcome to True
        dag_state.set_conditional_outcome("step2", True)
        
        # Act & Assert - step5 should not be ready (outcome doesn't match requirement)
        assert dag_state.is_step_ready("step5", parsed_dependencies) is False
    
    def test_get_remaining_steps(self, dag_state):
        """Test getting remaining steps."""
        # Arrange - Initially all steps are pending
        
        # Act & Assert - All steps should be remaining
        remaining = dag_state.get_remaining_steps()
        assert remaining == {"step1", "step2", "step3"}
        
        # Arrange - Mark step1 as completed, step2 as running
        dag_state.mark_step_completed("step1")
        dag_state.mark_step_running("step2")
        
        # Act & Assert - Only step3 should be remaining
        remaining = dag_state.get_remaining_steps()
        assert remaining == {"step3"}
        
        # Arrange - Mark step3 as skipped
        dag_state.mark_step_skipped("step3")
        
        # Act & Assert - No steps should be remaining
        remaining = dag_state.get_remaining_steps()
        assert remaining == set()
    
    def test_is_execution_complete(self, dag_state):
        """Test checking if execution is complete."""
        # Arrange - Initially no steps are complete
        
        # Act & Assert - Execution should not be complete
        assert dag_state.is_execution_complete() is False
        
        # Arrange - Mark all steps as completed
        dag_state.mark_step_completed("step1")
        dag_state.mark_step_completed("step2")
        dag_state.mark_step_completed("step3")
        
        # Act & Assert - Execution should be complete
        assert dag_state.is_execution_complete() is True
        
        # Arrange - Different completion scenario with some steps failed/skipped
        dag_state = DAGState([
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="test_plugin", depends_on=["step1"]),
            StepConfig(name="step3", plugin="test_plugin", depends_on=["step1"])
        ])
        dag_state.mark_step_completed("step1")
        dag_state.mark_step_failed("step2", ValueError("test"))
        dag_state.mark_step_skipped("step3")
        
        # Act & Assert - Execution should still be complete
        assert dag_state.is_execution_complete() is True
    
    def test_get_execution_time(self, dag_state):
        """Test getting execution time."""
        # Arrange - Start execution
        dag_state.start_execution()
        start_time = dag_state.start_time
        
        # Act - Get execution time before finishing
        time.sleep(0.01)  # Ensure some time passes
        running_time = dag_state.get_execution_time()
        
        # Assert - Time should be positive but not finished
        assert running_time > 0
        assert dag_state.end_time is None
        
        # Arrange - Finish execution
        time.sleep(0.01)  # Ensure more time passes
        dag_state.finish_execution()
        
        # Act - Get execution time after finishing
        final_time = dag_state.get_execution_time()
        
        # Assert - Final time should be greater than running time
        assert final_time > running_time
        assert dag_state.end_time is not None
    
    def test_get_step_execution_time(self, dag_state):
        """Test getting step execution time."""
        # Arrange - Start step
        step_name = "step1"
        dag_state.mark_step_running(step_name)
        
        # Act - Get execution time while running
        time.sleep(0.01)  # Ensure some time passes
        running_time = dag_state.get_step_execution_time(step_name)
        
        # Assert - Time should be positive
        assert running_time > 0
        
        # Arrange - Complete step
        time.sleep(0.01)  # Ensure more time passes
        dag_state.mark_step_completed(step_name)
        
        # Act - Get execution time after completion
        final_time = dag_state.get_step_execution_time(step_name)
        
        # Assert - Final time should be greater than running time
        assert final_time > running_time
    
    def test_error_handling_invalid_step(self, dag_state):
        """Test error handling for invalid step names."""
        # Act & Assert - Various methods should raise ValueError for invalid steps
        with pytest.raises(ValueError):
            dag_state.mark_step_running("invalid_step")
            
        with pytest.raises(ValueError):
            dag_state.mark_step_completed("invalid_step")
            
        with pytest.raises(ValueError):
            dag_state.mark_step_failed("invalid_step", Exception())
            
        with pytest.raises(ValueError):
            dag_state.mark_step_skipped("invalid_step")
            
        with pytest.raises(ValueError):
            dag_state.set_conditional_outcome("invalid_step", True)
            
        with pytest.raises(ValueError):
            dag_state.get_conditional_outcome("invalid_step")
            
        with pytest.raises(ValueError):
            dag_state.get_step_execution_time("invalid_step") 