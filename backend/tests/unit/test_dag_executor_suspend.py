"""Unit tests for DAGExecutor suspend/resume functionality."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, List
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import BaseModel

from src.core.checkpoint_manager import CheckpointManager
from src.core.context import PipelineContext
from src.core.dag_executor import DAGExecutor, StepStatus
from src.core.dag_state import DAGState
from src.core.errors import PipelineSuspendedException, PluginSuspendedException
from src.core.step_config import StepConfig
from src.core.step_registry import StepRegistry
from src.models.checkpoint import PipelineCheckpoint
from src.plugins.plugin_base import PluginBase

if TYPE_CHECKING:
    from src.core.dag_executor import StepProgress


class MockInput(BaseModel):
    """Input model for mock plugin."""

    value: str = "test"


class MockOutput(BaseModel):
    """Output model for mock plugin."""

    result: str


class MockSuspendablePlugin(PluginBase):
    """Mock plugin that can suspend execution."""

    InputModel = MockInput
    OutputModel = MockOutput

    def __init__(self, suspend_on_run: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.suspend_on_run = suspend_on_run
        self.run_count = 0

    async def run(self, context: PipelineContext) -> MockOutput:
        """Run method that may suspend."""
        self.run_count += 1

        if self.suspend_on_run and self.run_count == 1:
            raise PluginSuspendedException(
                message="User interaction required",
                suspend_info={"run_count": self.run_count, "data": "test_data"},
            )

        result = f"completed_run_{self.run_count}"
        context["result"] = result
        return MockOutput(result=result)


class TestDAGExecutorSuspension:
    """Tests for DAGExecutor suspension functionality."""

    @pytest.fixture()
    def checkpoint_manager(self) -> Mock:
        """Create mock checkpoint manager."""
        manager = Mock(spec=CheckpointManager)
        manager.create_checkpoint = AsyncMock(return_value="chk-123")
        manager.load_checkpoint = AsyncMock()
        manager.start_resume = AsyncMock(return_value=True)
        manager.complete_resume = AsyncMock()
        manager.restore_dag_state = AsyncMock()
        manager.restore_context = AsyncMock()
        return manager

    @pytest.fixture()
    def step_registry(self) -> StepRegistry:
        """Create step registry with suspendable plugin."""
        # Create a mock container
        container = Mock()
        container.get_artifact_manager.return_value = Mock()
        container.get_service_registry.return_value = Mock()

        registry = StepRegistry(container)
        registry.register_plugin("suspendable", MockSuspendablePlugin)
        registry.register_plugin("normal", MockSuspendablePlugin)
        return registry

    @pytest.fixture()
    def context(self) -> PipelineContext:
        """Create pipeline context."""
        artifact_manager = Mock()
        artifact_manager.get_task_dir.return_value = "/tmp/artifacts"

        context = PipelineContext(task_id="task-123", artifact_manager=artifact_manager)
        return context

    @pytest.mark.asyncio()
    async def test_plugin_suspension_creates_checkpoint(
        self,
        step_registry: StepRegistry,
        checkpoint_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test that plugin suspension creates a checkpoint."""
        # Create executor with checkpoint manager
        executor = DAGExecutor(
            container=step_registry, checkpoint_manager=checkpoint_manager
        )

        # Configure plugin to suspend by mocking get_plugin
        step_registry.get_plugin = Mock(  # type: ignore[method-assign]
            side_effect=lambda name, config=None: MockSuspendablePlugin(
                suspend_on_run=True
            )
            if name == "suspendable"
            else Mock()
        )

        steps = [StepConfig(name="suspend_step", plugin="suspendable", depends_on=[])]

        # Execute should raise PipelineSuspendedException
        with pytest.raises(PipelineSuspendedException) as exc_info:
            await executor.executeDAG(context, steps)

        # Verify exception details
        assert exc_info.value.checkpoint_id == "chk-123"
        assert exc_info.value.suspended_steps == ["suspend_step"]

        # Verify checkpoint was created
        checkpoint_manager.create_checkpoint.assert_called_once()
        call_args = checkpoint_manager.create_checkpoint.call_args
        assert call_args.kwargs["task_id"] == "task-123"
        assert call_args.kwargs["suspended_at_steps"] == ["suspend_step"]

    @pytest.mark.asyncio()
    async def test_multiple_parallel_suspensions(
        self,
        step_registry: StepRegistry,
        checkpoint_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test handling multiple parallel step suspensions."""
        # Configure plugin to suspend by mocking get_plugin
        # Create separate instances for each call to ensure independent execution
        step_registry.get_plugin = Mock(  # type: ignore[method-assign]
            side_effect=lambda name, config=None: MockSuspendablePlugin(
                suspend_on_run=True
            )
            if name == "suspendable"
            else Mock()
        )

        steps = [
            StepConfig(name="step1", plugin="suspendable", depends_on=[]),
            StepConfig(name="step2", plugin="suspendable", depends_on=[]),
        ]

        # Create executor
        executor = DAGExecutor(
            container=step_registry, checkpoint_manager=checkpoint_manager
        )

        # Execute should eventually create checkpoint
        with pytest.raises(PipelineSuspendedException) as exc_info:
            await executor.executeDAG(context, steps)

        # Both steps should be suspended
        assert sorted(exc_info.value.suspended_steps) == ["step1", "step2"]

    @pytest.mark.asyncio()
    async def test_resume_from_checkpoint(
        self,
        step_registry: StepRegistry,
        checkpoint_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test resuming execution from checkpoint."""
        executor = DAGExecutor(
            container=step_registry, checkpoint_manager=checkpoint_manager
        )

        # Configure checkpoint manager for resume
        from datetime import datetime, timedelta, timezone

        now = datetime.now(timezone.utc)
        checkpoint = PipelineCheckpoint(
            checkpoint_id="chk-123",
            task_id="task-123",
            pipeline_id="test-pipeline",
            created_at=now,
            expires_at=now + timedelta(hours=24),
            suspended_at_steps=["suspend_step"],
            suspend_data={"suspend_step": {"data": "saved"}},
            suspend_reasons={"suspend_step": "User interaction"},
            dag_state_path="/tmp/dag_state.json",
            context_path="/tmp/context.json",
        )
        checkpoint_manager.load_checkpoint.return_value = checkpoint

        # Create DAG state for restore
        steps = [StepConfig(name="suspend_step", plugin="suspendable", depends_on=[])]
        dag_state = DAGState(steps)
        dag_state.mark_step_suspended("suspend_step")
        checkpoint_manager.restore_dag_state.return_value = dag_state

        # Configure plugin to not suspend on second run
        plugin = MockSuspendablePlugin(suspend_on_run=False)
        step_registry.get_plugin = Mock(return_value=plugin)  # type: ignore[method-assign]

        # Add resume data to context
        context["suspend_step_resume_data"] = {"user_input": "continue"}

        # Resume execution
        await executor.resume_from_checkpoint(context, steps, "chk-123")

        # Verify checkpoint operations
        checkpoint_manager.load_checkpoint.assert_called_once_with(
            task_id="task-123", checkpoint_id="chk-123"
        )
        checkpoint_manager.start_resume.assert_called_once_with("chk-123")
        checkpoint_manager.complete_resume.assert_called_once_with("chk-123")

        # Verify plugin was executed
        assert context.get("result") == "completed_run_1"

    @pytest.mark.asyncio()
    async def test_progress_callback_for_suspended_step(
        self,
        step_registry: StepRegistry,
        checkpoint_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test that progress callback is called for suspended steps."""
        progress_updates: List[StepProgress] = []

        def capture_progress(progress: StepProgress) -> None:
            progress_updates.append(progress)

        executor = DAGExecutor(
            container=step_registry, checkpoint_manager=checkpoint_manager
        )
        executor.set_progress_callback(capture_progress)

        # Configure plugin to suspend by mocking get_plugin
        step_registry.get_plugin = Mock(  # type: ignore[method-assign]
            side_effect=lambda name, config=None: MockSuspendablePlugin(
                suspend_on_run=True
            )
            if name == "suspendable"
            else Mock()
        )

        steps = [StepConfig(name="suspend_step", plugin="suspendable", depends_on=[])]

        # Execute
        with pytest.raises(PipelineSuspendedException):
            await executor.executeDAG(context, steps)

        # Find suspended status update
        suspended_updates = [
            p
            for p in progress_updates
            if p.status == StepStatus.SUSPENDED and p.step_name == "suspend_step"
        ]

        assert len(suspended_updates) == 1
        assert suspended_updates[0].error is not None

    @pytest.mark.asyncio()
    async def test_no_checkpoint_without_manager(
        self, step_registry: StepRegistry, context: PipelineContext
    ) -> None:
        """Test that suspension works without checkpoint manager."""
        # Create executor without checkpoint manager
        executor = DAGExecutor(container=step_registry)

        # Configure plugin to suspend by mocking get_plugin
        step_registry.get_plugin = Mock(  # type: ignore[method-assign]
            side_effect=lambda name, config=None: MockSuspendablePlugin(
                suspend_on_run=True
            )
            if name == "suspendable"
            else Mock()
        )

        steps = [StepConfig(name="suspend_step", plugin="suspendable", depends_on=[])]

        # Execute should complete normally (no checkpoint created)
        await executor.executeDAG(context, steps)

        # Step should be marked as suspended in state
        assert "suspend_step" in executor._state.suspended_steps

    @pytest.mark.asyncio()
    async def test_mixed_suspended_and_completed_steps(
        self,
        step_registry: StepRegistry,
        checkpoint_manager: Mock,
        context: PipelineContext,
    ) -> None:
        """Test pipeline with mix of suspended and completed steps."""
        executor = DAGExecutor(
            container=step_registry, checkpoint_manager=checkpoint_manager
        )

        # Configure one plugin to suspend, one to complete
        step_registry.get_plugin = Mock(  # type: ignore[method-assign]
            side_effect=lambda name, config=None: MockSuspendablePlugin(
                suspend_on_run=True
            )
            if name == "suspendable"
            else MockSuspendablePlugin(suspend_on_run=False)
        )

        steps = [
            StepConfig(name="normal_step", plugin="normal", depends_on=[]),
            StepConfig(name="suspend_step", plugin="suspendable", depends_on=[]),
        ]

        # Execute
        with pytest.raises(PipelineSuspendedException) as exc_info:
            await executor.executeDAG(context, steps)

        # Verify states
        assert "normal_step" in executor._state.completed_steps
        assert "suspend_step" in executor._state.suspended_steps
        assert exc_info.value.suspended_steps == ["suspend_step"]
