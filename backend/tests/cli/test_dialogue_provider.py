"""Tests for DialogueProvider class."""

from pathlib import Path

import pytest
from rich.console import Console

from src.cli.dialogue_provider import DialogueProvider
from src.core.errors import PluginExecutionError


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

    def test_load_from_file(self, tmp_path: Path) -> None:
        """Test loading responses from file."""
        # Create test file
        dialogue_file = tmp_path / "test_dialogue.txt"
        dialogue_file.write_text("""
# This is a comment
response1
  response2

# Another comment
response3
""")

        provider = DialogueProvider(str(dialogue_file))
        assert provider.total_count() == 3
        assert provider.get_next_response() == "response1"
        assert provider.get_next_response() == "response2"
        assert provider.get_next_response() == "response3"

    def test_load_from_nonexistent_file(self) -> None:
        """Test error handling for missing file."""
        with pytest.raises(PluginExecutionError, match="Dialogue file not found"):
            DialogueProvider("/nonexistent/file.txt")

    def test_load_from_empty_file(self, tmp_path: Path) -> None:
        """Test error handling for empty file."""
        empty_file = tmp_path / "empty.txt"
        empty_file.write_text("# Only comments\n\n   \n")

        with pytest.raises(PluginExecutionError, match="No valid responses found"):
            DialogueProvider(str(empty_file))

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

    def test_multiline_responses_from_file(self, tmp_path: Path) -> None:
        """Test that responses are read line by line from file."""
        dialogue_file = tmp_path / "multiline.txt"
        dialogue_file.write_text("line1\nline2\nline3")

        provider = DialogueProvider(str(dialogue_file))
        assert provider.total_count() == 3
        assert provider.get_next_response() == "line1"
        assert provider.get_next_response() == "line2"
        assert provider.get_next_response() == "line3"

    def test_unicode_handling(self, tmp_path: Path) -> None:
        """Test handling of unicode characters."""
        dialogue_file = tmp_path / "unicode.txt"
        dialogue_file.write_text("Hello 👋\n世界\n🚀 Rocket", encoding="utf-8")

        provider = DialogueProvider(str(dialogue_file))
        assert provider.get_next_response() == "Hello 👋"
        assert provider.get_next_response() == "世界"
        assert provider.get_next_response() == "🚀 Rocket"

    def test_invalid_type_error(self) -> None:
        """Test error for invalid response type."""
        with pytest.raises(PluginExecutionError, match="Invalid responses type"):
            DialogueProvider(123)  # type: ignore

    def test_file_read_error(self, tmp_path: Path) -> None:
        """Test handling of file read errors."""
        # Create a directory instead of file
        bad_file = tmp_path / "actually_a_dir"
        bad_file.mkdir()

        with pytest.raises(PluginExecutionError, match="Failed to read dialogue file"):
            DialogueProvider(str(bad_file))
