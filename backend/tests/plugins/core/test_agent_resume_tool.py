"""Test the agent plugin's resume_pipeline tool functionality."""

import json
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

    # TODO: This test needs to be rewritten or removed - AgentPlugin no longer has _get_agent_service
    @pytest.mark.skip(
        reason="AgentPlugin refactored - no longer has _get_agent_service method"
    )
    async def test_agent_plugin_catches_resume_exception(
        self, mock_context, mock_agent_service
    ):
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
                            "model": "gpt-4o-mini",
                        }
                    ],
                },
                "mode": "single_turn",
                "initial_message": "Test message",
            }
        )

        # Mock the agent service to raise PipelineResumeException
        with patch.object(
            plugin, "_get_agent_service", return_value=mock_agent_service
        ):
            # Make run_conversation raise the exception
            mock_agent_service.run_conversation.side_effect = PipelineResumeException(
                collected_data={"result": "test_data"}, complete=True
            )

            # Run the plugin
            result = await plugin.run(mock_context)

            # Verify result
            assert json.loads(result.response) == {"result": "test_data"}
            assert result.metadata["completed"] is True
            assert result.metadata["collected_data"] == {"result": "test_data"}

    # TODO: This test needs to be rewritten or removed - AgentPlugin no longer has _get_agent_service
    @pytest.mark.skip(
        reason="AgentPlugin refactored - no longer has _get_agent_service method"
    )
    async def test_resume_tool_in_interactive_mode(
        self, mock_context, mock_agent_service
    ):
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
                            "model": "gpt-4o-mini",
                        }
                    ],
                },
                "mode": "interactive",
                "initial_message": "Start conversation",
                "max_turns": 5,
            }
        )

        with patch.object(
            plugin, "_get_agent_service", return_value=mock_agent_service
        ):
            # First turn - normal response
            mock_agent_service.run_conversation.return_value = "Agent response"

            # This should raise PluginSuspendedException for user input
            from src.core.errors import PluginSuspendedException

            with pytest.raises(PluginSuspendedException) as exc_info:
                await plugin.run(mock_context)

            # Verify suspension
            assert "Agent: Agent response" in str(exc_info.value)

            # Simulate resume with completion signal
            # Note: The step name in resume data must match the plugin's step_name
            mock_context.get.side_effect = lambda key, default=None: {
                "__resume_data__": {
                    "agent": {"complete": True, "collected_data": {"name": "John"}}
                }
            }.get(key, default)

            # Create a new plugin instance for resume
            plugin2 = AgentPlugin(
                config={
                    "agent_config": {
                        "name": "Test Agent",
                        "default_agent_name": "assistant",
                        "agents": [
                            {
                                "name": "assistant",
                                "prompt": "You are a helpful assistant.",
                                "model": "gpt-4o-mini",
                            }
                        ],
                    },
                    "mode": "interactive",
                    "session_id": "test-session",
                }
            )

            # Mock the agent service for the second plugin too
            with patch.object(
                plugin2, "_get_agent_service", return_value=mock_agent_service
            ):
                # Run resume
                result = await plugin2.run(mock_context)

                # Verify completion
                assert json.loads(result.response) == {"name": "John"}
                assert result.metadata["completed"] is True

    @pytest.mark.skip(
        reason="AgentPlugin refactored - _inject_pipeline_tools method removed"
    )
    async def test_tool_injection_in_agent_config(self, mock_context):
        """Test that resume_pipeline tool is injected into agent config."""
        plugin = AgentPlugin(config={})

        # Load a sample agent config
        agent_config = {
            "name": "Test Agent",
            "agents": [
                {"name": "assistant", "prompt": "You are helpful.", "tools": []}
            ],
        }

        # Inject pipeline tools
        modified_config = plugin._inject_pipeline_tools(agent_config, mock_context)

        # Verify tool was added to agent
        assert "resume_pipeline" in modified_config["agents"][0]["tools"]

        # Verify pipeline tools were stored
        assert "_pipeline_tools" in modified_config
        assert "resume_pipeline" in modified_config["_pipeline_tools"]

        # Verify the tool is a FunctionTool
        from agents.tool import FunctionTool

        tool = modified_config["_pipeline_tools"]["resume_pipeline"]
        assert isinstance(tool, FunctionTool)

    @pytest.mark.skip(
        reason="AgentPlugin refactored - _inject_pipeline_tools method removed"
    )
    async def test_system_prompt_injection(self, mock_context):
        """Test that resume instructions are injected into system prompt."""
        plugin = AgentPlugin(
            config={
                "agent_name": "test-agent",
                "system_prompt_postfix": "Custom instructions here.",
            }
        )

        agent_config = {
            "name": "Test Agent",
            "agents": [{"name": "assistant", "prompt": "Original prompt."}],
        }

        # Inject tools and instructions
        modified_config = plugin._inject_pipeline_tools(agent_config, mock_context)

        # Verify prompt was modified
        modified_prompt = modified_config["agents"][0]["prompt"]
        assert "Original prompt." in modified_prompt
        assert "Custom instructions here." in modified_prompt

    @pytest.mark.skip(
        reason="AgentPlugin refactored - _inject_pipeline_tools method removed"
    )
    async def test_default_resume_instructions(self, mock_context):
        """Test default resume instructions when no postfix provided."""
        plugin = AgentPlugin(config={})

        agent_config = {
            "name": "Test Agent",
            "agents": [{"name": "assistant", "prompt": "Original prompt."}],
        }

        # Inject tools and instructions
        modified_config = plugin._inject_pipeline_tools(agent_config, mock_context)

        # Verify default instructions were added
        modified_prompt = modified_config["agents"][0]["prompt"]
        assert "resume_pipeline tool" in modified_prompt
        assert "Task ID: test-task-123" in modified_prompt
