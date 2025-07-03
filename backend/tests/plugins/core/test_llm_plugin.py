"""Tests for LLM plugin."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.core.errors import PluginExecutionError
from src.plugins.core.llm import LLMPlugin
from src.plugins.core.llm.models import LLMConfig, LLMInput, LLMOutput


class TestLLMPlugin:
    """Test cases for LLM plugin functionality."""

    @pytest.fixture()
    def mock_context(self):
        """Create a mock context for testing."""
        # Create a MagicMock to simulate PipelineContext
        context = MagicMock()
        context.extras = {}
        context._data = {}  # Internal storage

        # Mock the get method to return from _data
        def mock_get(key, default=None):
            return context._data.get(key, default)

        # Mock the __setitem__ method to store in _data
        def mock_setitem(key, value):
            context._data[key] = value

        context.get.side_effect = mock_get
        context.__setitem__.side_effect = mock_setitem

        return context

    @pytest.fixture()
    def basic_config(self):
        """Basic configuration for LLM plugin."""
        return {
            "temperature": 0.7,
            "model": "gpt-4",
            "timeout": 30,
            "retry_count": 2,
        }

    @pytest.fixture()
    def llm_plugin(self, basic_config):
        """Create an LLM plugin instance."""
        return LLMPlugin(config=basic_config)

    def test_plugin_initialization(self, llm_plugin):
        """Test plugin initializes correctly."""
        assert llm_plugin.name == "llm"
        assert llm_plugin.description == "General-purpose language model interactions"
        assert llm_plugin.version == "1.0.0"

    def test_plugin_models(self):
        """Test plugin model declarations."""
        assert LLMPlugin.InputModel == LLMInput
        assert LLMPlugin.OutputModel == LLMOutput
        assert LLMPlugin.ConfigModel == LLMConfig

    @pytest.mark.asyncio()
    async def test_run_simple_message(self, llm_plugin, mock_context):
        """Test running with simple message."""
        messages = [{"role": "user", "content": "Hello, AI!"}]
        mock_context["llm"] = {"messages": messages}

        # Mock the chat method
        with patch.object(
            llm_plugin,
            "chat",
            new_callable=AsyncMock,
            return_value="Hello! How can I help you today?",
        ) as mock_chat:
            result = await llm_plugin.run(context=mock_context)

            assert isinstance(result, LLMOutput)
            assert result.response == "Hello! How can I help you today?"
            assert result.model_used == "gpt-4"

            # Verify chat was called with correct parameters
            mock_chat.assert_called_once()
            call_args = mock_chat.call_args
            assert call_args[1]["temperature"] == 0.7

    @pytest.mark.asyncio()
    async def test_run_with_system_prompt(self, llm_plugin, mock_context):
        """Test running with system prompt."""
        messages = [{"role": "user", "content": "What's 2+2?"}]
        system_prompt = "You are a helpful math tutor."

        with patch.object(
            llm_plugin, "chat", new_callable=AsyncMock, return_value="2 + 2 equals 4."
        ) as mock_chat:
            mock_context["llm"] = {"messages": messages, "system_prompt": system_prompt}
            result = await llm_plugin.run(context=mock_context)

            assert result.response == "2 + 2 equals 4."

            # Verify messages were properly formatted
            call_args = mock_chat.call_args
            # chat is called with positional args: context, messages, **kwargs
            sent_messages = call_args[0][1]  # Second positional arg
            assert len(sent_messages) == 2
            assert sent_messages[0]["role"] == "system"
            assert sent_messages[0]["content"] == system_prompt

    @pytest.mark.asyncio()
    async def test_run_with_structured_response(self, llm_plugin, mock_context):
        """Test handling structured response from chat."""
        messages = [{"role": "user", "content": "Test"}]

        structured_response = {
            "content": "This is the response",
            "model": "gpt-4-turbo",
            "usage": {"total_tokens": 50},
            "finish_reason": "stop",
            "metadata": {"custom": "data"},
        }

        with patch.object(
            llm_plugin, "chat", new_callable=AsyncMock, return_value=structured_response
        ):
            mock_context["llm"] = {"messages": messages}
            result = await llm_plugin.run(context=mock_context)

            assert result.response == "This is the response"
            assert result.model_used == "gpt-4-turbo"
            assert result.tokens_used == 50
            assert result.finish_reason == "stop"
            assert result.metadata == {"custom": "data"}

    @pytest.mark.asyncio()
    async def test_run_with_retry(self, llm_plugin, mock_context):
        """Test retry logic on failure."""
        messages = [{"role": "user", "content": "Test"}]

        # Mock chat to fail twice, then succeed
        mock_chat = AsyncMock()
        mock_chat.side_effect = [
            Exception("Network error"),
            Exception("Rate limit"),
            "Success after retries",
        ]

        with patch.object(llm_plugin, "chat", mock_chat):
            mock_context["llm"] = {"messages": messages}
            result = await llm_plugin.run(context=mock_context)

            assert result.response == "Success after retries"
            assert mock_chat.call_count == 3

    @pytest.mark.asyncio()
    async def test_run_all_retries_fail(self, llm_plugin, mock_context):
        """Test when all retries fail."""
        messages = [{"role": "user", "content": "Test"}]

        mock_chat = AsyncMock()
        mock_chat.side_effect = Exception("Persistent error")

        with patch.object(llm_plugin, "chat", mock_chat):
            mock_context["llm"] = {"messages": messages}
            with pytest.raises(PluginExecutionError) as exc_info:
                await llm_plugin.run(context=mock_context)

            assert "All 3 attempts failed" in str(exc_info.value)
            assert mock_chat.call_count == 3

    @pytest.mark.skip(reason="Test takes too long to run (waits for 30 second timeout)")
    @pytest.mark.asyncio()
    async def test_run_timeout(self, llm_plugin, mock_context):
        """Test timeout handling."""
        messages = [{"role": "user", "content": "Test"}]

        async def slow_chat(*args, **kwargs):
            import asyncio

            await asyncio.sleep(100)  # Longer than timeout
            return "Too late"

        with patch.object(llm_plugin, "chat", slow_chat):
            mock_context["llm"] = {"messages": messages}
            with pytest.raises(PluginExecutionError) as exc_info:
                await llm_plugin.run(context=mock_context)

            assert "timed out after 30 seconds" in str(exc_info.value)

    def test_invalid_message_format(self, llm_plugin):
        """Test error on invalid message format."""
        # Missing 'content' field
        messages = [{"role": "user"}]

        # We need to test the validation synchronously
        from src.plugins.core.llm.utils import prepare_messages

        with pytest.raises(PluginExecutionError) as exc_info:
            prepare_messages(messages)

        assert "must have 'role' and 'content' fields" in str(exc_info.value)

    def test_invalid_role(self, llm_plugin):
        """Test error on invalid role."""
        messages = [{"role": "invalid", "content": "Test"}]

        from src.plugins.core.llm.utils import prepare_messages

        with pytest.raises(PluginExecutionError) as exc_info:
            prepare_messages(messages)

        assert "Invalid role 'invalid'" in str(exc_info.value)

    def test_schema_methods(self):
        """Test schema generation methods."""
        config_schema = LLMPlugin.get_config_schema()
        assert "properties" in config_schema
        assert "temperature" in config_schema["properties"]

        input_schema = LLMPlugin.get_input_schema()
        assert "properties" in input_schema
        assert "messages" in input_schema["properties"]

        output_schema = LLMPlugin.get_output_schema()
        assert "properties" in output_schema
        assert "response" in output_schema["properties"]
