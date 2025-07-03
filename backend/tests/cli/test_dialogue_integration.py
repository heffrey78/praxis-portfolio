"""Test dialogue provider integration with interactive pipeline executor."""

from typing import Any, Dict
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.cli.dialogue_provider import DialogueProvider
from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.cli.pipeline_event_handler import CLIPipelineEventHandler
from src.core.dependency_container import DependencyContainer
from src.core.execution_context import create_execution_context
from src.core.executor_registry import ExecutorRegistry
from src.core.pipeline_definition import PipelineDefinition


class MockExecutor:
    """Mock executor for testing."""

    def __init__(self) -> None:
        self.context = MagicMock()
        self.context.tools = ["tool1", "tool2"]
        self.execute_turn = AsyncMock()
        self.get_conversation_history = MagicMock(return_value=[])
        self.agent = MagicMock()
        self.agent.name = "Test Agent"


@pytest.fixture()
def mock_container() -> DependencyContainer:
    """Create a mock dependency container."""
    container = MagicMock(spec=DependencyContainer)
    container.get_orchestrator = MagicMock()
    container.get_task_manager = MagicMock()
    container.get_artifact_manager = MagicMock()
    container.get_checkpoint_manager = MagicMock()

    # Mock task manager
    task_manager = container.get_task_manager.return_value
    task_manager.create_task.return_value = "test-task-123"

    return container


@pytest.fixture()
def mock_pipeline() -> PipelineDefinition:
    """Create a mock pipeline definition."""
    pipeline = MagicMock(spec=PipelineDefinition)
    pipeline.id = "test-pipeline"
    pipeline.name = "Test Pipeline"
    return pipeline


@pytest.fixture()
def executor() -> InteractivePipelineExecutor:
    """Create an interactive pipeline executor."""
    container = MagicMock(spec=DependencyContainer)
    return InteractivePipelineExecutor(container)


@pytest.mark.asyncio()
async def test_dialogue_provider_detection_in_context(
    executor: InteractivePipelineExecutor, mock_container: DependencyContainer
) -> None:
    """Test that dialogue parameter is detected and provider is created."""
    # Setup
    suspend_info: Dict[str, Any] = {
        "use_unified_executor": True,
        "executor_id": "test-executor-123",
        "session_id": "test-session",
        "agent_name": "Test Agent",
    }

    # Create execution context with dialogue parameter
    context = create_execution_context(
        task_id="test-task-123",
        container=mock_container,
    )
    context["dialogue"] = '["Hello", "Yes", "/exit"]'

    # Store mock executor with predefined ID
    mock_executor = MockExecutor()

    # Mock the agent response
    from src.core.agent_executor import AgentResponse

    mock_response = AgentResponse(
        content="Goodbye!",
        pipeline_resumed=True,
        collected_data={"test": "data"},
    )
    mock_executor.execute_turn.return_value = mock_response

    # Variable to track if dialogue provider was set
    dialogue_provider_was_set = False
    dialogue_provider_responses_count = 0

    # Create a wrapper to check if dialogue provider is set during execution
    original_set_dialogue_provider = executor.cli_handler.set_dialogue_provider

    def mock_set_dialogue_provider(provider):
        nonlocal dialogue_provider_was_set, dialogue_provider_responses_count
        if provider is not None:
            dialogue_provider_was_set = True
            dialogue_provider_responses_count = provider.total_count()
        return original_set_dialogue_provider(provider)

    # Use patch to inject our executor with specific ID
    with (
        patch.dict(ExecutorRegistry._executors, {"test-executor-123": mock_executor}),
        patch(
            "src.cli.interactive_pipeline_executor.AgentService"
        ) as mock_agent_service,
        patch.object(
            executor.cli_handler,
            "set_dialogue_provider",
            side_effect=mock_set_dialogue_provider,
        ),
        # Mock the multiline input to prevent stdin access as a fallback
        patch.object(
            executor.cli_handler._multiline_input, "get_input", return_value="/exit"
        ),
    ):
        mock_service_instance = MagicMock()
        mock_agent_service.return_value = mock_service_instance

        # Execute
        result = await executor._handle_unified_executor_suspension(
            suspend_info=suspend_info,
            task_id="test-task-123",
            pipeline_id="test-pipeline",
            step_name="agent-step",
            context=context,
        )

        # Verify dialogue provider was set during execution
        assert dialogue_provider_was_set is True
        assert dialogue_provider_responses_count == 3

        # Verify result
        assert result is not None
        assert "agent-step" in result
        assert result["agent-step"]["complete"] is True
        assert result["agent-step"]["collected_data"] == {"test": "data"}

        # Verify dialogue provider was cleaned up
        assert executor.cli_handler.get_dialogue_provider() is None


