"""End-to-end test for interactive agent pipeline with checkpoint fix."""

import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dependency_container import DependencyContainer
from src.core.executor_registry import ExecutorRegistry
from src.core.pipeline_definition import PipelineDefinition
from src.core.step_config import StepConfig


@pytest.mark.asyncio()
async def test_interactive_agent_checkpoint_fix_e2e():
    """Test that interactive agent pipeline works with checkpoint fix."""

    with tempfile.TemporaryDirectory() as tmpdir:
        # Create container with temp artifacts dir
        container = DependencyContainer()
        artifact_manager = container.get_artifact_manager()
        artifact_manager.base_dir = Path(tmpdir)

        # Create test pipeline
        pipeline = PipelineDefinition(
            id="test-interactive-agent",
            name="Test Interactive Agent",
            description="Test pipeline",
            steps=[
                StepConfig(
                    name="collect_data", plugin="agent", config={"mode": "interactive"}
                ),
                StepConfig(
                    name="process_data",
                    plugin="echo",
                    config={},
                    depends_on=["collect_data"],
                ),
            ],
            params=[],
        )

        # Register pipeline
        registry = container.get_pipeline_registry()
        registry.register(pipeline)

        # Create executor
        executor = InteractivePipelineExecutor(container)

        # Mock the agent plugin to suspend with correct pattern
        with patch("src.plugins.core.agent.plugin.AgentPlugin.run") as mock_agent_run:
            from src.core.errors import PluginSuspendedException

            # First call - raise PluginSuspendedException (not PipelineSuspendedException)
            async def mock_suspend(ctx):
                # Create and store mock executor
                mock_executor = MagicMock()
                mock_executor.agent = MagicMock(name="Test Agent")
                mock_executor.context = MagicMock(tools=["resume_pipeline"])
                mock_executor.execute_turn = AsyncMock(
                    return_value=MagicMock(
                        content="Done",
                        pipeline_resumed=False,
                        collected_data={"name": "Test User"},
                    )
                )
                mock_executor.get_collected_data = lambda: {"name": "Test User"}
                mock_executor.get_conversation_history = list

                executor_id = "test-executor-123"
                ExecutorRegistry._executors[executor_id] = mock_executor

                # Raise the correct exception type
                raise PluginSuspendedException(
                    message="Interactive agent session",
                    suspend_info={
                        "executor_id": executor_id,
                        "agent_name": "Test Agent",
                        "session_id": "test-session",
                        "step_name": "agent",
                        "use_unified_executor": True,
                    },
                )

            # Second call - after resume, return success
            async def mock_success(ctx):
                return {"collected_data": {"name": "Test User"}}

            mock_agent_run.side_effect = [mock_suspend, mock_success]

            # Mock CLI handler
            mock_cli = MagicMock()
            mock_cli.start_interactive_session = AsyncMock()
            mock_cli.wait_for_user_input = AsyncMock(return_value="/exit")
            executor.cli_handler = mock_cli

            # Mock echo plugin
            with patch("src.plugins.tools.echo.plugin.EchoPlugin.run") as mock_echo:
                mock_echo.return_value = {"message": "Processed"}

                # Execute pipeline
                success, message = await executor.execute(
                    pipeline=pipeline, params={}, quiet=False, verbose=False
                )

                # Verify success
                assert success is True
                assert message == ""

                # Verify agent was called twice (suspend then resume)
                assert mock_agent_run.call_count == 2

                # Verify echo was called after resume
                assert mock_echo.call_count == 1

                # Clean up
                ExecutorRegistry.remove("test-executor-123")
