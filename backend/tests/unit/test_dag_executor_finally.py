"""Unit tests for DAG executor finally steps functionality."""

from typing import Any, Dict, Optional

import pytest
from pydantic import BaseModel

from src.core.context import PipelineContext
from src.core.dag_executor import DAGExecutor, PipelineExecutionError
from src.core.errors import PluginError
from src.core.step_config import StepConfig
from src.core.step_registry import StepRegistry
from src.plugins.plugin_base import PluginBase


class MockInput(BaseModel):
    """Mock input model."""

    value: str = "test"


class MockOutput(BaseModel):
    """Mock output model."""

    result: str


class MockPlugin(PluginBase):
    """Mock plugin for testing."""

    InputModel = MockInput
    OutputModel = MockOutput

    NAME = "mock_plugin"
    VERSION = "1.0.0"
    DESCRIPTION = "Mock plugin"

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.executed = False
        self.fail = config.get("fail", False) if config else False

    async def run(self, context: PipelineContext) -> None:
        """Run the plugin."""
        self.executed = True

        # Get input from context if using pydantic models
        input_data = self.get_config("value", "test")

        if self.fail:
            raise PluginError("Mock plugin failed")

        # Store output in context
        context["mock_output"] = MockOutput(result=f"Executed with {input_data}")


@pytest.fixture()
def step_registry() -> StepRegistry:
    """Create a step registry with mock plugin."""
    # Create a minimal dependency container for StepRegistry

    from unittest.mock import MagicMock

    # Create a mock container
    container = MagicMock()
    container.get_plugin_manager.return_value = None

    # Create registry with mocked discover_and_register
    registry = StepRegistry.__new__(StepRegistry)
    registry._container = container
    registry._plugin_info = {}
    registry._plugin_manager = None

    # Manually register the mock plugin
    registry.register_plugin("mock_plugin", MockPlugin)

    return registry


@pytest.fixture()
def dag_executor(step_registry: StepRegistry) -> DAGExecutor:
    """Create a DAG executor."""
    return DAGExecutor(step_registry, max_workers=2)


@pytest.fixture()
def context() -> PipelineContext:
    """Create a pipeline context."""
    from unittest.mock import MagicMock

    # Create a mock artifact manager
    artifact_manager = MagicMock()
    return PipelineContext(task_id="test-task", artifact_manager=artifact_manager)


