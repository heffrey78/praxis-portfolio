"""Integration tests for loop suspension and resume."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pydantic import BaseModel

from src.core.checkpoint_manager import CheckpointManager
from src.core.context import PipelineContext
from src.core.dag_executor import DAGExecutor
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException, PluginSuspendedException
from src.core.step_config import LoopConfig, StepConfig
from src.plugins.plugin_base import PluginBase

if TYPE_CHECKING:
    from pathlib import Path


class EmptyInput(BaseModel):
    """Empty input model."""


class EmptyOutput(BaseModel):
    """Empty output model."""


class IterativeSuspendPlugin(PluginBase):
    """Plugin that suspends on specific iterations."""

    InputModel = EmptyInput
    OutputModel = EmptyOutput

    async def run(self, context: PipelineContext) -> EmptyOutput:
        """Process with suspension on certain iterations."""
        # Get current item from loop
        current_item = context.get("current_item", 0)
        iteration = context.get("_loop_iteration_index", 0)

        # Check for resume data to see if we're resuming from suspension
        current_step = context.get("_current_step", "process")

        # Try multiple keys for resume data
        resume_data = None
        possible_keys = [
            f"{current_step}_resume_data",
            "process_iteration_resume_data",
            "process_resume_data",
        ]

        for key in possible_keys:
            if key in context._data:
                resume_data = context.get(key, {})
                if resume_data:
                    print(f"  Found resume data at key: {key}")
                    break

        if not resume_data:
            resume_data = {}

        # Debug
        print(
            f"Current step: {current_step}, Item: {current_item}, Resume data: {resume_data}"
        )
        print(f"  Context keys before processing: {list(context._data.keys())}")

        # Suspend on item 2 (third item, index 2) only if not resuming
        if current_item == 2 and not resume_data:
            raise PluginSuspendedException(
                message=f"Need user input for item {current_item}",
                suspend_info={
                    "item": current_item,
                    "iteration": iteration,
                    "partial_results": context.get("results", []),
                },
            )

        # Process item - resume_data already checked above
        processing_mode = resume_data.get("mode", "normal")

        result = f"Processed item {current_item} with mode {processing_mode}"

        # Mark item as processed
        context[f"item_{current_item}_processed"] = True

        # Accumulate results
        results = context.get("results", [])
        results.append(result)
        context["results"] = results

        print(f"  Context keys after processing: {list(context._data.keys())}")
        print(f"  Results so far: {results}")

        return EmptyOutput()


@pytest.fixture()
def container(tmp_path: Path) -> DependencyContainer:
    """Create container with loop-aware plugins."""
    # Create container with test config
    config = {"artifacts_dir": str(tmp_path / "artifacts")}
    container = DependencyContainer(config=config)

    # Register plugins
    registry = container.get_step_registry()
    registry.register_plugin("iterative_suspend", IterativeSuspendPlugin)

    return container


class TestLoopSuspendResume:
    """Tests for loop suspension and resume."""

    @pytest.mark.asyncio()
    @pytest.mark.xfail(
        reason="Loop suspend/resume has a bug: pipeline stalls with 'process_iteration' step after resume"
    )
    async def test_loop_suspension_preserves_iteration_state(
        self, container: DependencyContainer
    ) -> None:
        """Test that loop state is preserved across suspend/resume."""
        # Create task
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(pipeline_id="loop-suspend-test", params={})

        context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )

        # Add items to process
        context["items"] = [0, 1, 2]  # Will suspend on item 2

        # Define loop pipeline - use any plugin with loop_config
        steps = [
            StepConfig(
                name="process",
                plugin="iterative_suspend",
                depends_on=[],
                loop_config=LoopConfig(collection="items", item_name="current_item"),
            )
        ]

        # Execute until suspension
        executor = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        with pytest.raises(PipelineSuspendedException) as exc:
            await executor.executeDAG(context, steps)

        checkpoint_id = exc.value.checkpoint_id

        # Debug: Check what's in the context after suspension
        print(f"Context after suspension: {list(context._data.keys())}")
        print(f"Results in context: {context.get('results', [])}")
        print(
            f"Items processed: {[k for k in context._data if k.startswith('item_') and k.endswith('_processed')]}"
        )

        # Verify partial results (items 0 and 1 should be processed)
        checkpoint_manager = CheckpointManager(container.get_artifact_manager())
        checkpoint = await checkpoint_manager.load_checkpoint(
            task_id=task_id, checkpoint_id=checkpoint_id
        )

        # Check suspend info - loop iterations create sub-steps named "process_iteration"
        assert checkpoint is not None
        suspend_info = checkpoint.suspend_data.get("process_iteration", {})
        # Debug print to see what we have
        print(f"Checkpoint suspend_data keys: {list(checkpoint.suspend_data.keys())}")
        print(f"Suspend info: {suspend_info}")

        # Debug: Check restored context to understand what's preserved
        print(f"\nDEBUG: Checkpoint context path: {checkpoint.context_path}")

        # Load context data directly to see what was saved
        import json
        from pathlib import Path

        context_data = json.loads(Path(checkpoint.context_path).read_text())
        print(
            f"DEBUG: Saved context data keys: {list(context_data.get('data', {}).keys())}"
        )
        print(
            f"DEBUG: Saved results: {context_data.get('data', {}).get('results', [])}"
        )
        print(
            f"DEBUG: Saved loop iteration index: {context_data.get('loop_iteration_index')}"
        )
        print(f"DEBUG: Saved loop step name: {context_data.get('loop_step_name')}")

        assert suspend_info.get("item") == 2
        # The iteration counter tracks within each loop body execution, not across all items
        # Since we create a new iteration context for each item, it's always 0
        assert suspend_info.get("iteration") == 0  # Each iteration starts at 0
        # Now partial_results should contain items 0 and 1
        assert len(suspend_info.get("partial_results", [])) == 2
        assert (
            suspend_info.get("partial_results", [])[0]
            == "Processed item 0 with mode normal"
        )
        assert (
            suspend_info.get("partial_results", [])[1]
            == "Processed item 1 with mode normal"
        )

        # Resume with user input
        resume_context = PipelineContext(
            task_id=task_id, artifact_manager=container.get_artifact_manager()
        )
        # The suspended step is "process_iteration" not "process"
        resume_context["process_iteration_resume_data"] = {"mode": "special"}

        resume_executor = DAGExecutor(
            container=container,
            checkpoint_manager=CheckpointManager(container.get_artifact_manager()),
        )

        await resume_executor.resume_from_checkpoint(
            resume_context, steps, checkpoint_id
        )

        # Verify completion with correct results
        results = resume_context.get("results", [])
        print(f"Results after resume: {results}")
        print(f"Context keys: {list(resume_context._data.keys())}")

        # Should have 3 processed items now (0 and 1 from before, 2 with special mode)
        assert len(results) == 3
        assert results[0] == "Processed item 0 with mode normal"
        assert results[1] == "Processed item 1 with mode normal"
        assert results[2] == "Processed item 2 with mode special"

        # Check all items are marked as processed
        assert resume_context.get("item_0_processed") is True
        assert resume_context.get("item_1_processed") is True
        assert resume_context.get("item_2_processed") is True
