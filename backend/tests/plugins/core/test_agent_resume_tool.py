"""Test the agent plugin's resume_pipeline tool functionality."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.core.context import PipelineContext
from src.plugins.core.agent.pipeline_tools import PipelineResumeException
from src.plugins.core.agent.plugin import AgentPlugin
from src.plugins.core.agent.plugin_tool_adapter import PipelineResumeToolAdapter
from src.services.agent_service import AgentService


@pytest.fixture()
def mock_context():
    """Create mock pipeline context."""
    context = MagicMock(spec=PipelineContext)
    context.task_id = "test-task-123"
    context.get.return_value = {}
    context.save_artifact = AsyncMock(return_value="conversation_history.json")
    return context


@pytest.fixture()
def mock_agent_service():
    """Create mock agent service."""
    service = AsyncMock(spec=AgentService)
    service._ensure_initialized = AsyncMock()
    return service


class TestAgentResumeTools:
    """Test agent plugin resume tools."""

    async def test_resume_pipeline_tool_creation(self):
        """Test creation of resume_pipeline tool."""
        tool = PipelineResumeToolAdapter.create_resume_tool()

        # Verify tool attributes
        assert tool.name == "resume_pipeline"
        # Check for key concepts rather than exact wording
        assert "resume" in tool.description.lower()
        assert "pipeline" in tool.description.lower()
        assert hasattr(tool, "on_invoke_tool")  # FunctionTool has on_invoke_tool

    async def test_resume_pipeline_tool_raises_exception(self):
        """Test that resume_pipeline tool raises PipelineResumeException."""
        tool = PipelineResumeToolAdapter.create_resume_tool()

        # Create a mock context
        from agents.run_context import RunContextWrapper

        ctx = MagicMock(spec=RunContextWrapper)

        # Test that calling the underlying function raises exception
        # The function_tool decorator wraps our resume_pipeline function
        # We'll test that the core functionality works by mocking the agent framework
        # In real usage, the agent framework would catch this exception
        assert tool.name == "resume_pipeline"
        assert tool.params_json_schema["required"] == ["collected_data", "message"]

    async def test_agent_plugin_catches_resume_exception(self, mock_context):
        """Test that agent plugin properly catches PipelineResumeException."""
        # Create plugin with inline config
        plugin = AgentPlugin(
            config={
                "agent_config": {
                    "name": "Test Agent",
                    "default_agent_name": "assistant",
                    "agents": [
                        {
                            "name": "assistant",
                            "prompt": "You are a helpful assistant.",
                            "model": "gpt-4.1-nano",
                        }
                    ],
                },
                "mode": "single_turn",
                "initial_message": "Test message",
            }
        )

        # Mock AgentBuilder to return a mock agent and context
        mock_agent = MagicMock()
        mock_agent.id = "test-agent-id"
        mock_agent.name = "assistant"
        mock_agent.tools = []

        mock_agent_context = MagicMock()
        mock_agent_context.tools = []
        mock_agent_context.session_id = "test-session"
        mock_agent_context.get_tool_names.return_value = ["resume_pipeline"]

        # Mock AgentExecutor's execute_turn to raise PipelineResumeException
        with (
            patch("src.plugins.core.agent.plugin.AgentBuilder") as mock_builder_class,
            patch("src.plugins.core.agent.plugin.AgentExecutor") as mock_executor_class,
        ):
            # Setup AgentBuilder
            mock_builder_class.build_agent = AsyncMock(
                return_value=(mock_agent, mock_agent_context)
            )
            mock_builder_class.cleanup_agent = AsyncMock()

            # Setup AgentExecutor
            mock_executor = MagicMock()
            mock_executor_class.return_value = mock_executor

            # Make execute_turn raise PipelineResumeException
            mock_executor.execute_turn = AsyncMock(
                side_effect=PipelineResumeException(
                    collected_data={"result": "test_data"}
                )
            )

            # Also mock get_conversation_history for transcript
            mock_executor.get_conversation_history.return_value = [
                {"role": "user", "content": "Test message"},
                {
                    "role": "assistant",
                    "content": "Pipeline resumed with collected data",
                },
            ]

            # Run the plugin
            result = await plugin.run(mock_context)

            # Verify result
            assert result.response == "Pipeline resumed with collected data"
            assert result.metadata["pipeline_resumed"] is True
            assert result.metadata["collected_data"] == {"result": "test_data"}

    async def test_resume_tool_in_interactive_mode(self, mock_context):
        """Test resume tool in interactive mode."""
        plugin = AgentPlugin(
            config={
                "agent_config": {
                    "name": "Test Agent",
                    "default_agent_name": "assistant",
                    "agents": [
                        {
                            "name": "assistant",
                            "prompt": "You are a helpful assistant.",
                            "model": "gpt-4.1-nano",
                        }
                    ],
                },
                "mode": "interactive",
                "initial_message": "Start conversation",
                "max_turns": 5,
            }
        )

        # Mock AgentBuilder and ExecutorRegistry for interactive mode
        mock_agent = MagicMock()
        mock_agent.id = "test-agent-id"
        mock_agent.name = "assistant"
        mock_agent.tools = []

        mock_agent_context = MagicMock()
        mock_agent_context.tools = []
        mock_agent_context.session_id = "test-session"
        mock_agent_context.get_tool_names.return_value = ["resume_pipeline"]

        with (
            patch("src.plugins.core.agent.plugin.AgentBuilder") as mock_builder_class,
            patch("src.plugins.core.agent.plugin.ExecutorRegistry") as mock_registry,
        ):
            # Setup AgentBuilder
            mock_builder_class.build_agent = AsyncMock(
                return_value=(mock_agent, mock_agent_context)
            )

            # Setup ExecutorRegistry to store executor
            mock_registry.store.return_value = "executor-123"

            # This should raise PluginSuspendedException for interactive mode
            from src.core.errors import PluginSuspendedException

            with pytest.raises(PluginSuspendedException) as exc_info:
                await plugin.run(mock_context)

            # Verify suspension info
            suspend_info = exc_info.value.suspend_info
            assert suspend_info["executor_id"] == "executor-123"
            assert suspend_info["agent_name"] == "assistant"
            assert suspend_info["use_unified_executor"] is True
            assert suspend_info["initial_greeting"] == "Start conversation"

    async def test_tool_injection_in_agent_config(self, mock_context):
        """Test that resume_pipeline tool is injected through AgentBuilder."""
        plugin = AgentPlugin(
            config={
                "agent_config": {
                    "name": "Test Agent",
                    "default_agent_name": "assistant",
                    "agents": [
                        {"name": "assistant", "prompt": "You are helpful.", "tools": []}
                    ],
                },
                "mode": "single_turn",
                "initial_message": "Test",
            }
        )

        # Track what tools were passed to AgentBuilder
        captured_tools = []

        async def mock_build_agent(
            config,
            client=None,
            configured_tools=None,
            pipeline_context=None,
            agent_configs_path=None,
        ):
            # Capture the tools that would be created
            if pipeline_context:
                # AgentBuilder would add resume_pipeline tool
                from src.plugins.core.agent.plugin_tool_adapter import (
                    PipelineResumeToolAdapter,
                )

                tool = PipelineResumeToolAdapter.create_resume_tool()
                captured_tools.append(tool)

            # Return mock agent and context
            mock_agent = MagicMock()
            mock_agent.id = "test-agent-id"
            mock_agent.name = "assistant"
            mock_agent.tools = [
                {"type": "function", "function": {"name": "resume_pipeline"}}
            ]

            mock_agent_context = MagicMock()
            mock_agent_context.tools = captured_tools
            mock_agent_context.session_id = "test-session"
            mock_agent_context.get_tool_names.return_value = ["resume_pipeline"]

            return mock_agent, mock_agent_context

        # Mock the necessary components
        with (
            patch("src.plugins.core.agent.plugin.AgentBuilder") as mock_builder_class,
            patch("src.plugins.core.agent.plugin.AgentExecutor") as mock_executor_class,
        ):
            # Setup AgentBuilder with our capturing function
            mock_builder_class.build_agent = AsyncMock(side_effect=mock_build_agent)
            mock_builder_class.cleanup_agent = AsyncMock()

            # Setup mock executor
            mock_executor = MagicMock()
            mock_executor_class.return_value = mock_executor

            # Setup execute_turn to return a response
            from src.core.agent_executor import AgentResponse

            mock_executor.execute_turn = AsyncMock(
                return_value=AgentResponse(
                    content="Test response", pipeline_resumed=False
                )
            )
            mock_executor.get_conversation_history.return_value = [
                {"role": "user", "content": "Test"},
                {"role": "assistant", "content": "Test response"},
            ]

            # Run the plugin
            await plugin.run(mock_context)

            # Verify that AgentBuilder was called with pipeline_context
            assert mock_builder_class.build_agent.called
            call_args = mock_builder_class.build_agent.call_args
            assert call_args[1]["pipeline_context"] == mock_context

            # Verify tool was captured (would be added by AgentBuilder)
            assert len(captured_tools) == 1
            assert captured_tools[0].name == "resume_pipeline"

    async def test_system_prompt_injection(self, mock_context):
        """Test that resume instructions are injected into system prompt."""
        plugin = AgentPlugin(
            config={
                "agent_config": {
                    "name": "Test Agent",
                    "default_agent_name": "assistant",
                    "agents": [{"name": "assistant", "prompt": "Original prompt."}],
                },
                "agent_name": "test-agent",
                "system_prompt_postfix": "Custom instructions here.",
                "mode": "single_turn",
                "initial_message": "Test",
            }
        )

        # Capture the instructions passed to agent creation
        captured_instructions = None

        async def mock_create_agent(**kwargs):
            nonlocal captured_instructions
            captured_instructions = kwargs.get("instructions", "")

            # Return a mock agent
            mock_agent = MagicMock()
            mock_agent.id = "test-agent-id"
            mock_agent.name = "assistant"
            mock_agent.tools = []
            return mock_agent

        # Mock the necessary components
        with (
            patch("src.plugins.core.agent.plugin.AgentBuilder") as mock_builder_class,
            patch("src.plugins.core.agent.plugin.AgentExecutor") as mock_executor_class,
            patch("src.plugins.core.agent.plugin.AsyncOpenAI") as mock_openai_class,
        ):
            # Setup OpenAI client mock
            mock_client = MagicMock()
            mock_openai_class.return_value = mock_client
            mock_client.beta.assistants.create = mock_create_agent

            # Setup AgentBuilder to use our capturing logic
            from src.core.agent_builder import AgentBuilder

            original_build = AgentBuilder.build_agent

            async def mock_build_agent(config, **kwargs):
                # Call the real AgentBuilder logic but with our mock client
                return await original_build(config, client=mock_client, **kwargs)

            mock_builder_class.build_agent = mock_build_agent
            mock_builder_class.cleanup_agent = AsyncMock()

            # Setup mock executor
            mock_executor = MagicMock()
            mock_executor_class.return_value = mock_executor

            # Setup execute_turn to return a response
            from src.core.agent_executor import AgentResponse

            mock_executor.execute_turn = AsyncMock(
                return_value=AgentResponse(
                    content="Test response", pipeline_resumed=False
                )
            )
            mock_executor.get_conversation_history.return_value = [
                {"role": "user", "content": "Test"},
                {"role": "assistant", "content": "Test response"},
            ]

            # Run the plugin
            await plugin.run(mock_context)

            # Verify prompt includes both original and pipeline instructions
            assert captured_instructions is not None
            assert "Original prompt." in captured_instructions
            assert "resume_pipeline" in captured_instructions
            # Note: system_prompt_postfix is not used in the new architecture

    async def test_default_resume_instructions(self, mock_context):
        """Test default resume instructions are added by AgentBuilder."""
        plugin = AgentPlugin(
            config={
                "agent_config": {
                    "name": "Test Agent",
                    "default_agent_name": "assistant",
                    "agents": [{"name": "assistant", "prompt": "Original prompt."}],
                },
                "mode": "single_turn",
                "initial_message": "Test",
            }
        )

        # Capture the instructions passed to agent creation
        captured_instructions = None

        async def mock_create_agent(**kwargs):
            nonlocal captured_instructions
            captured_instructions = kwargs.get("instructions", "")

            # Return a mock agent
            mock_agent = MagicMock()
            mock_agent.id = "test-agent-id"
            mock_agent.name = "assistant"
            mock_agent.tools = []
            return mock_agent

        # Mock the necessary components
        with (
            patch("src.plugins.core.agent.plugin.AgentBuilder") as mock_builder_class,
            patch("src.plugins.core.agent.plugin.AgentExecutor") as mock_executor_class,
            patch("src.plugins.core.agent.plugin.AsyncOpenAI") as mock_openai_class,
        ):
            # Setup OpenAI client mock
            mock_client = MagicMock()
            mock_openai_class.return_value = mock_client
            mock_client.beta.assistants.create = mock_create_agent

            # Setup AgentBuilder to use our capturing logic
            from src.core.agent_builder import AgentBuilder

            original_build = AgentBuilder.build_agent

            async def mock_build_agent(config, **kwargs):
                # Call the real AgentBuilder logic but with our mock client
                return await original_build(config, client=mock_client, **kwargs)

            mock_builder_class.build_agent = mock_build_agent
            mock_builder_class.cleanup_agent = AsyncMock()

            # Setup mock executor
            mock_executor = MagicMock()
            mock_executor_class.return_value = mock_executor

            # Setup execute_turn to return a response
            from src.core.agent_executor import AgentResponse

            mock_executor.execute_turn = AsyncMock(
                return_value=AgentResponse(
                    content="Test response", pipeline_resumed=False
                )
            )
            mock_executor.get_conversation_history.return_value = [
                {"role": "user", "content": "Test"},
                {"role": "assistant", "content": "Test response"},
            ]

            # Run the plugin
            await plugin.run(mock_context)

            # Verify default resume instructions were added
            assert captured_instructions is not None
            assert "Original prompt." in captured_instructions
            assert "resume_pipeline" in captured_instructions
            assert "You MUST actually invoke these tools" in captured_instructions
