"""Refactored tests for interactive pipeline executor using new test fixtures.

This demonstrates how the new test fixtures and helpers simplify test code.
"""

from unittest.mock import AsyncMock

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dialogue_config import DialogueMode
from src.core.errors import PipelineSuspendedException
from src.core.pipeline_config import ExecutionConfiguration, ExecutionMode
from tests.async_helpers import AsyncTestContext, async_test
from tests.fixtures import MockFactory, PipelineBuilder, StepBuilder, TestDataFactory
from tests.mock_factories import (
    AgentMockFactory,
    DialogueMockFactory,
    PipelineExecutorMockFactory,
)


class TestInteractivePipelineExecutorRefactored:
    """Refactored test class demonstrating simplified test patterns."""

    @pytest.fixture()
    def container(self):
        """Create test dependency container with all required mocks."""
        return MockFactory.container()

    @pytest.fixture()
    def executor(self, container):
        """Create test executor with proper initialization."""
        executor = InteractivePipelineExecutor(container)
        # Use mock factory for CLI handler
        executor.cli_handler = DialogueMockFactory.create_cli_handler()
        return executor

    @pytest.fixture()
    def pipeline_config(self):
        """Create a standard pipeline configuration for testing."""
        return (
            PipelineBuilder("test-pipeline", "Test Pipeline", "test-task-123")
            .with_mode(ExecutionMode.INTERACTIVE)
            .with_dialogue(DialogueMode.DIRECT, ["/exit"])
            .with_steps(
                StepBuilder("collect_data", "data_collector").build(),
                StepBuilder("process", "processor")
                .with_dependencies("collect_data")
                .build(),
            )
            .build()
        )

    @pytest.fixture()
    def suspension_exception(self):
        """Create a standard suspension exception for testing."""
        return PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
                "agent_model": "gpt-4",  # Added missing field
            },
        )

    @async_test(timeout=5.0)
    async def test_handle_exit_command_unified_executor(
        self, executor, suspension_exception, container
    ):
        """Test /exit command handling in unified executor mode - simplified version."""
        async with AsyncTestContext() as ctx:
            # Use mock factories to create agent executor
            mock_executor = AgentMockFactory.create_agent_executor(
                executor_id="test-executor", agent_name="Test Agent", tools=[]
            )

            # Set up dialogue responses
            executor.cli_handler.input_queue = ["/exit"]

            # Patch ExecutorRegistry where it's imported
            from unittest.mock import MagicMock, patch

            with patch("src.core.executor_registry.ExecutorRegistry") as mock_registry:
                mock_registry.get.return_value = mock_executor
                mock_registry.remove.return_value = None

                # Also patch AgentService to avoid file system dependencies
                mock_agent_service = MagicMock()
                mock_agent_service.cleanup = AsyncMock()

                with patch(
                    "src.cli.interactive_pipeline_executor.AgentService"
                ) as mock_agent_service_class:
                    mock_agent_service_class.return_value = mock_agent_service

                    # Execute with proper context
                    context = TestDataFactory.execution_context(
                        task_id="test-task", container=container
                    )

                    result = await executor._handle_agent_suspension(
                        suspension=suspension_exception,
                        task_id="test-task",
                        context=context,
                        pipeline_id="test-pipeline",
                    )

                    # Verify using cleaner assertions
                    assert result is not None
                    assert result["collect_data"]["complete"] is True
                    assert "collected_data" in result["collect_data"]
                    assert "conversation_history" in result["collect_data"]

    @async_test(timeout=5.0)
    async def test_agent_pipeline_resume(
        self, executor, suspension_exception, container
    ):
        """Test agent-initiated pipeline resume - simplified version."""
        async with AsyncTestContext() as ctx:
            # Create mock executor with agent response behavior
            from src.core.agent_executor import AgentResponse

            mock_executor = AgentMockFactory.create_agent_executor(
                executor_id="test-executor", agent_name="Test Agent"
            )

            # Override execute_turn to return specific response
            async def custom_execute_turn(user_input: str) -> AgentResponse:
                return AgentResponse(
                    content="Resuming pipeline...",
                    pipeline_resumed=True,
                    collected_data={"status": "completed"},
                )

            mock_executor.execute_turn = AsyncMock(side_effect=custom_execute_turn)

            # Set up dialogue
            executor.cli_handler.input_queue = ["complete the task"]

            # Patch ExecutorRegistry where it's imported
            from unittest.mock import patch

            with patch("src.core.executor_registry.ExecutorRegistry") as mock_registry:
                mock_registry.get.return_value = mock_executor
                mock_registry.remove.return_value = None

                # Also patch AgentService to avoid file system dependencies
                from unittest.mock import MagicMock

                mock_agent_service = MagicMock()
                mock_agent_service.cleanup = AsyncMock()

                with patch(
                    "src.cli.interactive_pipeline_executor.AgentService"
                ) as mock_agent_service_class:
                    mock_agent_service_class.return_value = mock_agent_service

                    context = TestDataFactory.execution_context(
                        task_id="test-task", container=container
                    )

                    result = await executor._handle_agent_suspension(
                        suspension=suspension_exception,
                        task_id="test-task",
                        context=context,
                        pipeline_id="test-pipeline",
                    )

                # Verify pipeline was resumed
                assert result is not None
                assert result["collect_data"]["complete"] is True
                mock_executor.execute_turn.assert_awaited_once()


# Example of how to create complex test scenarios with minimal setup
class TestComplexScenarios:
    """Test complex scenarios with simplified setup."""

    @async_test(timeout=10.0)
    async def test_full_pipeline_with_suspension_and_resume(self):
        """Test complete pipeline execution with suspension and resume."""
        async with AsyncTestContext() as ctx:
            # Create all required components with factories
            container = MockFactory.container()

            # Create pipeline configuration
            pipeline_config = (
                PipelineBuilder("complex-pipeline", "Complex Pipeline")
                .with_mode(ExecutionMode.INTERACTIVE)
                .with_dialogue(DialogueMode.DIRECT, responses=["yes", "continue"])
                .with_steps(
                    StepBuilder("fetch", "fetcher").build(),
                    StepBuilder("validate", "validator")
                    .with_dependencies("fetch")
                    .build(),
                    StepBuilder("process", "processor")
                    .with_dependencies("validate")
                    .build(),
                )
                .build()
            )

            # Create executor with mocked components
            executor_mock = PipelineExecutorMockFactory.create_executor(
                suspend_on_step="validate"
            )

            # Create context
            context = TestDataFactory.execution_context(
                container=container,
                pipeline_config=pipeline_config,
                execution_config=ExecutionConfiguration(
                    max_concurrent_steps=1,  # Sequential execution
                    fail_fast=True,
                ),
            )

            # Simulate execution with suspension
            with pytest.raises(PipelineSuspendedException) as exc_info:
                await executor_mock.execute(context, step_name="validate")

            # Verify suspension occurred at correct step
            assert exc_info.value.suspended_steps == ["validate"]

            # Simulate resume with collected data
            resume_context = context.spawn_child(
                is_resume=True,
                resume_data={"validated": True},
                checkpoint_id=exc_info.value.checkpoint_id,
            )

            # Complete execution
            result = await executor_mock.execute(resume_context)
            assert result["status"] == "completed"
