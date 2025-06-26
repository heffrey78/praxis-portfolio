"""Integration test for agent plugin."""

import json

import pytest

from src.core.context import PipelineContext
from src.core.errors import PluginSuspendedException
from src.plugins.core.agent import AgentPlugin
from src.plugins.core.agent.models import AgentInput


class MockArtifactManager:
    """Mock artifact manager for testing."""

    def __init__(self):
        self.artifacts = {}

    def save_artifact(self, task_id: str, path: str, content: str) -> None:
        """Save artifact."""
        key = f"{task_id}/{path}"
        self.artifacts[key] = content

    def get_artifact(self, task_id: str, path: str) -> str:
        """Get artifact."""
        key = f"{task_id}/{path}"
        return self.artifacts.get(key)


@pytest.fixture()
def mock_context():
    """Create mock context."""
    artifact_manager = MockArtifactManager()
    context = PipelineContext(task_id="test-task", artifact_manager=artifact_manager)
    return context


@pytest.mark.asyncio()
async def test_agent_single_question_flow(mock_context):
    """Test agent with single question."""
    # Create plugin
    plugin = AgentPlugin(
        config={"questions": ["What is your name?"]}, step_name="ask_name"
    )

    # First run - should suspend
    with pytest.raises(PluginSuspendedException) as exc_info:
        await plugin.run(AgentInput(), mock_context)

    # Check suspension
    assert exc_info.value.args[0] == "Agent question: What is your name?"
    assert exc_info.value.suspend_info["question"] == "What is your name?"

    # Check state saved
    state_json = mock_context.artifact_manager.get_artifact(
        "test-task", "ask_name/conversation_state.json"
    )
    assert state_json is not None
    state = json.loads(state_json)
    assert state["current_index"] == 1
    assert state["waiting_for_answer"] is True

    # Resume with answer
    mock_context.update({"__resume_data__": {"ask_name": {"answer": "Alice"}}})

    # Should complete
    result = await plugin.run(AgentInput(), mock_context)
    assert result.completed is True
    assert len(result.dialogue) == 1
    assert result.dialogue[0]["question"] == "What is your name?"
    assert result.dialogue[0]["answer"] == "Alice"

    # Check dialogue artifact
    dialogue_json = mock_context.artifact_manager.get_artifact(
        "test-task", "ask_name/dialogue.json"
    )
    dialogue = json.loads(dialogue_json)
    assert dialogue == result.dialogue


@pytest.mark.asyncio()
async def test_agent_multiple_questions_flow(mock_context):
    """Test agent with multiple questions."""
    # Create plugin
    plugin = AgentPlugin(
        config={
            "questions": [
                "What is your name?",
                "What is your email?",
                "What is your phone?",
            ]
        },
        step_name="collect_info",
    )

    # Question 1
    with pytest.raises(PluginSuspendedException) as exc_info:
        await plugin.run(AgentInput(), mock_context)
    assert "What is your name?" in exc_info.value.args[0]

    # Answer 1
    mock_context.update({"__resume_data__": {"collect_info": {"answer": "Bob"}}})

    # Question 2
    with pytest.raises(PluginSuspendedException) as exc_info:
        await plugin.run(AgentInput(), mock_context)
    assert "What is your email?" in exc_info.value.args[0]

    # Check partial dialogue saved
    state_json = mock_context.artifact_manager.get_artifact(
        "test-task", "collect_info/conversation_state.json"
    )
    state = json.loads(state_json)
    assert len(state["dialogue"]) == 1
    assert state["dialogue"][0]["answer"] == "Bob"

    # Answer 2
    mock_context.update(
        {"__resume_data__": {"collect_info": {"answer": "bob@example.com"}}}
    )

    # Question 3
    with pytest.raises(PluginSuspendedException) as exc_info:
        await plugin.run(AgentInput(), mock_context)
    assert "What is your phone?" in exc_info.value.args[0]

    # Answer 3
    mock_context.update({"__resume_data__": {"collect_info": {"answer": "555-1234"}}})

    # Should complete
    result = await plugin.run(AgentInput(), mock_context)
    assert result.completed is True
    assert len(result.dialogue) == 3

    # Verify all answers
    assert result.dialogue[0]["question"] == "What is your name?"
    assert result.dialogue[0]["answer"] == "Bob"
    assert result.dialogue[1]["question"] == "What is your email?"
    assert result.dialogue[1]["answer"] == "bob@example.com"
    assert result.dialogue[2]["question"] == "What is your phone?"
    assert result.dialogue[2]["answer"] == "555-1234"


@pytest.mark.asyncio()
async def test_agent_resume_with_empty_answer(mock_context):
    """Test resuming with empty answer."""
    plugin = AgentPlugin(
        config={"questions": ["What is your name?"]}, step_name="ask_name"
    )

    # First suspend
    with pytest.raises(PluginSuspendedException):
        await plugin.run(AgentInput(), mock_context)

    # Resume with empty answer (empty string)
    mock_context.update({"__resume_data__": {"ask_name": {"answer": ""}}})

    # Should complete with empty answer
    result = await plugin.run(AgentInput(), mock_context)
    assert result.completed is True
    assert len(result.dialogue) == 1
    assert result.dialogue[0]["answer"] == ""


@pytest.mark.asyncio()
async def test_agent_state_recovery(mock_context):
    """Test recovering from corrupted state."""
    plugin = AgentPlugin(config={"questions": ["Q1", "Q2"]}, step_name="test")

    # Save corrupted state
    mock_context.artifact_manager.save_artifact(
        "test-task", "test/conversation_state.json", "invalid json"
    )

    # Should start fresh
    with pytest.raises(PluginSuspendedException) as exc_info:
        await plugin.run(AgentInput(), mock_context)

    assert exc_info.value.suspend_info["question"] == "Q1"
    assert exc_info.value.suspend_info["question_index"] == 0
