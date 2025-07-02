import sys
from pathlib import Path

import pytest
from pydantic import BaseModel, Field

# Add the project root to the path so we can import modules
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.type_registry import TypeRegistry, create_type_registry


class SampleInput(BaseModel):
    test_field: str = Field(..., description="Test field")

    # Pydantic v2 style configuration
    model_config = {
        "json_schema_extra": {
            "semantic_type": "test_type",
            "compatible_with": ["compatible_field"],
        }
    }


def test_type_registry_compatible_fields():
    # Create registry
    registry = TypeRegistry()

    # Register semantic types
    registry.register_model_class(SampleInput)

    # Test compatibility
    assert registry.are_compatible("test_field", "compatible_field")
    assert registry.are_compatible("compatible_field", "test_field")

    # Test compatible fields
    compatible = registry.get_compatible_fields("test_field")
    assert "compatible_field" in compatible
    assert "test_field" in compatible


def test_context_field_resolution(tmp_path):
    # Create isolated registry for this test
    registry = create_type_registry()

    # Create context with isolated registry
    artifact_manager = ArtifactManager(tmp_path)
    context = PipelineContext("test_task", artifact_manager, type_registry=registry)

    # Add data
    context["transcript"] = "This is a test transcript"

    # Test exact match
    assert "transcript" in context
    assert context["transcript"] == "This is a test transcript"

    # Test compatible match
    assert "text" in context
    assert context["text"] == "This is a test transcript"

    # Test non-existent field
    assert "non_existent" not in context
    with pytest.raises(KeyError):
        context["non_existent"]


def test_built_in_type_compatibility(tmp_path):
    # Create registry with built-in types registered
    registry = create_type_registry()

    # Create context with isolated registry
    artifact_manager = ArtifactManager(tmp_path)
    context = PipelineContext("test_task", artifact_manager, type_registry=registry)

    # Print the compatible fields for debugging
    media_path_compatible = registry.get_compatible_fields("media_path")
    print(f"Compatible fields for media_path: {media_path_compatible}")

    # Add data
    context["media_path"] = "/path/to/file.txt"

    # Test with the correct compatible field from the actual mappings
    # The MediaPath model uses 'path'
    assert "path" in registry.get_compatible_fields("media_path")

    # Test file_path compatibility
    assert "file_path" in registry.get_compatible_fields("media_path")

    # Add text content and test compatibility
    context["text"] = "This is some text"
    assert "content" in context
    assert context["content"] == "This is some text"
    assert "transcript" in context
    assert context["transcript"] == "This is some text"


if __name__ == "__main__":
    # Run tests directly
    pytest.main(["-xvs", __file__])
