"""File loading abstraction for dependency injection."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Protocol


class FileLoaderProtocol(Protocol):
    """Protocol for file loading operations."""

    def load_file(self, path: Path) -> str:
        """Load file contents from the given path.

        Args:
            path: Path to the file

        Returns:
            File contents as string

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file cannot be read
        """
        ...

    def file_exists(self, path: Path) -> bool:
        """Check if file exists.

        Args:
            path: Path to check

        Returns:
            True if file exists
        """
        ...


class FileLoader(ABC):
    """Abstract base class for file loading."""

    @abstractmethod
    def load_file(self, path: Path) -> str:
        """Load file contents."""

    @abstractmethod
    def file_exists(self, path: Path) -> bool:
        """Check if file exists."""


class DefaultFileLoader(FileLoader):
    """Default file system implementation."""

    def load_file(self, path: Path) -> str:
        """Load file from filesystem."""
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        try:
            with path.open("r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            raise ValueError(f"Failed to read file {path}: {e}") from e

    def file_exists(self, path: Path) -> bool:
        """Check if file exists on filesystem."""
        return path.exists()


class InMemoryFileLoader(FileLoader):
    """In-memory file loader for testing."""

    def __init__(self) -> None:
        """Initialize with empty file store."""
        self._files: dict[str, str] = {}

    def add_file(self, path: str, content: str) -> None:
        """Add a file to the in-memory store.

        Args:
            path: File path (as string)
            content: File content
        """
        self._files[path] = content

    def load_file(self, path: Path) -> str:
        """Load file from memory."""
        path_str = str(path)
        if path_str not in self._files:
            raise FileNotFoundError(f"File not found: {path}")
        return self._files[path_str]

    def file_exists(self, path: Path) -> bool:
        """Check if file exists in memory."""
        return str(path) in self._files
