"""Test LLM dialogue provider functionality."""

from unittest.mock import Mock, patch

import pytest

from src.cli.llm_dialogue_provider import LLMDialogueProvider
from src.core.errors import PluginExecutionError


class TestLLMDialogueProvider:
    """Test LLM dialogue provider."""

    @pytest.fixture()
    def mock_llm_plugin(self):
        """Create a mock LLM plugin."""
        with patch("src.cli.llm_dialogue_provider.LLMPlugin") as mock_class:
            mock_instance = Mock()
            mock_class.return_value = mock_instance
            yield mock_instance

    @pytest.fixture()
    def provider(self, mock_llm_plugin):
        """Create LLM dialogue provider with mocked LLM plugin."""
        return LLMDialogueProvider(
            prompt="You are a helpful test user.", model="gpt-4", temperature=0.5
        )

    def test_initialization(self, provider):
        """Test provider initialization."""
        assert provider.prompt == "You are a helpful test user."
        assert len(provider.conversation_history) == 0
        assert provider.has_responses() is True
        assert provider.remaining_count() == -1
        assert provider.total_count() == -1

    def test_update_conversation(self, provider):
        """Test updating conversation history."""
        provider.update_conversation(
            {"role": "assistant", "content": "Hello, how can I help?"}
        )

        assert len(provider.conversation_history) == 1
        assert provider.conversation_history[0]["role"] == "assistant"
        assert provider.conversation_history[0]["content"] == "Hello, how can I help?"

    def test_get_next_response_no_conversation(self, provider):
        """Test getting response with no conversation history."""
        with pytest.raises(PluginExecutionError) as exc_info:
            provider.get_next_response()

        assert "Expected last message to be from assistant" in str(exc_info.value)

    def test_get_next_response_success(self, provider, mock_llm_plugin):
        """Test successful response generation."""
        # Set up conversation history
        provider.update_conversation(
            {"role": "assistant", "content": "What is your name?"}
        )

        # Mock the LLM response - make run method return async result
        mock_result = Mock()
        mock_result.response = "My name is Test User."

        # Create async mock for the run method
        async def mock_run(context):
            return mock_result

        mock_llm_plugin.run = mock_run

        # Get response
        response = provider.get_next_response()

        assert response == "My name is Test User."
        assert len(provider.conversation_history) == 2
        assert provider.conversation_history[1]["role"] == "user"
        assert provider.conversation_history[1]["content"] == "My name is Test User."

    def test_get_next_response_failure(self, provider, mock_llm_plugin):
        """Test response generation failure."""
        # Set up conversation history
        provider.update_conversation(
            {"role": "assistant", "content": "What is your name?"}
        )

        # Mock the LLM to raise an error
        async def mock_run_error(context):
            raise Exception("LLM API error")

        mock_llm_plugin.run = mock_run_error

        # Get response should raise PluginExecutionError
        with pytest.raises(PluginExecutionError) as exc_info:
            provider.get_next_response()

        assert "LLM generation failed" in str(exc_info.value)

    def test_reset(self, provider):
        """Test resetting conversation history."""
        # Add some conversation history
        provider.update_conversation({"role": "assistant", "content": "Hello"})
        provider.update_conversation({"role": "user", "content": "Hi"})

        assert len(provider.conversation_history) == 2

        # Reset
        provider.reset()

        assert len(provider.conversation_history) == 0

    def test_peek_not_supported(self, provider):
        """Test that peek returns None (not supported)."""
        assert provider.peek_next_response() is None