@pytest.mark.asyncio()
async def test_dialogue_provider_file_path_syntax(
    executor: InteractivePipelineExecutor, mock_container: DependencyContainer, tmp_path
) -> None:
    """Test dialogue provider with file path syntax."""
    # Create a dialogue file
    dialogue_file = tmp_path / "dialogue.txt"
    dialogue_file.write_text("First response\nSecond response\n/exit\n")

    # Setup
    suspend_info: Dict[str, Any] = {
        "use_unified_executor": True,
        "executor_id": "test-executor-123",
        "session_id": "test-session",
        "agent_name": "Test Agent",
    }

    # Create execution context with dialogue file parameter
    context = create_execution_context(
        task_id="test-task-123",
        container=mock_container,
    )
    context["dialogue"] = f"@{dialogue_file}"

    # Store mock executor
    mock_executor = MockExecutor()

    # Test dialogue provider parsing separately
    dialogue_responses = DialogueProvider.parse_dialogue_parameter(f"@{dialogue_file}")
    assert dialogue_responses == str(dialogue_file)

    # Test dialogue provider creation
    dialogue_provider = DialogueProvider(dialogue_responses)
    assert dialogue_provider.total_count() == 3

    # Set it on the handler
    executor.cli_handler.set_dialogue_provider(dialogue_provider)

    # Verify responses are returned in order
    event = MagicMock()
    response1 = await executor.cli_handler.wait_for_user_input(event)
    assert response1 == "First response"

    response2 = await executor.cli_handler.wait_for_user_input(event)
    assert response2 == "Second response"

    response3 = await executor.cli_handler.wait_for_user_input(event)
    assert response3 == "/exit"

    # Clean up
    executor.cli_handler.set_dialogue_provider(None)


@pytest.mark.asyncio()
async def test_dialogue_provider_cleanup_on_exit(
    executor: InteractivePipelineExecutor, mock_container: DependencyContainer
) -> None:
    """Test that dialogue provider is cleaned up on exit."""
    # Setup
    suspend_info: Dict[str, Any] = {
        "use_unified_executor": True,
        "executor_id": "test-executor-123",
        "session_id": "test-session",
        "agent_name": "Test Agent",
    }

    # Create execution context with dialogue parameter
    context = create_execution_context(
        task_id="test-task-123",
        container=mock_container,
    )
    context["dialogue"] = '["/exit"]'

    # Store mock executor
    mock_executor = MockExecutor()

    with (
        patch.dict(ExecutorRegistry._executors, {"test-executor-123": mock_executor}),
        patch("src.cli.interactive_pipeline_executor.AgentService"),
        # Mock the multiline input to prevent stdin access
        patch.object(
            executor.cli_handler._multiline_input, "get_input", return_value="/exit"
        ),
    ):
        # Execute
        await executor._handle_unified_executor_suspension(
            suspend_info=suspend_info,
            task_id="test-task-123",
            pipeline_id="test-pipeline",
            step_name="agent-step",
            context=context,
        )

        # Verify dialogue provider was cleaned up
        assert executor.cli_handler.get_dialogue_provider() is None


@pytest.mark.asyncio()
async def test_dialogue_provider_error_handling(
    executor: InteractivePipelineExecutor, mock_container: DependencyContainer
) -> None:
    """Test that execution continues even if dialogue provider creation fails."""
    # Setup
    suspend_info: Dict[str, Any] = {
        "use_unified_executor": True,
        "executor_id": "test-executor-123",
        "session_id": "test-session",
        "agent_name": "Test Agent",
    }

    # Create execution context with invalid dialogue parameter
    context = create_execution_context(
        task_id="test-task-123",
        container=mock_container,
    )
    context["dialogue"] = "invalid json not an array"

    # Store mock executor
    mock_executor = MockExecutor()

    # Mock user input since dialogue provider will fail
    with (
        patch.dict(ExecutorRegistry._executors, {"test-executor-123": mock_executor}),
        patch("src.cli.interactive_pipeline_executor.AgentService"),
        patch.object(
            executor.cli_handler._multiline_input, "get_input", return_value="/exit"
        ),
    ):
        # Execute - should not raise an error
        result = await executor._handle_unified_executor_suspension(
            suspend_info=suspend_info,
            task_id="test-task-123",
            pipeline_id="test-pipeline",
            step_name="agent-step",
            context=context,
        )

        # Verify dialogue provider was not set (due to error)
        assert executor.cli_handler.get_dialogue_provider() is None

        # Verify execution continued
        assert result is not None


def test_event_handler_dialogue_provider_integration() -> None:
    """Test CLIPipelineEventHandler dialogue provider methods."""
    handler = CLIPipelineEventHandler()

    # Initially no dialogue provider
    assert handler.get_dialogue_provider() is None

    # Set a dialogue provider
    provider = DialogueProvider(["response1", "response2"])
    handler.set_dialogue_provider(provider)
    assert handler.get_dialogue_provider() is provider

    # Reset dialogue provider
    handler.set_dialogue_provider(None)
    assert handler.get_dialogue_provider() is None


@pytest.mark.asyncio()
async def test_wait_for_user_input_with_dialogue_provider() -> None:
    """Test that wait_for_user_input uses dialogue provider when available."""
    handler = CLIPipelineEventHandler()

    # Set up dialogue provider
    provider = DialogueProvider(["automated response 1", "automated response 2"])
    handler.set_dialogue_provider(provider)

    # Mock event
    event = MagicMock()

    # Should get automated responses
    response1 = await handler.wait_for_user_input(event)
    assert response1 == "automated response 1"

    response2 = await handler.wait_for_user_input(event)
    assert response2 == "automated response 2"

    # After exhausting dialogue, should fall back to manual input
    with patch.object(
        handler._multiline_input, "get_input", return_value="manual input"
    ):
        response3 = await handler.wait_for_user_input(event)
        assert response3 == "manual input"
