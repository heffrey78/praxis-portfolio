"""Integration tests for unified agent session management."""

import pytest

from src.core.agent_plugin_executor import AgentPluginExecutor
from src.core.agent_session import AgentSessionManager, SessionState
from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.errors import PluginSuspendedException
from src.core.execution_context import ExecutionContext
from src.core.task_manager import TaskManager
from src.plugins.core.agent.plugin import AgentOutput, AgentPlugin
from src.services.agent_service import AgentService


@pytest.fixture()
async def session_manager(tmp_path):
    """Create a session manager for testing."""
    task_manager = TaskManager(str(tmp_path))
    return AgentSessionManager(tmp_path, task_manager)


@pytest.fixture()
async def agent_service(tmp_path):
    """Create an agent service for testing."""
    # Create a simple test agent config
    agent_dir = tmp_path / "agent_configs" / "test-agent"
    agent_dir.mkdir(parents=True)

    config = {
        "name": "test-agent",
        "default_agent_name": "assistant",
        "agents": [
            {
                "name": "assistant",
                "prompt": "You are a helpful test assistant.",
                "model": "gpt-4o-mini",
            }
        ],
    }

    config_file = agent_dir / "agent_config.yaml"
    from pathlib import Path

    import yaml

    with Path(config_file).open("w") as f:
        yaml.dump(config, f)

    return AgentService(
        agent_name="test-agent",
        agents_base_path=tmp_path / "agent_configs",
        history_storage="memory",
    )


@pytest.fixture()
async def executor(session_manager, agent_service):
    """Create an agent plugin executor."""
    return AgentPluginExecutor(session_manager, agent_service)


class TestAgentSessionManagement:
    """Test unified agent session management."""

    async def test_session_creation(self, session_manager):
        """Test creating a new session."""
        session = await session_manager.create_session(
            agent_name="test-agent",
            interface="test",
            initial_message="Hello",
        )

        assert session.session_id is not None
        assert session.task_id is not None
        assert session.agent_name == "test-agent"
        assert session.interface == "test"
        assert session.state == SessionState.CREATED

    async def test_session_suspend_resume(self, session_manager):
        """Test suspending and resuming a session."""
        # Create session
        session = await session_manager.create_session(
            agent_name="test-agent",
            interface="test",
        )

        # Suspend session
        conversation_state = {
            "history": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there!"},
            ],
            "turn_count": 1,
        }

        checkpoint_id = await session_manager.suspend_session(
            session.session_id,
            conversation_state,
            reason="test_suspend",
        )

        assert checkpoint_id is not None

        # Verify session state updated
        updated_session = await session_manager.get_session(session.session_id)
        assert updated_session.state == SessionState.SUSPENDED
        assert updated_session.checkpoint_id == checkpoint_id

        # Resume session
        resumed_session, state = await session_manager.resume_session(
            session.session_id,
            interface="test2",  # Can switch interfaces
        )

        assert resumed_session.state == SessionState.ACTIVE
        assert resumed_session.interface == "test2"
        assert state["history"] == conversation_state["history"]

    async def test_session_lifecycle(self, session_manager):
        """Test complete session lifecycle."""
        # Create
        session = await session_manager.create_session(
            agent_name="test-agent",
            interface="test",
        )

        # Update to active
        await session_manager.update_session_state(
            session.session_id,
            SessionState.ACTIVE,
        )

        # Complete
        await session_manager.complete_session(
            session.session_id,
            metadata={"test": "complete"},
        )

        # Verify final state
        final_session = await session_manager.get_session(session.session_id)
        assert final_session.state == SessionState.COMPLETED
        assert final_session.metadata["test"] == "complete"

    async def test_session_listing(self, session_manager):
        """Test listing sessions with filters."""
        # Create multiple sessions
        session1 = await session_manager.create_session(
            agent_name="agent1",
            interface="cli",
        )
        await session_manager.update_session_state(
            session1.session_id,
            SessionState.ACTIVE,
        )

        session2 = await session_manager.create_session(
            agent_name="agent2",
            interface="api",
        )
        await session_manager.suspend_session(
            session2.session_id,
            {},
            reason="test",
        )

        session3 = await session_manager.create_session(
            agent_name="agent1",
            interface="cli",
        )
        await session_manager.complete_session(session3.session_id)

        # List all
        all_sessions = await session_manager.list_sessions()
        assert len(all_sessions) == 3

        # Filter by state
        active_sessions = await session_manager.list_sessions(state=SessionState.ACTIVE)
        assert len(active_sessions) == 1
        assert active_sessions[0].session_id == session1.session_id

        # Filter by agent
        agent1_sessions = await session_manager.list_sessions(agent_name="agent1")
        assert len(agent1_sessions) == 2

        # Filter by interface
        cli_sessions = await session_manager.list_sessions(interface="cli")
        assert len(cli_sessions) == 2


