"""Tests for agent plugin."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.core.context import PipelineContext
from src.core.errors import PluginError, PluginSuspendedException
from src.plugins.core.agent.models import AgentInput
from src.plugins.core.agent.plugin import AgentOutput, AgentPlugin


@pytest.fixture()
def mock_context():
    """Create mock pipeline context."""
    context = MagicMock(spec=PipelineContext)
    context.task_id = "test-task-123"
    context.save_artifact = AsyncMock(return_value="artifacts/test.json")
    context.get = MagicMock(return_value={})
    return context


@pytest.fixture()
def agent_config():
    """Create basic agent configuration."""
    return {
        "agent_config": {
            "name": "Test Agent",
            "prompt": "You are a test assistant.",
            "model": "gpt-4.1-nano",
        },
        "mode": "interactive",
        "max_turns": 3,
    }


@pytest.fixture()
def mock_openai_client():
    """Create mock OpenAI client."""
    client = AsyncMock()

    # Mock assistant creation
    assistant = MagicMock()
    assistant.id = "asst_test123"
    assistant.name = "Test Agent"
    assistant.tools = []
    client.beta.assistants.create = AsyncMock(return_value=assistant)
    client.beta.assistants.delete = AsyncMock()

    # Mock thread creation
    thread = MagicMock()
    thread.id = "thread_test123"
    client.beta.threads.create = AsyncMock(return_value=thread)

    # Mock message creation
    client.beta.threads.messages.create = AsyncMock()

    # Mock run creation and retrieval
    run = MagicMock()
    run.id = "run_test123"
    run.status = "completed"
    run.required_action = None
    client.beta.threads.runs.create = AsyncMock(return_value=run)
    client.beta.threads.runs.retrieve = AsyncMock(return_value=run)

    # Mock message list
    message = MagicMock()
    content_block = MagicMock()
    content_block.type = "text"
    content_block.text.value = "Test response"
    message.content = [content_block]
    messages = MagicMock()
    messages.data = [message]
    client.beta.threads.messages.list = AsyncMock(return_value=messages)

    return client


class TestAgentPlugin:
    """Test agent plugin functionality."""

    async def test_plugin_initialization(self):
        """Test plugin can be initialized with config."""
        plugin = AgentPlugin(
            config={"mode": "single_turn", "initial_message": "Hello"},
            step_name="test_agent",
        )
        assert plugin.step_name == "test_agent"

        # Get typed config
        typed_config = plugin.get_typed_config()
        assert typed_config.mode == "single_turn"
        assert typed_config.initial_message == "Hello"

    async def test_single_turn_mode(self, mock_context, mock_openai_client):
        """Test agent runs in single-turn mode."""
        plugin = AgentPlugin(
            config={
                "mode": "single_turn",
                "initial_message": "What is 2+2?",
                "agent_config": {
                    "name": "Math Agent",
                    "prompt": "You are a calculator.",
                    "model": "gpt-4.1-nano",
                },
            }
        )

        # Mock OpenAI response
        message = MagicMock()
        content_block = MagicMock()
        content_block.type = "text"  # Add the type attribute
        content_block.text.value = "2+2 equals 4"
        message.content = [content_block]
        messages = MagicMock()
        messages.data = [message]
        mock_openai_client.beta.threads.messages.list = AsyncMock(return_value=messages)

        with (
            patch(
                "src.core.agent_builder.AsyncOpenAI", return_value=mock_openai_client
            ),
            patch(
                "src.core.agent_executor.AsyncOpenAI", return_value=mock_openai_client
            ),
        ):
            output = await plugin.run(mock_context)

        assert isinstance(output, AgentOutput)
        assert output.response == "2+2 equals 4"
        assert "User: What is 2+2?" in output.transcript
        assert "Assistant: 2+2 equals 4" in output.transcript

    async def test_interactive_mode_suspension(self, mock_context, mock_openai_client):
        """Test agent suspends in interactive mode."""
        plugin = AgentPlugin(
            config={
                "mode": "interactive",
                "agent_config": {
                    "name": "Interview Agent",
                    "prompt": "You conduct interviews.",
                },
            }
        )

        with (
            patch(
                "src.core.agent_builder.AsyncOpenAI", return_value=mock_openai_client
            ),
            pytest.raises(PluginSuspendedException) as exc_info,
        ):
            await plugin.run(mock_context)

        # Verify suspension details
        assert "Interactive agent session" in str(exc_info.value)
        assert exc_info.value.suspend_info["agent_name"] == "Interview Agent"
        assert exc_info.value.suspend_info["use_unified_executor"] is True
        assert "executor_id" in exc_info.value.suspend_info

    async def test_agent_config_modes(self):
        """Test different agent configuration modes."""
        # Test with inline agent_config
        plugin1 = AgentPlugin(
            config={
                "mode": "single_turn",
                "agent_config": {
                    "name": "Inline Agent",
                    "prompt": "Test prompt",
                },
            }
        )
        config1 = plugin1.get_typed_config()
        assert config1.agent_config["name"] == "Inline Agent"

        # Test with agent_config_file
        plugin2 = AgentPlugin(
            config={
                "mode": "single_turn",
                "agent_config_file": "test-agent/config.yaml",
            }
        )
        config2 = plugin2.get_typed_config()
        assert config2.agent_config_file == "test-agent/config.yaml"

        # Test with neither (should use defaults)
        plugin3 = AgentPlugin(
            config={"mode": "single_turn", "initial_message": "Hello"}
        )
        config3 = plugin3.get_typed_config()
        assert config3.agent_config is None
        assert config3.agent_config_file is None

    async def test_pipeline_tool_injection(self, mock_context, mock_openai_client):
        """Test that pipeline tools are injected when in pipeline context."""
        plugin = AgentPlugin(
            config={
                "mode": "interactive",
                "agent_config": {
                    "name": "Pipeline Agent",
                    "prompt": "You collect data.",
                },
            }
        )

        # Capture the tools passed to assistant creation
        created_tools = []

        async def capture_tools(*args, **kwargs):
            created_tools.extend(kwargs.get("tools", []))
            assistant = MagicMock()
            assistant.id = "asst_test123"
            assistant.name = kwargs.get("name", "Test")
            assistant.tools = kwargs.get("tools", [])
            return assistant

        mock_openai_client.beta.assistants.create = capture_tools

        with (
            patch(
                "src.core.agent_builder.AsyncOpenAI", return_value=mock_openai_client
            ),
            pytest.raises(PluginSuspendedException),
        ):
            await plugin.run(mock_context)

        # Should have resume_pipeline tool
        assert len(created_tools) == 1
        assert created_tools[0]["function"]["name"] == "resume_pipeline"

    async def test_executor_registry_storage(self, mock_context):
        """Test that executors are properly stored in registry."""
        from src.core.executor_registry import ExecutorRegistry

        # Clear registry before test
        ExecutorRegistry._executors.clear()

        plugin = AgentPlugin(
            config={
                "mode": "interactive",
                "agent_config": {"name": "Registry Test Agent"},
            }
        )

        # Create a custom mock that returns the right name
        custom_client = AsyncMock()

        # Mock assistant creation with the correct name
        assistant = MagicMock()
        assistant.id = "asst_test123"
        assistant.name = "Registry Test Agent"  # Use the expected name
        assistant.tools = []
        custom_client.beta.assistants.create = AsyncMock(return_value=assistant)
        custom_client.beta.assistants.delete = AsyncMock()

        # Mock thread creation
        thread = MagicMock()
        thread.id = "thread_test123"
        custom_client.beta.threads.create = AsyncMock(return_value=thread)

        with (
            patch("src.core.agent_builder.AsyncOpenAI", return_value=custom_client),
            pytest.raises(PluginSuspendedException) as exc_info,
        ):
            await plugin.run(mock_context)

        # Check executor was stored
        executor_id = exc_info.value.suspend_info["executor_id"]
        assert executor_id is not None

        executor = ExecutorRegistry.get(executor_id)
        assert executor is not None
        assert executor.agent.name == "Registry Test Agent"

        # Clean up
        ExecutorRegistry.remove(executor_id)
        assert ExecutorRegistry.get(executor_id) is None

    async def test_input_handling(self, mock_context):
        """Test different input handling scenarios."""
        plugin = AgentPlugin(config={"mode": "single_turn"})

        # Test with dict inputs
        mock_context.get.return_value = {
            "topic": "Weather",
            "context": {"date": "Today"},
        }
        inputs = plugin.get_inputs(mock_context)
        assert inputs.topic == "Weather"
        assert inputs.context == {"date": "Today"}

        # Test with AgentInput object
        agent_input = AgentInput(topic="News", context={"category": "Latest"})
        mock_context.get.return_value = agent_input
        inputs = plugin.get_inputs(mock_context)
        assert inputs.topic == "News"
        assert inputs.context == {"category": "Latest"}

        # Test with empty inputs
        mock_context.get.return_value = {}
        inputs = plugin.get_inputs(mock_context)
        assert inputs.topic is None
        assert inputs.context is None

    async def test_missing_message_error(self, mock_context, mock_openai_client):
        """Test error when no message provided for single turn mode."""
        plugin = AgentPlugin(
            config={
                "mode": "single_turn",
                # No initial_message
                "agent_config": {"name": "Test Agent"},
            }
        )

        # Mock empty inputs
        mock_context.get.return_value = {}

        with (
            patch(
                "src.core.agent_builder.AsyncOpenAI", return_value=mock_openai_client
            ),
            pytest.raises(PluginError, match="No user message provided"),
        ):
            await plugin.run(mock_context)

    async def test_pipeline_resume_handling(self, mock_context, mock_openai_client):
        """Test handling of pipeline resume via tool call."""
        plugin = AgentPlugin(
            config={
                "mode": "single_turn",
                "initial_message": "Collect my data",
                "agent_config": {"name": "Data Collector"},
            }
        )

        # Mock a run that requires action (tool call)
        tool_call = MagicMock()
        tool_call.function.name = "resume_pipeline"
        tool_call.function.arguments = json.dumps(
            {"collected_data": {"name": "John", "age": 30}}
        )

        run = MagicMock()
        run.id = "run_test123"
        run.status = "requires_action"
        run.required_action = MagicMock()
        run.required_action.submit_tool_outputs.tool_calls = [tool_call]

        mock_openai_client.beta.threads.runs.create = AsyncMock(return_value=run)
        mock_openai_client.beta.threads.runs.retrieve = AsyncMock(return_value=run)

        with (
            patch(
                "src.core.agent_builder.AsyncOpenAI", return_value=mock_openai_client
            ),
            patch(
                "src.core.agent_executor.AsyncOpenAI", return_value=mock_openai_client
            ),
        ):
            output = await plugin.run(mock_context)

        assert isinstance(output, AgentOutput)
        assert output.metadata["pipeline_resumed"] is True
        assert output.metadata["collected_data"] == {"name": "John", "age": 30}
        assert output.conversation_complete is True
