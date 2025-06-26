"""Test to verify the checkpoint loading bug is fixed."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException
from src.core.executor_registry import ExecutorRegistry


@pytest.mark.asyncio()
async def test_checkpoint_load_with_task_id():
    """Test that checkpoint loading includes task_id parameter."""

    container = DependencyContainer()
    executor = InteractivePipelineExecutor(container)

    # Mock checkpoint manager
    mock_checkpoint_manager = MagicMock()
    mock_checkpoint = MagicMock()
    mock_checkpoint_manager.load_checkpoint = AsyncMock(return_value=mock_checkpoint)
    container.get_checkpoint_manager = MagicMock(return_value=mock_checkpoint_manager)

    # Mock orchestrator
    mock_orchestrator = MagicMock()
    mock_orchestrator.resume_from_checkpoint = AsyncMock()

    # Create suspension with checkpoint ID
    task_id = "test-task-123"
    checkpoint_id = "test-checkpoint-456"

    suspension = PipelineSuspendedException(
        message="Test suspension",
        checkpoint_id=checkpoint_id,
        suspended_steps=["step1"],
        suspend_info={
            "use_unified_executor": True,
            "executor_id": "test-executor",
            "session_id": "test-session",
            "agent_name": "Test Agent",
        },
    )

    # Create mock executor
    mock_unified_executor = MagicMock()
    mock_unified_executor.agent = MagicMock(name="Test Agent")
    mock_unified_executor.context = MagicMock(tools=["resume_pipeline"])
    mock_unified_executor.execute_turn = AsyncMock(
        return_value=MagicMock(
            content="Done", pipeline_resumed=False, collected_data={"test": "data"}
        )
    )
    mock_unified_executor.get_collected_data = lambda: {"test": "data"}
    mock_unified_executor.get_conversation_history = list

    ExecutorRegistry._executors["test-executor"] = mock_unified_executor

    # Mock CLI handler
    mock_cli = MagicMock()
    mock_cli.start_interactive_session = AsyncMock()
    mock_cli.wait_for_user_input = AsyncMock(return_value="/exit")
    executor.cli_handler = mock_cli

    try:
        # Handle the suspension
        resume_data = await executor._handle_agent_suspension(
            suspension, task_id, MagicMock(), "test-pipeline"
        )

        # Verify resume data was returned
        assert resume_data is not None

        # Now simulate the resume flow
        await executor._run_with_suspension_handling(
            mock_orchestrator,
            MagicMock(id="test-pipeline"),
            MagicMock(task_id=task_id),
            task_id,
        )

        # CRITICAL: Verify checkpoint was loaded with BOTH task_id and checkpoint_id
        mock_checkpoint_manager.load_checkpoint.assert_called_with(
            task_id, checkpoint_id
        )

    finally:
        ExecutorRegistry.remove("test-executor")
