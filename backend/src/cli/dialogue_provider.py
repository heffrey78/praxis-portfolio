"""Dialogue provider for automated agent pipeline testing."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from rich.console import Console

from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.errors import PluginExecutionError
from src.core.file_loader import DefaultFileLoader, FileLoaderProtocol


class DialogueProvider:
    """Provides pre-scripted dialogue responses for automated agent testing.

    Manages a FIFO queue of responses that can be consumed during agent
    interactions, eliminating the need for manual input during testing.
    """

    def __init__(
        self,
        responses: Union[str, List[str]],
        console: Optional[Console] = None,
        file_loader: Optional[FileLoaderProtocol] = None,
    ) -> None:
        """Initialize dialogue provider with responses.

        Args:
            responses: Either a file path or list of response strings
            console: Optional Rich console for output formatting
            file_loader: Optional file loader (defaults to DefaultFileLoader)
        """
        self.console = console or Console()
        self._responses: List[str] = []
        self._current_index: int = 0
        self._file_loader = file_loader or DefaultFileLoader()
        self._load_responses(responses)

    def _load_responses(self, responses: Union[str, List[str]]) -> None:
        """Load responses from file or list.

        Args:
            responses: File path string or list of responses

        Raises:
            PluginExecutionError: If file cannot be read or responses are invalid
        """
        if isinstance(responses, str):
            # Handle file path
            try:
                path = Path(responses)

                # Load file contents using abstraction
                content = self._file_loader.load_file(path)
                lines = content.splitlines()

                # Process lines: strip whitespace, skip empty and comments
                self._responses = [
                    line.strip()
                    for line in lines
                    if line.strip() and not line.strip().startswith("#")
                ]

                if not self._responses:
                    raise PluginExecutionError(
                        f"No valid responses found in file: {responses}"
                    )

            except FileNotFoundError:
                raise PluginExecutionError(
                    f"Dialogue file not found: {responses}"
                ) from None
            except Exception as e:
                raise PluginExecutionError(f"Failed to read dialogue file: {e}") from e

        elif isinstance(responses, list):  # pyright: ignore[reportUnnecessaryIsInstance]
            # Handle list of responses
            self._responses = [str(r).strip() for r in responses if str(r).strip()]
            if not self._responses:
                raise PluginExecutionError("No valid responses provided in list")

        else:
            raise PluginExecutionError(
                f"Invalid responses type: {type(responses).__name__}. "
                "Expected file path string or list of strings."
            )

    def get_next_response(self) -> str:
        """Get the next response from the queue.

        Returns:
            The next response string

        Raises:
            PluginExecutionError: If no more responses available
        """
        if not self.has_responses():
            raise PluginExecutionError(
                "Dialogue responses exhausted. No more automated responses available."
            )

        response = self._responses[self._current_index]
        self._current_index += 1

        # Display the response as if it was typed by user
        if self.console:
            self.console.print(f"[cyan]> {response}[/cyan]")

        return response

    def has_responses(self) -> bool:
        """Check if more responses are available.

        Returns:
            True if responses remain, False otherwise
        """
        return self._current_index < len(self._responses)

    def peek_next_response(self) -> Optional[str]:
        """Peek at the next response without consuming it.

        Returns:
            The next response or None if exhausted
        """
        if self.has_responses():
            return self._responses[self._current_index]
        return None

    def reset(self) -> None:
        """Reset the response queue to the beginning."""
        self._current_index = 0

    def remaining_count(self) -> int:
        """Get count of remaining responses.

        Returns:
            Number of responses left in queue
        """
        return max(0, len(self._responses) - self._current_index)

    def total_count(self) -> int:
        """Get total count of responses.

        Returns:
            Total number of responses loaded
        """
        return len(self._responses)

    def update_conversation(self, message: Dict[str, str]) -> None:
        """Update conversation history (optional method for compatibility).

        Args:
            message: Conversation message with role and content

        Note:
            This is a no-op for the basic DialogueProvider.
            LLMDialogueProvider overrides this to track conversation.
        """
        # This is a no-op for the basic DialogueProvider

    @classmethod
    def from_config(
        cls,
        config: DialogueConfiguration,
        console: Optional[Console] = None,
        file_loader: Optional[FileLoaderProtocol] = None,
    ) -> "DialogueProvider":
        """Create dialogue provider from configuration.

        Args:
            config: Dialogue configuration
            console: Optional Rich console
            file_loader: Optional file loader

        Returns:
            Configured dialogue provider

        Raises:
            ValueError: If configuration is invalid for direct mode
        """
        if config.mode != DialogueMode.DIRECT:
            raise ValueError(
                f"DialogueProvider only supports DIRECT mode, got {config.mode}"
            )

        if config.responses is None:
            raise ValueError("Configuration missing required 'responses' parameter")

        return cls(responses=config.responses, console=console, file_loader=file_loader)

    @staticmethod
    def parse_dialogue_parameter(value: str) -> Union[str, List[str]]:
        """Parse dialogue parameter value.

        Handles both file paths (with @ prefix) and inline JSON arrays.

        Args:
            value: Parameter value to parse

        Returns:
            File path string or list of responses

        Raises:
            PluginExecutionError: If value cannot be parsed
        """
        if value.startswith("@"):
            # File path syntax
            return value[1:]

        # Try to parse as JSON array
        try:
            parsed: Any = json.loads(value)
            if isinstance(parsed, list):
                return parsed  # pyright: ignore[reportUnknownVariableType]
            raise PluginExecutionError(
                f"Invalid dialogue format. Expected JSON array, got: {type(parsed).__name__}"
            )
        except json.JSONDecodeError:
            # Assume it's a file path without @ prefix
            return value
