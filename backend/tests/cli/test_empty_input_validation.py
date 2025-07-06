"""Tests for empty input validation in interactive components."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.cli.pipeline_event_handler import CLIPipelineEventHandler
from src.core.agent_context import AgentContext
from src.core.agent_executor import AgentExecutor, AgentResponse
from src.core.pipeline_events import AgentInteractionEvent, EventType
from src.services.conversation_runner import ConversationRunner


class TestEmptyInputValidation:
    """Test empty input validation across interactive components."""

    @pytest.mark.asyncio()
    async def test_agent_executor_rejects_empty_message(self):
        """Test that AgentExecutor raises ValueError for empty messages."""
        # Arrange
        agent = MagicMock()
        agent.name = "test-agent"
        context = AgentContext(
            agent_id="test-agent",
            agent_name="Test Agent",
            session_id="test-session",
            tools=[],
        )
        executor = AgentExecutor(agent, context)

        # Act & Assert - empty string
        with pytest.raises(ValueError, match="Message content must be non-empty"):
            await executor.execute_turn("")

        # Act & Assert - whitespace only
        with pytest.raises(ValueError, match="Message content must be non-empty"):
            await executor.execute_turn("   \n\t  ")

        # Act & Assert - None converted to empty string
        with pytest.raises(ValueError, match="Message content must be non-empty"):
            await executor.execute_turn(None)

    @pytest.mark.asyncio()
    async def test_agent_executor_accepts_valid_message(self):
        """Test that AgentExecutor accepts valid non-empty messages."""
        # Arrange
        agent = MagicMock()
        agent.name = "test-agent"
        agent.id = "test-agent-id"
        context = AgentContext(
            agent_id="test-agent",
            agent_name="Test Agent",
            session_id="test-session",
            tools=[],
        )
        executor = AgentExecutor(agent, context)

        # Mock the OpenAI client and thread operations
        with patch("openai.AsyncOpenAI") as mock_openai:
            mock_client = AsyncMock()
            mock_openai.return_value = mock_client

            # Mock thread creation
            mock_thread = MagicMock()
            mock_thread.id = "test-thread-id"
            mock_client.beta.threads.create.return_value = mock_thread

            # Mock message creation
            mock_client.beta.threads.messages.create.return_value = AsyncMock()

            # Mock run creation and completion
            mock_run = MagicMock()
            mock_run.id = "test-run-id"
            mock_run.status = "completed"
            mock_client.beta.threads.runs.create.return_value = mock_run
            mock_client.beta.threads.runs.retrieve.return_value = mock_run

            # Mock messages list response
            mock_message = MagicMock()
            mock_message.content = [MagicMock()]
            mock_message.content[0].text.value = "Test response"
            mock_messages_response = MagicMock()
            mock_messages_response.data = [mock_message]
            mock_client.beta.threads.messages.list.return_value = mock_messages_response

            executor.set_client(mock_client)

            # Act & Assert - should not raise exception
            response = await executor.execute_turn("Hello")
            assert isinstance(response, AgentResponse)

    @pytest.mark.asyncio()
    async def test_conversation_runner_rejects_empty_message(self):
        """Test that ConversationRunner raises ValueError for empty messages."""
        # Arrange - use mocks for dependencies
        history_manager = MagicMock()
        mcp_manager = MagicMock()

        runner = ConversationRunner(
            history_manager=history_manager,
            mcp_manager=mcp_manager,
            enable_mlflow=False,
        )

        # Act & Assert - empty string
        with pytest.raises(ValueError, match="User message content must be non-empty"):
            await runner.run_conversation(
                session_id="test-session",
                user_message="",
                agent_map={},
                default_agent_name="test-agent",
            )

        # Act & Assert - whitespace only
        with pytest.raises(ValueError, match="User message content must be non-empty"):
            await runner.run_conversation(
                session_id="test-session",
                user_message="   \n\t  ",
                agent_map={},
                default_agent_name="test-agent",
            )

    @pytest.mark.asyncio()
    async def test_cli_handler_reprompts_on_empty_input(self):
        """Test that CLI handler re-prompts user when empty input is provided."""
        # Arrange
        handler = CLIPipelineEventHandler()

        # Create a mock event
        event = AgentInteractionEvent(
            type=EventType.USER_INPUT_REQUIRED,
            pipeline_id="test-pipeline",
            task_id="test-task",
            timestamp=datetime.now(timezone.utc).timestamp(),
            session_id="test-session",
            agent_name="test-agent",
            step_name="test-step",
            data={},
        )

        # Mock the multiline input to return empty string first, then valid input
        with patch.object(handler._multiline_input, "get_input") as mock_get_input:
            mock_get_input.side_effect = ["", "   ", "valid input"]

            # Mock console.print to capture re-prompt messages
            with patch("src.cli.pipeline_event_handler.console") as mock_console:
                # Act
                result = await handler.wait_for_user_input(event)

                # Assert
                assert result == "valid input"

                # Verify that re-prompt message was shown twice (for empty string and whitespace)
                print_calls = mock_console.print.call_args_list
                reprompt_calls = [
                    call
                    for call in print_calls
                    if "[yellow]Please enter a response (input cannot be empty)[/yellow]"
                    in str(call)
                ]
                assert len(reprompt_calls) == 2

                # Verify get_input was called 3 times (empty, whitespace, valid)
                assert mock_get_input.call_count == 3

    @pytest.mark.asyncio()
    async def test_cli_handler_handles_cancellation_with_empty_input(self):
        """Test that CLI handler properly handles cancellation during empty input retry."""
        # Arrange
        handler = CLIPipelineEventHandler()

        event = AgentInteractionEvent(
            type=EventType.USER_INPUT_REQUIRED,
            pipeline_id="test-pipeline",
            task_id="test-task",
            timestamp=datetime.now(timezone.utc).timestamp(),
            session_id="test-session",
            agent_name="test-agent",
            step_name="test-step",
            data={},
        )

        # Mock the multiline input to return empty string then None (cancellation)
        with patch.object(handler._multiline_input, "get_input") as mock_get_input:
            mock_get_input.side_effect = ["", None]

            # Mock console.print
            with patch("src.cli.pipeline_event_handler.console"):
                # Act
                result = await handler.wait_for_user_input(event)

                # Assert
                assert result == "/cancel"

                # Verify get_input was called twice (empty, then cancellation)
                assert mock_get_input.call_count == 2

    @pytest.mark.asyncio()
    async def test_cli_handler_with_dialogue_provider_bypasses_validation(self):
        """Test that CLI handler bypasses validation when dialogue provider is active."""
        # Arrange
        handler = CLIPipelineEventHandler()

        # Create a mock dialogue provider
        mock_provider = MagicMock()
        mock_provider.has_responses.return_value = True
        mock_provider.get_next_response.return_value = "automated response"

        handler.set_dialogue_provider(mock_provider)

        event = AgentInteractionEvent(
            type=EventType.USER_INPUT_REQUIRED,
            pipeline_id="test-pipeline",
            task_id="test-task",
            timestamp=datetime.now(timezone.utc).timestamp(),
            session_id="test-session",
            agent_name="test-agent",
            step_name="test-step",
            data={},
        )

        # Act
        result = await handler.wait_for_user_input(event)

        # Assert
        assert result == "automated response"

        # Verify dialogue provider was used
        mock_provider.has_responses.assert_called_once()
        mock_provider.get_next_response.assert_called_once()
