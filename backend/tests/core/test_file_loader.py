"""Tests for file loader abstraction."""

from pathlib import Path

import pytest

from src.core.file_loader import DefaultFileLoader, InMemoryFileLoader


class TestDefaultFileLoader:
    """Test the default file system implementation."""

    def test_load_existing_file(self, tmp_path):
        """Test loading an existing file."""
        # Arrange
        test_file = tmp_path / "test.txt"
        test_content = "Hello, World!"
        test_file.write_text(test_content)
        loader = DefaultFileLoader()

        # Act
        content = loader.load_file(test_file)

        # Assert
        assert content == test_content

    def test_load_nonexistent_file(self):
        """Test loading a non-existent file raises FileNotFoundError."""
        # Arrange
        loader = DefaultFileLoader()
        fake_path = Path("/does/not/exist.txt")

        # Act & Assert
        with pytest.raises(FileNotFoundError, match="File not found"):
            loader.load_file(fake_path)

    def test_file_exists(self, tmp_path):
        """Test checking if file exists."""
        # Arrange
        test_file = tmp_path / "exists.txt"
        test_file.write_text("content")
        loader = DefaultFileLoader()

        # Act & Assert
        assert loader.file_exists(test_file) is True
        assert loader.file_exists(Path("/does/not/exist")) is False


class TestInMemoryFileLoader:
    """Test the in-memory file loader implementation."""

    def test_load_added_file(self):
        """Test loading a file that was added to memory."""
        # Arrange
        loader = InMemoryFileLoader()
        loader.add_file("/test/file.txt", "Test content")

        # Act
        content = loader.load_file(Path("/test/file.txt"))

        # Assert
        assert content == "Test content"

    def test_load_nonexistent_file(self):
        """Test loading a non-existent file raises FileNotFoundError."""
        # Arrange
        loader = InMemoryFileLoader()

        # Act & Assert
        with pytest.raises(FileNotFoundError, match="File not found"):
            loader.load_file(Path("/not/added.txt"))

    def test_file_exists(self):
        """Test checking if file exists in memory."""
        # Arrange
        loader = InMemoryFileLoader()
        loader.add_file("/exists.txt", "content")

        # Act & Assert
        assert loader.file_exists(Path("/exists.txt")) is True
        assert loader.file_exists(Path("/not/exists.txt")) is False

    def test_multiple_files(self):
        """Test managing multiple files in memory."""
        # Arrange
        loader = InMemoryFileLoader()
        files = {
            "/file1.txt": "Content 1",
            "/dir/file2.txt": "Content 2",
            "/another/dir/file3.json": '{"key": "value"}',
        }

        for path, content in files.items():
            loader.add_file(path, content)

        # Act & Assert
        for path, expected_content in files.items():
            assert loader.load_file(Path(path)) == expected_content
            assert loader.file_exists(Path(path)) is True
