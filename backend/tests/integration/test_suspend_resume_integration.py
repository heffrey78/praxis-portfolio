"""Integration tests for complete suspend/resume workflow."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Optional

import pytest
from pydantic import BaseModel, Field

from src.core.checkpoint_manager import CheckpointManager
from src.core.context import PipelineContext
from src.core.dag_executor import DAGExecutor
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException, PluginSuspendedException
from src.core.step_config import StepConfig
from src.plugins.plugin_base import PluginBase

if TYPE_CHECKING:
    from pathlib import Path


class UserInputRequest(BaseModel):
    """Model for user input request during suspension."""

    prompt: str = Field(..., description="Prompt for user")
    options: list[str] = Field(default_factory=list, description="Available options")
    default: Optional[str] = Field(None, description="Default value")


class UserInputResponse(BaseModel):
    """Model for user input response."""

    user_choice: str = Field(..., description="User's choice")
    continue_execution: bool = Field(True, description="Whether to continue")


class EmptyInput(BaseModel):
    """Empty input model."""


class EmptyOutput(BaseModel):
    """Empty output model."""


class InteractivePlugin(PluginBase):
    """Plugin that requests user interaction."""

    InputModel = EmptyInput
    OutputModel = EmptyOutput

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.execution_count = 0

    async def run(self, context: PipelineContext) -> EmptyOutput:
        """Execute with potential suspension."""
        self.execution_count += 1

        # Check if we have resume data (indicates we're resuming from suspension)
        # Try to get current step from context attribute or data
        current_step = getattr(context, "_current_step", None) or context.get(
            "_current_step", "get_input"
        )
        resume_data_key = f"{current_step}_resume_data"
        resume_data = context.get(resume_data_key, {})

        # If no resume data, this is first execution - request suspension
        if not resume_data:
            context["pre_suspend_data"] = "data_before_suspension"

            raise PluginSuspendedException(
                message="User input required",
                suspend_info={
                    "prompt": "Select processing mode",
                    "options": ["fast", "accurate", "balanced"],
                    "execution_count": self.execution_count,
                },
                resume_schema={
                    "type": "object",
                    "properties": {
                        "user_choice": {"type": "string"},
                        "continue_execution": {"type": "boolean"},
                    },
                    "required": ["user_choice"],
                },
            )

        # Resume execution - process with user input
        user_choice = resume_data.get("user_choice", "balanced")

        # Simulate processing based on user choice
        result = {
            "fast": "Quick processing completed",
            "accurate": "Detailed processing completed",
            "balanced": "Balanced processing completed",
        }.get(user_choice, "Default processing completed")

        context["processing_result"] = result
        context["post_resume_data"] = "data_after_resumption"

        return EmptyOutput()


class AccumulatorPlugin(PluginBase):
    """Plugin that accumulates data across suspensions."""

    InputModel = EmptyInput
    OutputModel = EmptyOutput

    async def run(self, context: PipelineContext) -> EmptyOutput:
        """Accumulate data."""
        # Get current accumulated value
        current = context.get("accumulated_value", 0)

        # Add to it
        increment = context.get("increment", 1)
        new_value = current + increment

        context["accumulated_value"] = new_value
        context["accumulation_history"] = context.get("accumulation_history", []) + [
            new_value
        ]

        return EmptyOutput()


@pytest.fixture()
def test_dir(tmp_path: Path) -> Path:
    """Create test directory structure."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    return tmp_path


@pytest.fixture()
def container(test_dir: Path) -> DependencyContainer:
    """Create dependency container with all services."""
    # Create container with test config
    config = {"artifacts_dir": str(test_dir / "artifacts")}
    container = DependencyContainer(config=config)

    # Register plugins
    registry = container.get_step_registry()
    registry.register_plugin("interactive", InteractivePlugin)
    registry.register_plugin("accumulator", AccumulatorPlugin)

    return container


