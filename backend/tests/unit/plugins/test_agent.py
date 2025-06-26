"""Unit tests for minimal agent plugin."""

import json
from unittest.mock import Mock

import pytest

from src.core.errors import PluginSuspendedException
from src.plugins.core.agent import AgentPlugin
from src.plugins.core.agent.models import AgentInput, AgentOutput
from src.plugins.core.agent.types import ConversationState


class TestConversationState:
    """Test ConversationState functionality."""

    def test_init(self):
        """Test initialization."""
        questions = ["What is your name?", "What is your quest?"]
        state = ConversationState(questions=questions)

        assert state.questions == questions
        assert state.dialogue == []
        assert state.current_index == 0
        assert state.waiting_for_answer is False

    def test_get_next_question(self):
        """Test getting next question."""
        state = ConversationState(questions=["Q1", "Q2"])

        # First question
        q1 = state.get_next_question()
        assert q1 == "Q1"
        assert state.current_index == 1
        assert state.waiting_for_answer is True

        # Second question
        q2 = state.get_next_question()
        assert q2 == "Q2"
        assert state.current_index == 2
        assert state.waiting_for_answer is True

        # No more questions
        with pytest.raises(IndexError, match="No more questions"):
            state.get_next_question()

    def test_has_more_questions(self):
        """Test checking for more questions."""
        state = ConversationState(questions=["Q1", "Q2"])

        assert state.has_more_questions() is True
        state.get_next_question()
        assert state.has_more_questions() is True
        state.get_next_question()
        assert state.has_more_questions() is False

    def test_add_answer(self):
        """Test adding answers."""
        state = ConversationState(questions=["What is your name?"])

        # Can't add answer before asking question
        state.add_answer("Test")
        assert state.dialogue == []

        # Ask question then answer
        state.get_next_question()
        state.add_answer("Alice")

        assert len(state.dialogue) == 1
        assert state.dialogue[0]["question"] == "What is your name?"
        assert state.dialogue[0]["answer"] == "Alice"
        assert state.waiting_for_answer is False

    def test_serialization(self):
        """Test to_dict and from_dict."""
        state = ConversationState(questions=["Q1", "Q2"])
        state.get_next_question()
        state.add_answer("A1")

        # Serialize
        data = state.to_dict()
        assert data["questions"] == ["Q1", "Q2"]
        assert data["dialogue"] == [{"question": "Q1", "answer": "A1"}]
        assert data["current_index"] == 1
        assert data["waiting_for_answer"] is False

        # Deserialize
        new_state = ConversationState.from_dict(data)
        assert new_state.questions == state.questions
        assert new_state.dialogue == state.dialogue
        assert new_state.current_index == state.current_index
        assert new_state.waiting_for_answer == state.waiting_for_answer


