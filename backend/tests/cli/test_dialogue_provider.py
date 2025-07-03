"""Tests for DialogueProvider class."""

from pathlib import Path

import pytest
from rich.console import Console

from src.cli.dialogue_provider import DialogueProvider
from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.errors import PluginExecutionError
from src.core.file_loader import InMemoryFileLoader


class TestDialogueProvider:
    """Test cases for DialogueProvider functionality."""

    def test_init_with_list(self) -> None:
        """Test initialization with a list of responses."""
        responses = ["response1", "response2", "response3"]
        provider = DialogueProvider(responses)

        assert provider.total_count() == 3
        assert provider.remaining_count() == 3
        assert provider.has_responses() is True

    def test_init_with_empty_list(self) -> None:
        """Test initialization with empty list raises error."""
        with pytest.raises(PluginExecutionError, match="No valid responses"):
            DialogueProvider([])

    def test_init_with_list_of_empty_strings(self) -> None:
        """Test initialization filters out empty strings."""
        with pytest.raises(PluginExecutionError, match="No valid responses"):
            DialogueProvider(["", "  ", "\n"])

    def test_get_next_response(self) -> None:
        """Test FIFO response consumption."""
        responses = ["first", "second", "third"]
        provider = DialogueProvider(responses)

        assert provider.get_next_response() == "first"
        assert provider.remaining_count() == 2

        assert provider.get_next_response() == "second"
        assert provider.remaining_count() == 1

        assert provider.get_next_response() == "third"
        assert provider.remaining_count() == 0
        assert provider.has_responses() is False

    def test_get_next_response_exhausted(self) -> None:
        """Test error when responses exhausted."""
        provider = DialogueProvider(["single"])
        provider.get_next_response()

        with pytest.raises(PluginExecutionError, match="Dialogue responses exhausted"):
            provider.get_next_response()

    def test_peek_next_response(self) -> None:
        """Test peeking without consuming."""
        responses = ["first", "second"]
        provider = DialogueProvider(responses)

        # Peek doesn't consume
        assert provider.peek_next_response() == "first"
        assert provider.peek_next_response() == "first"
        assert provider.remaining_count() == 2

        # Get consumes
        assert provider.get_next_response() == "first"
        assert provider.peek_next_response() == "second"
        assert provider.remaining_count() == 1

        # Peek returns None when exhausted
        provider.get_next_response()
        assert provider.peek_next_response() is None

    def test_reset(self) -> None:
        """Test resetting the response queue."""
        responses = ["first", "second"]
        provider = DialogueProvider(responses)

        # Consume all
        provider.get_next_response()
        provider.get_next_response()
        assert provider.has_responses() is False

        # Reset
        provider.reset()
        assert provider.has_responses() is True
        assert provider.remaining_count() == 2
        assert provider.get_next_response() == "first"

    def test_load_from_file(self) -> None:
        """Test loading responses from file."""
        # Create in-memory file
        file_loader = InMemoryFileLoader()
        file_loader.add_file(
            "/test/dialogue.txt",
            """
# This is a comment
response1
  response2

# Another comment
response3
""",
        )

        provider = DialogueProvider("/test/dialogue.txt", file_loader=file_loader)
        assert provider.total_count() == 3
        assert provider.get_next_response() == "response1"
        assert provider.get_next_response() == "response2"
        assert provider.get_next_response() == "response3"

    def test_load_from_nonexistent_file(self) -> None:
        """Test error handling for missing file."""
        file_loader = InMemoryFileLoader()
        # Don't add any file - so it doesn't exist
        with pytest.raises(PluginExecutionError, match="Dialogue file not found"):
            DialogueProvider("/nonexistent/file.txt", file_loader=file_loader)

    def test_load_from_empty_file(self) -> None:
        """Test error handling for empty file."""
        file_loader = InMemoryFileLoader()
        file_loader.add_file("/test/empty.txt", "# Only comments\n\n   \n")

        with pytest.raises(PluginExecutionError, match="No valid responses found"):
            DialogueProvider("/test/empty.txt", file_loader=file_loader)

    def test_parse_dialogue_parameter_file(self) -> None:
        """Test parsing @ prefix for file paths."""
        result = DialogueProvider.parse_dialogue_parameter("@/path/to/file.txt")
        assert result == "/path/to/file.txt"

    def test_parse_dialogue_parameter_json_array(self) -> None:
        """Test parsing JSON array."""
        result = DialogueProvider.parse_dialogue_parameter('["resp1", "resp2"]')
        assert result == ["resp1", "resp2"]

    def test_parse_dialogue_parameter_plain_path(self) -> None:
        """Test parsing plain file path without @."""
        result = DialogueProvider.parse_dialogue_parameter("/path/to/file.txt")
        assert result == "/path/to/file.txt"

    def test_parse_dialogue_parameter_invalid_json(self) -> None:
        """Test error for invalid JSON that's not array."""
        with pytest.raises(PluginExecutionError, match="Expected JSON array"):
            DialogueProvider.parse_dialogue_parameter('{"not": "array"}')

    def test_console_output(self, capsys) -> None:
        """Test console output formatting."""
        console = Console(force_terminal=True)
        provider = DialogueProvider(["test response"], console=console)

        response = provider.get_next_response()
        assert response == "test response"

        # Check that output was printed (simplified check)
        captured = capsys.readouterr()
        assert "test response" in captured.out

    def test_numeric_responses(self) -> None:
        """Test handling of numeric values in list."""
        responses = ["1", "two", "3.14", "True"]
        provider = DialogueProvider(responses)

        assert provider.get_next_response() == "1"
        assert provider.get_next_response() == "two"
        assert provider.get_next_response() == "3.14"
        assert provider.get_next_response() == "True"

    def test_multiline_responses_from_file(self) -> None:
        """Test that responses are read line by line from file."""
        file_loader = InMemoryFileLoader()
        file_loader.add_file("/test/multiline.txt", "line1\nline2\nline3")

        provider = DialogueProvider("/test/multiline.txt", file_loader=file_loader)
        assert provider.total_count() == 3
        assert provider.get_next_response() == "line1"
        assert provider.get_next_response() == "line2"
        assert provider.get_next_response() == "line3"

    def test_unicode_handling(self) -> None:
        """Test handling of unicode characters."""
        file_loader = InMemoryFileLoader()
        file_loader.add_file("/test/unicode.txt", "Hello 👋\n世界\n🚀 Rocket")

        provider = DialogueProvider("/test/unicode.txt", file_loader=file_loader)
        assert provider.get_next_response() == "Hello 👋"
        assert provider.get_next_response() == "世界"
        assert provider.get_next_response() == "🚀 Rocket"

    def test_invalid_type_error(self) -> None:
        """Test error for invalid response type."""
        with pytest.raises(PluginExecutionError, match="Invalid responses type"):
            DialogueProvider(123)  # type: ignore

    def test_file_read_error(self) -> None:
        """Test handling of file read errors."""

        # Create a custom file loader that raises an exception
        class ErrorFileLoader(InMemoryFileLoader):
            def load_file(self, path: Path) -> str:
                raise ValueError("Simulated read error")

        file_loader = ErrorFileLoader()

        with pytest.raises(PluginExecutionError, match="Failed to read dialogue file"):
            DialogueProvider("/test/bad_file.txt", file_loader=file_loader)

    def test_from_config_direct_mode(self) -> None:
        """Test creating provider from DialogueConfiguration."""
        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses=["resp1", "resp2", "resp3"]
        )

        provider = DialogueProvider.from_config(config)

        assert provider.total_count() == 3
        assert provider.get_next_response() == "resp1"
        assert provider.get_next_response() == "resp2"
        assert provider.get_next_response() == "resp3"

    def test_from_config_with_file_loader(self) -> None:
        """Test from_config with custom file loader."""
        file_loader = InMemoryFileLoader()
        file_loader.add_file("/test/responses.txt", "line1\nline2")

        config = DialogueConfiguration(
            mode=DialogueMode.DIRECT, responses="/test/responses.txt"
        )

        provider = DialogueProvider.from_config(config, file_loader=file_loader)

        assert provider.total_count() == 2
        assert provider.get_next_response() == "line1"
        assert provider.get_next_response() == "line2"

    def test_from_config_invalid_mode(self) -> None:
        """Test from_config rejects non-DIRECT mode."""
        config = DialogueConfiguration(
            mode=DialogueMode.LLM,
            model="gpt-4",
            system_prompt="Test prompt",
        )

        with pytest.raises(
            ValueError, match="DialogueProvider only supports DIRECT mode"
        ):
            DialogueProvider.from_config(config)

    def test_from_config_missing_responses(self) -> None:
        """Test from_config validates responses parameter."""
        # Create a config manually to bypass validation
        config = DialogueConfiguration.__new__(DialogueConfiguration)
        object.__setattr__(config, "mode", DialogueMode.DIRECT)
        object.__setattr__(config, "responses", None)
        object.__setattr__(config, "context", {})

        with pytest.raises(
            ValueError, match="Configuration missing required 'responses'"
        ):
            DialogueProvider.from_config(config)
