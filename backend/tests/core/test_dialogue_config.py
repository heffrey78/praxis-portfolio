"""Tests for DialogueConfiguration."""

import pytest

from src.core.dialogue_config import DialogueConfiguration, DialogueMode


class TestDialogueConfiguration:
    """Test cases for DialogueConfiguration."""

    def test_direct_mode_valid(self) -> None:
        """Test creating valid direct mode configuration."""
        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses=["response1", "response2"]
        )

        assert config.mode == DialogueMode.DIRECT
        assert config.responses == ["response1", "response2"]
        assert config.model is None
        assert config.system_prompt is None

    def test_direct_mode_with_file_path(self) -> None:
        """Test direct mode with file path."""
        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses="@dialogue.txt"
        )

        assert config.mode == DialogueMode.DIRECT
        assert config.responses == "@dialogue.txt"

    def test_direct_mode_missing_responses(self) -> None:
        """Test direct mode requires responses."""
        with pytest.raises(
            ValueError, match="Direct mode requires 'responses' parameter"
        ):
            DialogueConfiguration(mode=DialogueMode.DIRECT)

    def test_llm_mode_valid(self) -> None:
        """Test creating valid LLM mode configuration."""
        config = DialogueConfiguration(
            mode=DialogueMode.LLM,
            model="gpt-4",
            system_prompt="You are a helpful assistant",
            temperature=0.8,
            max_tokens=100,
            greeting="Hello!",
        )

        assert config.mode == DialogueMode.LLM
        assert config.model == "gpt-4"
        assert config.system_prompt == "You are a helpful assistant"
        assert config.temperature == 0.8
        assert config.max_tokens == 100
        assert config.greeting == "Hello!"
        assert config.responses is None

    def test_llm_mode_missing_model(self) -> None:
        """Test LLM mode requires model."""
        with pytest.raises(ValueError, match="LLM mode requires 'model' parameter"):
            DialogueConfiguration(
                mode=DialogueMode.LLM, system_prompt="You are a helpful assistant"
            )

    def test_llm_mode_missing_system_prompt(self) -> None:
        """Test LLM mode requires system prompt."""
        with pytest.raises(
            ValueError, match="LLM mode requires 'system_prompt' parameter"
        ):
            DialogueConfiguration(mode=DialogueMode.LLM, model="gpt-4")

    def test_from_dict_direct_mode(self) -> None:
        """Test creating configuration from dict for direct mode."""
        data = {"dialogue": ["response1", "response2"], "other_param": "value"}

        config = DialogueConfiguration.from_dict(data)

        assert config.mode == DialogueMode.DIRECT
        assert config.responses == ["response1", "response2"]
        assert config.context == data

    def test_from_dict_llm_mode(self) -> None:
        """Test creating configuration from dict for LLM mode."""
        data = {
            "dialogue_mode": "llm",
            "model": "gpt-4",
            "system_prompt": "You are helpful",
            "temperature": "0.9",
            "max_tokens": 150,
            "greeting": "Hi there!",
        }

        config = DialogueConfiguration.from_dict(data)

        assert config.mode == DialogueMode.LLM
        assert config.model == "gpt-4"
        assert config.system_prompt == "You are helpful"
        assert config.temperature == 0.9
        assert config.max_tokens == 150
        assert config.greeting == "Hi there!"

    def test_to_dict_direct_mode(self) -> None:
        """Test converting direct mode config to dict."""
        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses=["resp1", "resp2"]
        )

        result = config.to_dict()

        assert result["dialogue_mode"] == "direct"
        assert result["dialogue"] == ["resp1", "resp2"]

    def test_to_dict_llm_mode(self) -> None:
        """Test converting LLM mode config to dict."""
        config = DialogueConfiguration(
            mode=DialogueMode.LLM,
            model="gpt-4",
            system_prompt="Be helpful",
            temperature=0.5,
            max_tokens=200,
        )

        result = config.to_dict()

        assert result["dialogue_mode"] == "llm"
        assert result["model"] == "gpt-4"
        assert result["system_prompt"] == "Be helpful"
        assert result["temperature"] == 0.5
        assert result["max_tokens"] == 200

    def test_roundtrip_conversion(self) -> None:
        """Test converting to dict and back preserves data."""
        original = {
            "dialogue_mode": "llm",
            "model": "gpt-3.5",
            "system_prompt": "Test prompt",
            "temperature": "0.7",
            "custom_field": "custom_value",
        }

        config = DialogueConfiguration.from_dict(original)
        result = config.to_dict()

        assert result["dialogue_mode"] == "llm"
        assert result["model"] == "gpt-3.5"
        assert result["system_prompt"] == "Test prompt"
        assert result["temperature"] == 0.7
        assert result["custom_field"] == "custom_value"  # Context preserved

    def test_default_context(self) -> None:
        """Test that context defaults to empty dict."""
        config = DialogueConfiguration(mode=DialogueMode.DIRECT, responses=["test"])

        assert config.context == {}

    def test_frozen_dataclass(self) -> None:
        """Test that configuration is immutable."""
        config = DialogueConfiguration(mode=DialogueMode.DIRECT, responses=["test"])

        with pytest.raises(AttributeError):
            config.mode = DialogueMode.LLM  # type: ignore
