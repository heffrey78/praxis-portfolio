"""Integration test to reproduce the agent resume error."""

import logging
from unittest.mock import AsyncMock, patch

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dependency_container import DependencyContainer
from src.core.errors import PluginSuspendedException
from src.core.execution_context import create_execution_context
from src.core.orchestrator import PipelineOrchestrator

logger = logging.getLogger(__name__)


@pytest.mark.asyncio()
async def test_agent_resume_pipeline_error():
    """Test that reproduces the exact error when agent resumes pipeline."""

    # Setup
    container = DependencyContainer()
    pipeline_registry = container.get_pipeline_registry()
    pipeline_def = pipeline_registry.get("interactive-agent-test")

    # Create context
    task_id = "test-agent-resume-error"
    context = create_execution_context(task_id=task_id, container=container)

    # Create orchestrator
    orchestrator = PipelineOrchestrator(container)

    # Mock the interactive executor to simulate resume_pipeline being called
    with patch(
        "src.cli.interactive_pipeline_executor.InteractivePipelineExecutor"
    ) as mock_executor_class:
        mock_executor = AsyncMock(spec=InteractivePipelineExecutor)
        mock_executor_class.return_value = mock_executor

        # Simulate the agent collecting data and calling resume_pipeline
        collected_data = {
            "full_name": "Justin Winter",
            "email": "justinlevi@gmail.com",
            "physical_address": "59 Deer cliff rd",
            "birth_date": "05 10 1978",
        }

        # Configure the mock to raise PipelineResumeException when execute is called
        from src.plugins.core.agent.pipeline_tools import PipelineResumeException

        mock_executor.execute.side_effect = PipelineResumeException(
            collected_data=collected_data
        )

        # First execution - agent suspends
        with pytest.raises(PluginSuspendedException) as exc_info:
            await orchestrator.run_pipeline("interactive-agent-test", context)

        # Get suspension info
        suspend_info = exc_info.value.suspend_info
        assert suspend_info is not None
        assert "executor_id" in suspend_info

        # Now simulate resume with the collected data
        resume_data = {
            "collect_data": {"complete": True, "collected_data": collected_data}
        }

        # Create new context for resume
        resume_context = create_execution_context(
            task_id=task_id, container=container, resume_data=resume_data
        )

        # This is where the error should occur
        with pytest.raises(AttributeError) as error_info:
            await orchestrator.run_pipeline("interactive-agent-test", resume_context)

        # Verify we got the expected error
        assert "'str' object has no attribute 'get'" in str(error_info.value)

        logger.info("Successfully reproduced the error!")
        logger.info(f"Error: {error_info.value}")

        # Verify the root cause
        logger.info("\n=== ROOT CAUSE ANALYSIS ===")
        logger.info("1. Agent plugin suspended for interactive mode")
        logger.info("2. User provided data and resume_pipeline was called")
        logger.info("3. Pipeline resumed with collect_data_resume_data in context")
        logger.info("4. But agent plugin didn't set its output (collect_data)")
        logger.info("5. Downstream step tried to access ${collect_data.transcript}")
        logger.info(
            "6. Connection resolution failed with 'str' object has no attribute 'get'"
        )


@pytest.mark.asyncio()
async def test_agent_resume_fix_validation():
    """Test that validates the fix for agent resume."""

    # This test will verify that after applying the fix:
    # 1. The agent plugin checks for resume data
    # 2. It reconstructs the full AgentOutput
    # 3. Downstream steps can access the output correctly

    pytest.skip("Fix not yet implemented - this test validates the solution")
