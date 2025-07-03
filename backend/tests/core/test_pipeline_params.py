"""Tests for PipelineParameters."""

import pytest

from src.core.file_loader import InMemoryFileLoader
from src.core.pipeline_params import PipelineParameters


class TestPipelineParameters:
    """Test cases for PipelineParameters."""

    def test_basic_operations(self) -> None:
        """Test basic get/set operations."""
        params = PipelineParameters()

        # Set values
        params.set("key1", "value1")
        params["key2"] = "value2"

        # Get values
        assert params.get("key1") == "value1"
        assert params["key2"] == "value2"
        assert params.get("missing", "default") == "default"

        # Contains check
        assert "key1" in params
        assert "missing" not in params

    def test_dictionary_compatibility(self) -> None:
        """Test dictionary-style operations."""
        params = PipelineParameters(values={"a": 1, "b": 2})

        # Iteration
        keys = list(params.keys())
        assert set(keys) == {"a", "b"}

        # Items
        items = list(params.items())
        assert len(items) == 2
        assert ("a", 1) in items
        assert ("b", 2) in items

        # Update
        params.update({"c": 3, "a": 10})
        assert params["a"] == 10
        assert params["c"] == 3

    def test_file_parameter_tracking(self) -> None:
        """Test tracking which parameters came from files."""
        params = PipelineParameters()

        params["normal"] = "value"
        params["from_file"] = "content"
        params.mark_as_file_parameter("from_file")

        assert not params.is_file_parameter("normal")
        assert params.is_file_parameter("from_file")
        assert params.file_parameters == {"from_file"}

    def test_copy(self) -> None:
        """Test copying parameters."""
        original = PipelineParameters(values={"a": 1, "b": 2})
        original.mark_as_file_parameter("a")

        copy = original.copy()

        # Modify original
        original["c"] = 3
        original.mark_as_file_parameter("b")

        # Copy should be unchanged
        assert "c" not in copy
        assert copy.file_parameters == {"a"}
        assert original.file_parameters == {"a", "b"}

    def test_validate_required(self) -> None:
        """Test validation of required parameters."""
        params = PipelineParameters(
            values={"url": "http://example.com", "name": "test"}
        )

        # All required params present
        assert params.validate_required({"url", "name"}) is None

        # Missing required param
        error = params.validate_required({"url", "name", "missing"})
        assert error == "Missing required parameters: missing"

        # Multiple missing
        error = params.validate_required({"url", "name", "foo", "bar"})
        assert error == "Missing required parameters: bar, foo"

    def test_to_dict(self) -> None:
        """Test conversion to dictionary."""
        params = PipelineParameters(values={"a": 1, "b": [1, 2, 3]})

        result = params.to_dict()

        assert result == {"a": 1, "b": [1, 2, 3]}
        assert result is not params.values  # Should be a copy

    def test_from_dict(self) -> None:
        """Test creation from dictionary."""
        data = {"key": "value", "num": 42}

        params = PipelineParameters.from_dict(data)

        assert params["key"] == "value"
        assert params["num"] == 42
        assert params.values is not data  # Should be a copy

    def test_from_dict_with_file_loader(self) -> None:
        """Test creation from dict with file loader."""
        loader = InMemoryFileLoader()
        params = PipelineParameters.from_dict({"a": 1}, file_loader=loader)

        assert params.file_loader is loader

    def test_from_cli_params(self) -> None:
        """Test creation from CLI parameters."""
        cli_params = {
            "url": "http://example.com",
            "dialogue": "@dialogue.txt",
            "prompt": "@prompts/main.txt",
            "normal": "value",
        }

        params = PipelineParameters.from_cli_params(cli_params)

        # All values should be stored
        assert params["url"] == "http://example.com"
        assert params["dialogue"] == "@dialogue.txt"
        assert params["prompt"] == "@prompts/main.txt"
        assert params["normal"] == "value"

        # File parameters should be marked
        assert params.is_file_parameter("dialogue")
        assert params.is_file_parameter("prompt")
        assert not params.is_file_parameter("url")
        assert not params.is_file_parameter("normal")

    def test_from_cli_params_with_file_loader(self) -> None:
        """Test CLI params creation with custom file loader."""
        loader = InMemoryFileLoader()
        params = PipelineParameters.from_cli_params(
            {"file": "@test.txt"}, file_loader=loader
        )

        assert params.file_loader is loader
        assert params.is_file_parameter("file")

    def test_iter_keys(self) -> None:
        """Test iterating over parameter keys."""
        params = PipelineParameters(values={"a": 1, "b": 2, "c": 3})

        keys = list(params)
        assert set(keys) == {"a", "b", "c"}

    def test_getitem_missing_key(self) -> None:
        """Test accessing missing key raises KeyError."""
        params = PipelineParameters()

        with pytest.raises(KeyError):
            _ = params["missing"]