class TestSuspendResumeIntegration:
    """Integration tests for suspend/resume workflow."""

    @pytest.mark.asyncio()
    async def test_simple_suspend_resume_workflow(
        self, container: DependencyContainer
    ) -> None:
        """Test basic suspend and resume workflow."""
        # Create task
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(
            pipeline_id="test-pipeline", params={"mode": "interactive"}
        )

        # Create context
        context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )
        context["initial_data"] = "test_value"

        # Define pipeline
        steps = [
            StepConfig(name="get_input", plugin="interactive", depends_on=[]),
            StepConfig(name="process", plugin="accumulator", depends_on=["get_input"]),
        ]

        # Create executor with checkpoint manager
        checkpoint_manager = CheckpointManager(container.get_artifact_manager())
        executor = DAGExecutor(
            container=container, checkpoint_manager=checkpoint_manager
        )

        # Execute until suspension
        checkpoint_id = None
        try:
            await executor.executeDAG(context, steps)
            pytest.fail("Expected PipelineSuspendedException")
        except PipelineSuspendedException as e:
            checkpoint_id = e.checkpoint_id
            assert e.suspended_steps == ["get_input"]

        # Verify checkpoint was created
        assert checkpoint_id is not None

        # Verify task shows as suspended
        task_info = task_manager.get_task_details(task_id)
        assert task_info is not None
        assert task_info["status"] == "suspended"

        # Prepare resume context
        resume_context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )

        # Add resume data
        resume_context["get_input_resume_data"] = {
            "user_choice": "accurate",
            "continue_execution": True,
        }

        # Create new executor for resume
        resume_executor = DAGExecutor(
            container=container, checkpoint_manager=checkpoint_manager
        )

        # Resume execution
        await resume_executor.resume_from_checkpoint(
            resume_context, steps, checkpoint_id
        )

        # Verify completion
        assert (
            resume_context.get("processing_result") == "Detailed processing completed"
        )
        # Note: pre_suspend_data was in original context, not preserved across suspension
        assert resume_context.get("post_resume_data") == "data_after_resumption"
        assert resume_context.get("accumulated_value") == 1

    @pytest.mark.asyncio()
    async def test_multiple_suspend_resume_cycles(
        self, container: DependencyContainer
    ) -> None:
        """Test multiple suspend/resume cycles in same pipeline."""

        # Create custom plugin that suspends multiple times
        class MultiSuspendPlugin(PluginBase):
            InputModel = EmptyInput
            OutputModel = EmptyOutput

            async def run(self, context: PipelineContext) -> EmptyOutput:
                # Check if we're resuming from a suspension
                resume_data = context.get("multi_resume_data", {})

                # Track suspension count
                suspension_count = context.get("suspension_count", 0)

                # If we have resume data, we just resumed from a suspension
                if resume_data:
                    # We've completed a suspension cycle
                    # Check if we need to suspend again
                    if suspension_count < 2:
                        # Increment count and suspend again
                        suspension_count += 1
                        context["suspension_count"] = suspension_count
                        raise PluginSuspendedException(
                            message=f"Suspension {suspension_count}",
                            suspend_info={"suspension_number": suspension_count},
                        )
                    # We've done 2 suspensions, complete
                    context["final_result"] = "Completed after 2 suspensions"
                    return EmptyOutput()
                # First run - suspend for the first time
                suspension_count = 1
                context["suspension_count"] = suspension_count
                raise PluginSuspendedException(
                    message=f"Suspension {suspension_count}",
                    suspend_info={"suspension_number": suspension_count},
                )

                # This should never be reached
                return EmptyOutput()

        # Register plugin
        registry = container.get_step_registry()
        registry.register_plugin("multi_suspend", MultiSuspendPlugin)

        # Create task and context
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(
            pipeline_id="multi-suspend-pipeline", params={}
        )

        context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )

        steps = [StepConfig(name="multi", plugin="multi_suspend", depends_on=[])]

        # First execution - should suspend
        executor1 = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        with pytest.raises(PipelineSuspendedException) as exc1:
            await executor1.executeDAG(context, steps)

        checkpoint1 = exc1.value.checkpoint_id

        # First resume - should suspend again
        # Note: The context will be restored from checkpoint, including call_count=1
        resume_context1 = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )
        resume_context1["multi_resume_data"] = {"continue": True}

        executor2 = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        try:
            await executor2.resume_from_checkpoint(resume_context1, steps, checkpoint1)
            pytest.fail("Expected PipelineSuspendedException on first resume")
        except PipelineSuspendedException as exc2:
            checkpoint2 = exc2.checkpoint_id
            assert checkpoint2 != checkpoint1  # Should be new checkpoint

        # Second resume - should complete
        resume_context2 = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )
        resume_context2["multi_resume_data"] = {"continue": True}

        executor3 = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        await executor3.resume_from_checkpoint(resume_context2, steps, checkpoint2)

        # Verify completion
        assert resume_context2.get("final_result") == "Completed after 2 suspensions"
        assert resume_context2.get("suspension_count") == 2

    @pytest.mark.asyncio()
    async def test_parallel_steps_suspension(
        self, container: DependencyContainer
    ) -> None:
        """Test suspension with parallel steps."""
        # Create task
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(pipeline_id="parallel-suspend", params={})

        context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )

        # Pipeline with parallel interactive steps
        steps = [
            StepConfig(name="input1", plugin="interactive", depends_on=[]),
            StepConfig(name="input2", plugin="interactive", depends_on=[]),
            StepConfig(
                name="combine", plugin="accumulator", depends_on=["input1", "input2"]
            ),
        ]

        executor = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        # Execute - both parallel steps should suspend
        with pytest.raises(PipelineSuspendedException) as exc:
            await executor.executeDAG(context, steps)

        # Both steps should be suspended
        assert sorted(exc.value.suspended_steps) == ["input1", "input2"]

        # Resume with data for both steps
        resume_context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )
        resume_context["input1_resume_data"] = {"user_choice": "fast"}
        resume_context["input2_resume_data"] = {"user_choice": "accurate"}

        resume_executor = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        await resume_executor.resume_from_checkpoint(
            resume_context, steps, exc.value.checkpoint_id
        )

        # Verify both branches completed
        assert (
            "processing_result" in resume_context
        )  # From one of the interactive plugins
        assert resume_context.get("accumulated_value") == 1  # From accumulator
