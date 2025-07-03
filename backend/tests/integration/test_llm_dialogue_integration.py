"""Integration tests for LLM dialogue mode."""

import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest

from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import ParamDefinition, PipelineDefinition
from src.core.step_config import StepConfig


@pytest.mark.integration()
class TestLLMDialogueIntegration:
    """Test LLM dialogue integration with interactive pipeline executor."""

    @pytest.fixture()
    def container(self, tmp_path):
        """Create a dependency container."""
        return DependencyContainer({"artifacts_dir": str(tmp_path / "artifacts")})

    @pytest.fixture()
    def test_pipeline(self):
        """Create a test pipeline with agent step."""
        return PipelineDefinition(
            id="test-llm-dialogue",
            name="Test LLM Dialogue Pipeline",
            description="Pipeline for testing LLM dialogue mode",
            steps=[
                StepConfig(
                    name="agent",
                    plugin="agent",
                    config={
                        "agent_name": "test-agent",
                        "instructions": "Ask the user for their name",
                        "suspend_for_interaction": True,
                        "use_unified_executor": True,
                    },
                )
            ],
            params=[
                ParamDefinition(
                    name="dialogue_mode",
                    type="string",
                    required=False,
                    description="Dialogue mode",
                    default="llm",
                ),
                ParamDefinition(
                    name="prompt",
                    type="string",
                    required=False,
                    description="LLM system prompt",
                    default="You are a helpful test user. When asked for your name, respond with 'Test User'.",
                ),
                ParamDefinition(
                    name="model",
                    type="string",
                    required=False,
                    description="LLM model to use",
                    default="gpt-4",
                ),
            ],
        )

    def test_llm_dialogue_provider_creation_unit(self):
        """Unit test for LLM dialogue provider creation logic."""
        from src.cli.llm_dialogue_provider import LLMDialogueProvider

        # Create a mock context-like object
        context = {
            "dialogue_mode": "llm",
            "prompt": "You are a helpful test user.",
            "model": "gpt-4",
            "temperature": "0.8",
        }

        # Mock the LLM plugin to avoid actual API calls
        with patch("src.cli.llm_dialogue_provider.LLMPlugin") as mock_llm_plugin:
            mock_llm_instance = Mock()
            mock_llm_plugin.return_value = mock_llm_instance

            # Test the dialogue provider creation logic
            dialogue_provider = None

            # This is the logic from _handle_unified_executor_suspension
            if context.get("dialogue_mode") == "llm" or "prompt" in context:
                prompt = context.get(
                    "prompt",
                    "You are a helpful user responding to an AI assistant's questions.",
                )
                model = context.get("model")
                temperature = float(context.get("temperature", "0.7"))

                dialogue_provider = LLMDialogueProvider(
                    prompt=prompt,
                    model=model,
                    temperature=temperature,
                    console=Mock(),
                    artifact_manager=Mock(),
                    provider_manager=Mock(),
                )

        # Verify the dialogue provider was created correctly
        assert dialogue_provider is not None
        assert isinstance(dialogue_provider, LLMDialogueProvider)
        assert dialogue_provider.prompt == "You are a helpful test user."
        assert dialogue_provider.llm_plugin is not None
        assert mock_llm_plugin.called

        # Verify the LLM plugin was initialized with correct config
        call_kwargs = mock_llm_plugin.call_args.kwargs
        assert call_kwargs["config"]["model"] == "gpt-4"
        assert call_kwargs["config"]["temperature"] == 0.8

    @pytest.mark.asyncio()
    async def test_llm_dialogue_provider_protocol(self):
        """Test that LLMDialogueProvider implements the protocol correctly."""
        from src.cli.llm_dialogue_provider import LLMDialogueProvider

        # Create an LLM dialogue provider
        with patch("src.cli.llm_dialogue_provider.LLMPlugin"):
            provider = LLMDialogueProvider(prompt="Test prompt", model="gpt-4")

        # Verify it implements the protocol methods
        assert hasattr(provider, "get_next_response")
        assert hasattr(provider, "has_responses")
        assert callable(provider.get_next_response)
        assert callable(provider.has_responses)

        # Verify it can be used as DialogueProviderProtocol
        assert isinstance(provider.has_responses(), bool)
        assert provider.has_responses() is True

    def test_llm_dialogue_provider_conversation_flow(self):
        """Test LLM dialogue provider conversation flow."""
        from src.cli.llm_dialogue_provider import LLMDialogueProvider

        # Mock the LLM plugin
        with patch("src.cli.llm_dialogue_provider.LLMPlugin") as mock_llm_plugin_class:
            mock_llm_instance = Mock()
            mock_llm_result = Mock()
            mock_llm_result.response = "My name is Test User."

            # Create a mock coroutine that returns our result
            async def mock_run(context):
                return mock_llm_result

            mock_llm_instance.run = AsyncMock(return_value=mock_llm_result)
            mock_llm_plugin_class.return_value = mock_llm_instance

            # Patch asyncio where it's imported in the module
            with patch("asyncio.get_event_loop") as mock_get_loop:
                # Mock the event loop to handle run_until_complete
                mock_loop = Mock()

                def run_until_complete(coro):
                    # For testing, just return the mocked result synchronously
                    return asyncio.run(coro)

                mock_loop.run_until_complete = run_until_complete
                mock_get_loop.return_value = mock_loop

                # Create provider
                provider = LLMDialogueProvider(
                    prompt="You are a helpful test user. When asked for your name, respond with 'Test User'.",
                    model="gpt-4",
                )

                # Simulate agent asking a question
                provider.update_conversation(
                    {"role": "assistant", "content": "What is your name?"}
                )

                # Get response
                response = provider.get_next_response()

                # Verify
                assert response == "My name is Test User."
                assert (
                    len(provider.conversation_history) == 2
                )  # Agent question + user response
                assert provider.conversation_history[0]["role"] == "assistant"
                assert provider.conversation_history[1]["role"] == "user"
                assert (
                    provider.conversation_history[1]["content"]
                    == "My name is Test User."
                )
