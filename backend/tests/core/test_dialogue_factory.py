"""Tests for DialogueProviderFactory."""

from unittest.mock import MagicMock, patch

import pytest
from rich.console import Console

from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.dialogue_factory import DialogueProviderFactory
from src.core.file_loader import InMemoryFileLoader


class TestDialogueProviderFactory:
    """Test cases for DialogueProviderFactory."""

    def test_create_direct_provider_from_config(self) -> None:
        """Test creating direct dialogue provider from configuration."""
        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses=["resp1", "resp2"]
        )

        provider = DialogueProviderFactory.create_from_config(config)

        assert provider.total_count() == 2
        assert provider.get_next_response() == "resp1"
        assert provider.get_next_response() == "resp2"

    def test_create_direct_provider_with_file_loader(self) -> None:
        """Test creating direct provider with custom file loader."""
        file_loader = InMemoryFileLoader()
        file_loader.add_file("/test/responses.txt", "line1\nline2\nline3")

        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses="/test/responses.txt"
        )

        provider = DialogueProviderFactory.create_from_config(
            config, file_loader=file_loader
        )

        assert provider.total_count() == 3
        assert provider.get_next_response() == "line1"

    def test_create_llm_provider_from_config(self) -> None:
        """Test creating LLM dialogue provider from configuration."""
        config = DialogueConfiguration(
            mode=DialogueMode.LLM,
            model="gpt-4",
            system_prompt="Test prompt",
            temperature=0.5,
        )

        # Mock dependencies
        artifact_manager = MagicMock()
        provider_manager = MagicMock()

        with patch("src.plugins.core.llm.plugin.LLMPlugin") as mock_llm:
            provider = DialogueProviderFactory.create_from_config(
                config,
                artifact_manager=artifact_manager,
                provider_manager=provider_manager,
            )

            # Should create LLMDialogueProvider
            assert hasattr(provider, "prompt")
            assert provider.prompt == "Test prompt"
            assert provider.total_count() == -1  # Unlimited

    def test_create_from_config_invalid_mode(self) -> None:
        """Test error handling for invalid configuration mode."""
        # Create a config with invalid mode by bypassing validation
        config = DialogueConfiguration.__new__(DialogueConfiguration)
        object.__setattr__(config, "mode", "invalid")
        object.__setattr__(config, "context", {})

        with pytest.raises(ValueError, match="Unsupported dialogue mode"):
            DialogueProviderFactory.create_from_config(config)

    def test_create_from_parameters_direct_mode(self) -> None:
        """Test creating provider from parameters with direct dialogue."""
        params = {"dialogue": '["resp1", "resp2", "resp3"]'}

        provider = DialogueProviderFactory.create_from_parameters(params)

        assert provider is not None
        assert provider.total_count() == 3
        assert provider.get_next_response() == "resp1"

    def test_create_from_parameters_direct_file(self) -> None:
        """Test creating provider from parameters with file path."""
        file_loader = InMemoryFileLoader()
        file_loader.add_file("/test/dialogue.txt", "response1\nresponse2")

        params = {"dialogue": "@/test/dialogue.txt"}

        provider = DialogueProviderFactory.create_from_parameters(
            params, file_loader=file_loader
        )

        assert provider is not None
        assert provider.total_count() == 2

    def test_create_from_parameters_llm_mode(self) -> None:
        """Test creating provider from parameters with LLM mode."""
        params = {
            "dialogue_mode": "llm",
            "prompt": "Test system prompt",
            "model": "gpt-3.5",
            "temperature": "0.8",
        }

        # Mock dependencies
        artifact_manager = MagicMock()
        provider_manager = MagicMock()

        with patch("src.plugins.core.llm.plugin.LLMPlugin"):
            provider = DialogueProviderFactory.create_from_parameters(
                params,
                artifact_manager=artifact_manager,
                provider_manager=provider_manager,
            )

            assert provider is not None
            assert hasattr(provider, "prompt")
            assert provider.prompt == "Test system prompt"

    def test_create_from_parameters_llm_mode_prompt_only(self) -> None:
        """Test creating LLM provider with only prompt parameter."""
        params = {"prompt": "You are a helpful assistant"}

        with patch("src.plugins.core.llm.plugin.LLMPlugin"):
            provider = DialogueProviderFactory.create_from_parameters(params)

            assert provider is not None
            assert hasattr(provider, "prompt")
            assert provider.prompt == "You are a helpful assistant"

    def test_create_from_parameters_no_dialogue(self) -> None:
        """Test creating provider with no dialogue parameters."""
        params = {"other_param": "value"}

        provider = DialogueProviderFactory.create_from_parameters(params)

        assert provider is None

    def test_create_from_parameters_invalid_dialogue(self) -> None:
        """Test handling invalid dialogue parameter."""
        params = {"dialogue": "invalid[json"}

        # Should return None on parse error
        provider = DialogueProviderFactory.create_from_parameters(params)

        assert provider is None

    def test_create_direct_provider_convenience(self) -> None:
        """Test convenience method for creating direct provider."""
        responses = ["resp1", "resp2"]
        console = Console()

        provider = DialogueProviderFactory.create_direct_provider(
            responses, console=console
        )

        assert provider.total_count() == 2
        assert provider.get_next_response() == "resp1"

    def test_create_llm_provider_convenience(self) -> None:
        """Test convenience method for creating LLM provider."""
        prompt = "Test prompt"
        model = "gpt-4"
        temperature = 0.9

        with patch("src.plugins.core.llm.plugin.LLMPlugin"):
            provider = DialogueProviderFactory.create_llm_provider(
                prompt=prompt, model=model, temperature=temperature
            )

            assert hasattr(provider, "prompt")
            assert provider.prompt == prompt

    def test_factory_with_console(self) -> None:
        """Test factory passes console to providers."""
        console = Console(force_terminal=True)
        config = DialogueConfiguration(mode=DialogueMode.DIRECT, responses=["test"])

        provider = DialogueProviderFactory.create_from_config(config, console=console)

        # Provider should have the console
        assert hasattr(provider, "console")
        assert provider.console == console

    def test_create_from_parameters_with_default_prompt(self) -> None:
        """Test LLM mode uses default prompt when not specified."""
        params = {"dialogue_mode": "llm"}

        # Should still create provider with default prompt
        with patch("src.plugins.core.llm.plugin.LLMPlugin"):
            provider = DialogueProviderFactory.create_from_parameters(params)

            assert provider is not None
            assert hasattr(provider, "prompt")
            assert "helpful user" in provider.prompt

    def test_dialogue_provider_protocol_compliance(self) -> None:
        """Test that created providers comply with DialogueProviderProtocol."""
        config = DialogueConfiguration(mode=DialogueMode.DIRECT, responses=["test"])

        provider = DialogueProviderFactory.create_from_config(config)

        # Check all protocol methods exist
        assert hasattr(provider, "get_next_response")
        assert hasattr(provider, "has_responses")
        assert hasattr(provider, "peek_next_response")
        assert hasattr(provider, "reset")
        assert hasattr(provider, "remaining_count")
        assert hasattr(provider, "total_count")
        assert hasattr(provider, "update_conversation")

        # Verify they work
        assert provider.has_responses() is True
        assert provider.peek_next_response() == "test"
        assert provider.remaining_count() == 1
        assert provider.total_count() == 1
        provider.update_conversation({"role": "user", "content": "msg"})
        provider.reset()
