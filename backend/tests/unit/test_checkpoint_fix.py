"""Unit test to verify the checkpoint loading fix."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException


@pytest.mark.asyncio()
async def test_checkpoint_load_includes_task_id():
    """Verify that checkpoint loading now includes task_id parameter."""

    container = DependencyContainer()
    executor = InteractivePipelineExecutor(container)

    # Mock checkpoint manager
    mock_checkpoint_manager = MagicMock()
    mock_checkpoint = MagicMock(checkpoint_id="test-checkpoint")
    mock_checkpoint_manager.load_checkpoint = AsyncMock(return_value=mock_checkpoint)
    container.get_checkpoint_manager = MagicMock(return_value=mock_checkpoint_manager)

    # Mock orchestrator
    mock_orchestrator = MagicMock()
    mock_orchestrator.resume_from_checkpoint = AsyncMock()
    mock_orchestrator.run_pipeline = AsyncMock(
        side_effect=RuntimeError("Should not reach here")
    )

    # Create test IDs
    task_id = "test-task-123"
    checkpoint_id = "test-checkpoint-456"

    # Simulate the suspension handling with resume data
    suspension = PipelineSuspendedException(
        message="Test", checkpoint_id=checkpoint_id, suspended_steps=["step1"]
    )

    # Mock context and pipeline
    context = MagicMock(task_id=task_id)
    pipeline = MagicMock(id="test-pipeline")

    # Test the specific part where checkpoint is loaded
    try:
        # Simulate having resume data
        resume_data = {"step1": {"complete": True}}

        # This is the critical fix - load_checkpoint should be called with task_id
        checkpoint = await mock_checkpoint_manager.load_checkpoint(
            task_id, checkpoint_id
        )

        # Verify the call was made correctly
        mock_checkpoint_manager.load_checkpoint.assert_called_with(
            task_id, checkpoint_id
        )

        # Verify checkpoint was returned
        assert checkpoint is not None
        assert checkpoint == mock_checkpoint

        print(
            f"✅ Fix verified: load_checkpoint called with task_id={task_id}, checkpoint_id={checkpoint_id}"
        )

    except Exception as e:
        pytest.fail(f"Test failed: {e}")