class TestDAGExecutorFinally:
    """Test cases for DAG executor finally steps."""

    @pytest.mark.asyncio()
    async def test_finally_step_runs_after_normal_steps(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test that finally steps run after normal steps complete."""
        steps = [
            StepConfig(name="step1", plugin="mock_plugin"),
            StepConfig(name="step2", plugin="mock_plugin", depends_on=["step1"]),
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1", "step2"],
            ),
        ]

        await dag_executor.executeDAG(context, steps)

        # All steps should be completed
        assert dag_executor._state.completed_steps == {"step1", "step2", "finally1"}
        assert len(dag_executor._state.failed_steps) == 0

    @pytest.mark.asyncio()
    async def test_finally_step_runs_after_failure(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test that finally steps run even after normal steps fail."""
        steps = [
            StepConfig(name="step1", plugin="mock_plugin"),
            StepConfig(
                name="step2",
                plugin="mock_plugin",
                config={"fail": True},
                depends_on=["step1"],
                fail_on_error=False,
            ),
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1", "step2"],
            ),
        ]

        await dag_executor.executeDAG(context, steps)

        # Step2 should fail, but finally1 should still run
        assert dag_executor._state.completed_steps == {"step1", "finally1"}
        assert dag_executor._state.failed_steps == {"step2"}

    @pytest.mark.asyncio()
    async def test_finally_step_with_critical_failure(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test that finally steps run even after critical failures."""
        steps = [
            StepConfig(name="step1", plugin="mock_plugin"),
            StepConfig(
                name="step2",
                plugin="mock_plugin",
                config={"fail": True},
                depends_on=["step1"],
                fail_on_error=True,
            ),
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1", "step2"],
            ),
        ]

        # Should raise PipelineExecutionError but finally step should still run
        with pytest.raises(PipelineExecutionError) as exc_info:
            await dag_executor.executeDAG(context, steps)

        # Check that the error contains info about both phases
        error = exc_info.value
        assert error.has_normal_error()
        assert not error.has_finally_errors()  # Finally step should succeed

        # Finally step should have run
        assert dag_executor._state.completed_steps == {"step1", "finally1"}
        assert dag_executor._state.failed_steps == {"step2"}

    @pytest.mark.asyncio()
    async def test_finally_step_failure_captured(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test that failures in finally steps are captured but don't stop other finally steps."""
        steps = [
            StepConfig(name="step1", plugin="mock_plugin"),
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                config={"fail": True},
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1"],
            ),
            StepConfig(
                name="finally2",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1"],
            ),
        ]

        # Should raise PipelineExecutionError with finally errors
        with pytest.raises(PipelineExecutionError) as exc_info:
            await dag_executor.executeDAG(context, steps)

        error = exc_info.value
        assert not error.has_normal_error()  # Normal phase succeeded
        assert error.has_finally_errors()  # Finally phase had errors
        assert len(error.finally_errors) == 1

        # Both finally steps should have been attempted
        assert dag_executor._state.completed_steps == {"step1", "finally2"}
        assert dag_executor._state.failed_steps == {"finally1"}

    @pytest.mark.asyncio()
    async def test_finally_step_no_fail_on_error_validation(self) -> None:
        """Test that finally steps cannot have fail_on_error=True."""
        with pytest.raises(
            ValueError, match="Finally step 'finally1' cannot have fail_on_error=true"
        ):
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=True,
            )

    @pytest.mark.asyncio()
    async def test_multiple_finally_steps_parallel(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test that multiple independent finally steps can run in parallel."""
        steps = [
            StepConfig(name="step1", plugin="mock_plugin"),
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1"],
            ),
            StepConfig(
                name="finally2",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1"],
            ),
            StepConfig(
                name="finally3",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1"],
            ),
        ]

        await dag_executor.executeDAG(context, steps)

        # All steps should complete
        assert dag_executor._state.completed_steps == {
            "step1",
            "finally1",
            "finally2",
            "finally3",
        }
        assert len(dag_executor._state.failed_steps) == 0

    @pytest.mark.asyncio()
    async def test_finally_step_waits_for_dependency_terminal_state(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test that finally steps wait for dependencies to reach terminal state (completed/failed/skipped)."""
        steps = [
            StepConfig(name="step1", plugin="mock_plugin"),
            StepConfig(
                name="step2",
                plugin="mock_plugin",
                config={"fail": True},
                depends_on=["step1"],
                fail_on_error=False,
            ),
            StepConfig(
                name="step3", plugin="mock_plugin", depends_on=["step2"]
            ),  # Will be skipped
            StepConfig(
                name="finally1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["step1", "step2", "step3"],
            ),
        ]

        await dag_executor.executeDAG(context, steps)

        # Finally step should run after all dependencies reach terminal state
        assert dag_executor._state.completed_steps == {"step1", "finally1"}
        assert dag_executor._state.failed_steps == {"step2"}
        # step3 would normally be skipped when step2 fails

    @pytest.mark.asyncio()
    async def test_mixed_normal_and_finally_steps(
        self, dag_executor: DAGExecutor, context: PipelineContext
    ) -> None:
        """Test pipeline with mix of normal and finally steps."""
        steps = [
            StepConfig(name="setup", plugin="mock_plugin"),
            StepConfig(name="process1", plugin="mock_plugin", depends_on=["setup"]),
            StepConfig(name="process2", plugin="mock_plugin", depends_on=["setup"]),
            StepConfig(
                name="aggregate",
                plugin="mock_plugin",
                depends_on=["process1", "process2"],
            ),
            StepConfig(
                name="cleanup1",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["setup"],
            ),
            StepConfig(
                name="cleanup2",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["process1", "process2"],
            ),
            StepConfig(
                name="final_cleanup",
                plugin="mock_plugin",
                is_finally=True,
                fail_on_error=False,
                depends_on=["cleanup1", "cleanup2"],
            ),
        ]

        await dag_executor.executeDAG(context, steps)

        # All steps should complete
        expected_completed = {
            "setup",
            "process1",
            "process2",
            "aggregate",
            "cleanup1",
            "cleanup2",
            "final_cleanup",
        }
        assert dag_executor._state.completed_steps == expected_completed
        assert len(dag_executor._state.failed_steps) == 0
