"""Tests for ExecutionContext with configuration objects."""

from unittest.mock import MagicMock

import pytest

from src.core.dependency_container import DependencyContainer
from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.execution_context import create_execution_context
from src.core.pipeline_config import (
    ExecutionConfiguration,
    PipelineConfiguration,
    StepConfiguration,
)


@pytest.fixture()
def mock_container() -> DependencyContainer:
    """Create a mock dependency container."""
    container = MagicMock(spec=DependencyContainer)
    container.get_artifact_manager = MagicMock()
    container.get_type_registry = MagicMock()
    container.get_checkpoint_manager = MagicMock()
    return container


class TestExecutionContextConfiguration:
    """Test ExecutionContext with configuration objects."""

    def test_context_with_pipeline_config(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test creating context with pipeline configuration."""
        pipeline_config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test Pipeline",
            task_id="task-456",
            parameters={"key1": "value1", "key2": "value2"},
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_configuration=pipeline_config,
        )

        assert context.pipeline_configuration == pipeline_config
        assert context.get_pipeline_config() == pipeline_config

    def test_context_with_execution_config(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test creating context with execution configuration."""
        exec_config = ExecutionConfiguration(
            max_concurrent_steps=20,
            step_timeout_default=600,
            log_level="DEBUG",
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            execution_config=exec_config,
        )

        assert context.execution_config == exec_config
        assert context.get_execution_config() == exec_config

    def test_context_default_execution_config(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test context gets default execution config if not provided."""
        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
        )

        assert context.execution_config is not None
        assert isinstance(context.execution_config, ExecutionConfiguration)
        assert context.execution_config.max_concurrent_steps == 10  # Default value

    def test_get_config_parameter(self, mock_container: DependencyContainer) -> None:
        """Test getting parameters from pipeline configuration."""
        pipeline_config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            parameters={"param1": "value1", "param2": 42},
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_configuration=pipeline_config,
        )

        # Get existing parameter
        assert context.get_config_parameter("param1") == "value1"
        assert context.get_config_parameter("param2") == 42

        # Get with default
        assert context.get_config_parameter("missing", "default") == "default"

    def test_set_config_parameter(self, mock_container: DependencyContainer) -> None:
        """Test setting parameters in pipeline configuration."""
        pipeline_config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_configuration=pipeline_config,
        )

        # Set parameter
        context.set_config_parameter("new_param", "new_value")
        assert context.get_config_parameter("new_param") == "new_value"

        # Verify it's in the pipeline config
        assert pipeline_config.get_parameter("new_param") == "new_value"

    def test_config_parameter_fallback_to_legacy(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test parameter access falls back to legacy pipeline_config dict."""
        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_config={"legacy_param": "legacy_value"},
        )

        # Should find parameter in legacy dict
        assert context.get_config_parameter("legacy_param") == "legacy_value"
        assert context.get_config_parameter("missing", "default") == "default"

    def test_config_parameter_fallback_to_context(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test parameter access falls back to context dict access."""
        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
        )

        # Set a value directly in context
        context["context_param"] = "context_value"

        # Should find it via config parameter getter
        assert context.get_config_parameter("context_param") == "context_value"

    def test_set_config_parameter_without_pipeline_config(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test setting parameter without pipeline configuration falls back to context."""
        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
        )

        # Set parameter should fall back to context dict
        context.set_config_parameter("fallback_param", "fallback_value")

        # Should be accessible via context dict
        assert context["fallback_param"] == "fallback_value"

    def test_pipeline_config_with_dialogue(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test pipeline config with dialogue configuration."""
        dialogue_config = DialogueConfiguration(
            mode=DialogueMode.DIRECT,
            responses=["Yes", "No"],
        )

        pipeline_config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            dialogue_config=dialogue_config,
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_configuration=pipeline_config,
        )

        assert context.pipeline_configuration is not None
        assert context.pipeline_configuration.dialogue_config is not None
        assert (
            context.pipeline_configuration.dialogue_config.mode == DialogueMode.DIRECT
        )
        assert context.pipeline_configuration.dialogue_config.responses == ["Yes", "No"]

    def test_pipeline_config_with_steps(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test pipeline config with step configurations."""
        steps = [
            StepConfiguration(name="fetch", plugin="fetcher"),
            StepConfiguration(
                name="process", plugin="processor", dependencies=["fetch"]
            ),
        ]

        pipeline_config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            steps=steps,
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_configuration=pipeline_config,
        )

        assert context.pipeline_configuration is not None
        assert len(context.pipeline_configuration.steps) == 2
        assert context.pipeline_configuration.steps[0].name == "fetch"
        assert context.pipeline_configuration.steps[1].dependencies == ["fetch"]

    def test_backward_compatibility(self, mock_container: DependencyContainer) -> None:
        """Test backward compatibility with existing code."""
        # Create context the old way
        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_config={"old_style": "config"},
            some_extra="value",
        )

        # Old style access should still work
        assert context.pipeline_config == {"old_style": "config"}
        assert context.extras["some_extra"] == "value"

        # New style access returns None when no pipeline configuration
        assert context.get_pipeline_config() is None

    def test_mixed_old_and_new_config(
        self, mock_container: DependencyContainer
    ) -> None:
        """Test having both old and new style configurations."""
        pipeline_config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            parameters={"new_param": "new_value"},
        )

        context = create_execution_context(
            task_id="task-456",
            container=mock_container,
            pipeline_configuration=pipeline_config,
            pipeline_config={"old_param": "old_value"},  # Legacy
        )

        # Both should be accessible
        assert context.pipeline_configuration is not None
        assert context.pipeline_config == {"old_param": "old_value"}

        # Config parameter should prefer new configuration
        assert context.get_config_parameter("new_param") == "new_value"

        # But still fall back to legacy if not in new config
        assert context.get_config_parameter("old_param") == "old_value"
