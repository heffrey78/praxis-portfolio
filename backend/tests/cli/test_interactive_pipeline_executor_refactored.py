"""Refactored tests for interactive pipeline executor using new test fixtures.

This demonstrates how the new test fixtures and helpers simplify test code.
"""

from unittest.mock import AsyncMock

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dialogue_config import DialogueMode
from src.core.errors import PipelineSuspendedException
from src.core.pipeline_config import ExecutionConfiguration, ExecutionMode
from src.core.pipeline_events import EventType, PipelineEvent
from tests.async_helpers import AsyncTestContext, async_test
from tests.fixtures import MockFactory, PipelineBuilder, StepBuilder, TestDataFactory
from tests.mock_factories import (
    AgentMockFactory,
    DialogueMockFactory,
    MockSubsystem,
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
            },
        )

    @async_test(timeout=5.0)
    async def test_handle_exit_command_unified_executor(
        self, executor, suspension_exception, container
    ):
        """Test /exit command handling in unified executor mode - simplified version."""
        async with AsyncTestContext() as ctx:
            # Use mock factories instead of manual setup
            agent_runner = AgentMockFactory.create_agent_runner(
                run_result={
                    "collect_data": {
                        "complete": True,
                        "collected_data": {"test": "data"},
                        "conversation_history": [
                            {"role": "user", "content": "test"},
                            {"role": "assistant", "content": "response"},
                        ],
                    }
                }
            )

            # Set up dialogue responses
            executor.cli_handler.input_queue = ["/exit"]

            # Use mock subsystem for cleaner patching
            with MockSubsystem("agent_system") as mocks:
                mocks["runner"].execute_turn = agent_runner.run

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
            # Set up agent that resumes pipeline
            agent_response = {
                "content": "Resuming pipeline...",
                "pipeline_resumed": True,
                "collected_data": {"status": "completed"},
            }

            # Create agent runner with specific behavior
            agent_runner = AgentMockFactory.create_agent_runner()
            agent_runner.execute_turn = AsyncMock(return_value=agent_response)

            # Set up dialogue
            executor.cli_handler.input_queue = ["complete the task"]

            with MockSubsystem("agent_system") as mocks:
                mocks["runner"] = agent_runner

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
                agent_runner.execute_turn.assert_awaited_once()

    @async_test(timeout=5.0)
    async def test_dialogue_provider_detection(self, executor, container):
        """Test dialogue provider detection - simplified version."""
        # Create pipeline with dialogue configuration
        pipeline_config = (
            PipelineBuilder().with_dialogue(DialogueMode.DIRECT, ["Yes", "No"]).build()
        )

        # Create context with the pipeline configuration
        context = TestDataFactory.execution_context(
            container=container, pipeline_config=pipeline_config
        )

        # Execute detection
        await executor._setup_dialogue_provider(context)

        # Verify provider was created
        assert executor.dialogue_provider is not None
        assert hasattr(executor.dialogue_provider, "get_response")

    @async_test(timeout=5.0)
    async def test_event_handling(self, executor, container):
        """Test pipeline event handling - simplified version."""
        events_received = []

        async def event_handler(event):
            events_received.append(event)

        # Set up executor with event handler
        executor.event_handler = event_handler

        # Create pipeline execution scenario
        pipeline_config = (
            PipelineBuilder()
            .with_steps(StepBuilder("step1", "plugin1").build())
            .build()
        )

        context = TestDataFactory.execution_context(
            container=container, pipeline_config=pipeline_config
        )

        # Simulate pipeline events
        await executor._handle_pipeline_event(
            PipelineEvent(
                type=EventType.PIPELINE_STARTED,
                task_id="test-task",
                pipeline_id="test-pipeline",
            )
        )

        await executor._handle_pipeline_event(
            PipelineEvent(
                type=EventType.STEP_STARTED,
                task_id="test-task",
                step_name="step1",
            )
        )

        # Verify events were handled
        assert len(events_received) == 2
        assert events_received[0].type == EventType.PIPELINE_STARTED
        assert events_received[1].type == EventType.STEP_STARTED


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
                .with_dialogue(DialogueMode.DIRECT)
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