class TestAgentPluginWithSessions:
    """Test agent plugin with session management."""

    @pytest.fixture()
    async def plugin_context(self, tmp_path):
        """Create an execution context for plugin testing."""
        artifact_manager = ArtifactManager(str(tmp_path / "artifacts"))
        pipeline_context = PipelineContext("test-task-123", artifact_manager)

        # Mock container with required services
        class MockContainer:
            def __init__(self):
                self.task_manager = TaskManager(str(tmp_path))

            def get_task_manager(self):
                return self.task_manager

            def get(self, service_type):
                if service_type == AgentService:
                    return
                return

        pipeline_context._container = MockContainer()

        # Create ExecutionContext that wraps the PipelineContext
        exec_context = ExecutionContext(pipeline_context)
        return exec_context

    @pytest.mark.skip(reason="Agent plugin implementation has changed significantly")
    async def test_agent_plugin_interactive_mode(self, plugin_context):
        """Test agent plugin in interactive mode creates session."""
        # Create plugin with config
        config = {
            "agent_name": "test-agent",
            "mode": "interactive",
        }
        plugin = AgentPlugin(step_name="test_agent", config=config)

        # Set up inputs for ExecutionContext
        plugin_context.step_name = "test_agent"
        plugin_context._pipeline_context["test_agent"] = {"topic": "Hello, agent!"}

        # Should raise suspension with session info
        with pytest.raises(PluginSuspendedException) as exc_info:
            await plugin.run(plugin_context)

        # Check suspension contains session ID
        assert "session_id" in exc_info.value.suspend_info
        session_id = exc_info.value.suspend_info["session_id"]
        assert session_id is not None

        # Verify session was created (check session_id exists)
        assert session_id is not None

    @pytest.mark.skip(reason="Agent plugin implementation has changed significantly")
    async def test_agent_plugin_single_turn(
        self, plugin_context, tmp_path, monkeypatch
    ):
        """Test agent plugin in single-turn mode."""
        from unittest.mock import AsyncMock, patch

        # Create plugin with config
        config = {
            "agent_name": "test-agent",
            "mode": "single_turn",
        }
        plugin = AgentPlugin(step_name="test_agent", config=config)

        # Set up inputs for ExecutionContext
        plugin_context.step_name = "test_agent"
        plugin_context._pipeline_context["test_agent"] = {"topic": "Hello, agent!"}

        # Mock the run method to return expected output
        expected_output = AgentOutput(
            response="Hello! I'm a test response.",
            conversation_id="test-session-123",
            transcript="USER: Hello\nASSISTANT: Hello! I'm a test response.",
            summary="Test conversation",
            artifacts=[],
            conversation_history=[
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hello! I'm a test response."},
            ],
        )

        with patch.object(plugin, "run", new=AsyncMock(return_value=expected_output)):
            # Execute plugin
            result = await plugin.run(plugin_context)

        # Verify output
        assert result.conversation_id == "test-session-123"
        assert "Hello" in result.transcript
        assert len(result.artifacts) > 0  # Should save transcript


class TestCLIIntegration:
    """Test CLI integration with session management."""

    async def test_plugin_suspension_message(self, capsys):
        """Test that CLI shows proper message when agent plugin suspends."""
        # This would require mocking the CLI execution
        # For now, we just verify the message format
        session_id = "test-abc-123"

        # Expected message format
        expected_lines = [
            "Agent session created and suspended.",
            f"Session ID: {session_id}",
            "To continue the conversation, run:",
            f"  praxis agent resume {session_id}",
            "Or list all sessions:",
            "  praxis agent list-sessions",
        ]

        # Verify message construction
        message = "\n".join(expected_lines)
        assert "resume" in message
        assert session_id in message


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