class TestAgentPlugin:
    """Test AgentPlugin functionality."""

    @pytest.fixture()
    def mock_context(self):
        """Create mock pipeline context."""
        context = Mock()
        context.get = Mock(return_value={})
        context.get_artifact = Mock(return_value=None)
        context.save_artifact = Mock(return_value=None)
        return context

    @pytest.fixture()
    def agent_plugin(self):
        """Create agent plugin instance."""
        config = {"questions": ["What is your name?", "What is your email?"]}
        plugin = AgentPlugin(config=config, step_name="test_agent")
        return plugin

    @pytest.mark.asyncio()
    async def test_first_run_suspends(self, agent_plugin, mock_context):
        """Test that first run suspends with first question."""
        inputs = AgentInput()

        with pytest.raises(PluginSuspendedException) as exc_info:
            await agent_plugin.run(inputs, mock_context)

        # Check suspension details
        exc = exc_info.value
        assert (
            exc.args[0] == "Agent question: What is your name?"
        )  # message is first arg
        assert exc.suspend_info["question"] == "What is your name?"
        assert exc.suspend_info["question_index"] == 0

        # Check schema
        assert exc.resume_schema["type"] == "object"
        assert "answer" in exc.resume_schema["properties"]
        assert "answer" in exc.resume_schema["required"]

        # Check state was saved
        mock_context.save_artifact.assert_called()
        call_args = mock_context.save_artifact.call_args_list[0]
        assert call_args[0][0] == "conversation_state.json"

    @pytest.mark.asyncio()
    async def test_resume_with_answer(self, agent_plugin, mock_context):
        """Test resuming with answer to first question."""
        # Setup saved state
        saved_state = {
            "questions": ["What is your name?", "What is your email?"],
            "dialogue": [],
            "current_index": 1,
            "waiting_for_answer": True,
        }
        mock_context.get_artifact.return_value = json.dumps(saved_state)

        # Provide resume data
        mock_context.get.return_value = {"test_agent": {"answer": "Alice"}}

        inputs = AgentInput()

        # Should suspend again with second question
        with pytest.raises(PluginSuspendedException) as exc_info:
            await agent_plugin.run(inputs, mock_context)

        exc = exc_info.value
        assert exc.args[0] == "Agent question: What is your email?"
        assert exc.suspend_info["question"] == "What is your email?"
        assert exc.suspend_info["question_index"] == 1

    @pytest.mark.asyncio()
    async def test_complete_dialogue(self, agent_plugin, mock_context):
        """Test completing all questions."""
        # Setup state after all questions answered
        saved_state = {
            "questions": ["What is your name?", "What is your email?"],
            "dialogue": [{"question": "What is your name?", "answer": "Alice"}],
            "current_index": 2,  # Past last question
            "waiting_for_answer": True,
        }
        mock_context.get_artifact.return_value = json.dumps(saved_state)

        # Provide final answer
        mock_context.get.return_value = {"test_agent": {"answer": "alice@example.com"}}

        inputs = AgentInput()
        result = await agent_plugin.run(inputs, mock_context)

        # Check output
        assert isinstance(result, AgentOutput)
        assert result.completed is True
        assert len(result.dialogue) == 2
        assert result.dialogue[0]["question"] == "What is your name?"
        assert result.dialogue[0]["answer"] == "Alice"
        assert result.dialogue[1]["question"] == "What is your email?"
        assert result.dialogue[1]["answer"] == "alice@example.com"

        # Check dialogue artifact saved
        dialogue_calls = [
            call
            for call in mock_context.save_artifact.call_args_list
            if call[0][0] == "dialogue.json"
        ]
        assert len(dialogue_calls) == 1

    @pytest.mark.asyncio()
    async def test_single_question(self, mock_context):
        """Test with single question."""
        config = {"questions": ["What is your name?"]}
        plugin = AgentPlugin(config=config, step_name="single_q")

        # First run - suspend
        with pytest.raises(PluginSuspendedException) as exc_info:
            await plugin.run(AgentInput(), mock_context)

        assert exc_info.value.args[0] == "Agent question: What is your name?"

        # Setup resume
        saved_state = {
            "questions": ["What is your name?"],
            "dialogue": [],
            "current_index": 1,
            "waiting_for_answer": True,
        }
        mock_context.get_artifact.return_value = json.dumps(saved_state)
        mock_context.get.return_value = {"single_q": {"answer": "Bob"}}

        # Should complete
        result = await plugin.run(AgentInput(), mock_context)
        assert result.completed is True
        assert len(result.dialogue) == 1
        assert result.dialogue[0]["answer"] == "Bob"

    @pytest.mark.asyncio()
    async def test_invalid_state_recovery(self, agent_plugin, mock_context):
        """Test recovery from corrupted state."""
        # Return corrupted state
        mock_context.get_artifact.return_value = "invalid json"

        inputs = AgentInput()

        # Should start fresh and suspend with first question
        with pytest.raises(PluginSuspendedException) as exc_info:
            await agent_plugin.run(inputs, mock_context)

        assert exc_info.value.args[0] == "Agent question: What is your name?"
        assert exc_info.value.suspend_info["question_index"] == 0

    @pytest.mark.asyncio()
    async def test_empty_questions_validation(self, mock_context):
        """Test that empty questions list is rejected."""
        with pytest.raises(Exception):  # Pydantic validation
            config = {"questions": []}
            AgentPlugin(config=config, step_name="test")
