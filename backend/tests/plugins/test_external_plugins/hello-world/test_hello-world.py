"""Tests for hello-world plugin."""

import pytest
from unittest.mock import Mock, AsyncMock
from pathlib import Path

from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.test_external_plugins.hello-world.plugin import HelloWorldPlugin
from src.plugins.test_external_plugins.hello-world.models import (
    HelloWorldInput,
    HelloWorldOutput,
    HelloWorldConfig
)


@pytest.fixture
def mock_artifact_manager():
    """Create a mock artifact manager."""
    return Mock(spec=ArtifactManager)


@pytest.fixture
def plugin_config():
    """Create test plugin configuration."""
    return {
        "mode": "test",
        "verbose": True,
        "timeout": 10.0
    }


@pytest.fixture
def plugin(mock_artifact_manager, plugin_config):
    """Create plugin instance for testing."""
    return HelloWorldPlugin(
        artifact_manager=mock_artifact_manager,
        config=plugin_config
    )


@pytest.fixture
def pipeline_context():
    """Create a test pipeline context."""
    context = PipelineContext(
        task_id="test-task-123",
        step_id="test-step",
        artifacts_dir=Path("/tmp/test-artifacts")
    )

    # Add test data
    context["data"] = {"test": "data"}
    context["options"] = {"process": True}
    context["timestamp"] = "2024-01-01T00:00:00Z"

    # Mock save_artifact method
    context.save_artifact = AsyncMock()

    return context


class TestHelloWorldPlugin:
    """Test cases for HelloWorldPlugin."""

    def test_plugin_metadata(self, plugin):
        """Test plugin has correct metadata."""
        assert plugin.NAME == "hello-world"
        assert plugin.VERSION == "0.1.0"
        assert plugin.InputModel == HelloWorldInput
        assert plugin.OutputModel == HelloWorldOutput
        assert plugin.ConfigModel == HelloWorldConfig

    def test_config_loading(self, plugin):
        """Test plugin configuration is loaded correctly."""
        assert plugin.get_config("mode") == "test"
        assert plugin.get_config("verbose") is True
        assert plugin.get_config("timeout") == 10.0
        assert plugin.get_config("nonexistent", "default") == "default"

    @pytest.mark.asyncio
    async def test_successful_run(self, plugin, pipeline_context):
        """Test successful plugin execution."""
        # Run plugin
        output = await plugin.run(pipeline_context)

        # Verify output
        assert isinstance(output, HelloWorldOutput)
        assert output.success is True
        assert output.error_message is None
        assert output.metadata["mode"] == "test"
        assert output.metadata["plugin_version"] == "0.1.0"

        # Verify context updates
        assert "result" in pipeline_context
        assert "hello-world_output" in pipeline_context

        # Verify artifact was saved
        pipeline_context.save_artifact.assert_called_once()

    @pytest.mark.asyncio
    async def test_error_handling(self, plugin, pipeline_context):
        """Test plugin error handling."""
        # Inject an error condition
        pipeline_context["data"] = None  # This might cause an error

        # Run plugin - it should handle the error gracefully
        output = await plugin.run(pipeline_context)

        # Verify error output
        assert isinstance(output, HelloWorldOutput)
        # Note: Current implementation doesn't fail on None data
        # Update test based on actual error conditions

    def test_input_model_validation(self):
        """Test input model validation."""
        # Valid input
        valid_input = HelloWorldInput(
            data={"key": "value"},
            options={"opt1": True}
        )
        assert valid_input.data == {"key": "value"}

        # Test required fields
        with pytest.raises(ValueError):
            HelloWorldInput()  # Missing required 'data' field

    def test_output_model_validation(self):
        """Test output model validation."""
        # Valid output
        output = HelloWorldOutput(
            result={"processed": True},
            metadata={"key": "value"},
            success=True
        )
        assert output.success is True
        assert output.error_message is None

        # Test with error
        error_output = HelloWorldOutput(
            result=None,
            metadata={},
            success=False,
            error_message="Test error"
        )
        assert error_output.success is False
        assert error_output.error_message == "Test error"


# Add more test cases as needed for your specific plugin functionality
