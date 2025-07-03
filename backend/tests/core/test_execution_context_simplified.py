"""Simplified tests for ExecutionContext using new test fixtures.

This demonstrates how configuration objects and test builders reduce
boilerplate and make tests more readable.
"""

import pytest

from src.core.dialogue_config import DialogueMode
from src.core.pipeline_config import ExecutionMode
from tests.fixtures import (
    MockFactory,
    PipelineBuilder,
    StepBuilder,
    TestDataFactory,
    interactive_pipeline,
    simple_pipeline,
)


class TestExecutionContextSimplified:
    """Simplified tests for ExecutionContext using builders."""

    @pytest.fixture()
    def container(self):
        """Create mock container with all dependencies."""
        return MockFactory.container()

    def test_context_with_pipeline_config(self, container):
        """Test context creation with pipeline configuration - simplified."""
        # Use builder for clear, readable configuration
        pipeline_config = (
            PipelineBuilder("test-pipe", "Test Pipeline", "task-123")
            .with_parameters(param1="value1", param2=42)
            .with_mode(ExecutionMode.QUIET)
            .build()
        )

        # Create context with configuration
        context = TestDataFactory.execution_context(
            task_id="task-123",
            container=container,
            pipeline_configuration=pipeline_config,
        )

        # Verify configuration is accessible
        assert context.pipeline_configuration == pipeline_config
        assert context.get_config_parameter("param1") == "value1"
        assert context.get_config_parameter("param2") == 42
        assert context.pipeline_configuration.mode == ExecutionMode.QUIET

    def test_parameter_operations(self, container):
        """Test parameter get/set operations - simplified."""
        # Create context with initial parameters
        pipeline_config = (
            PipelineBuilder().with_parameters(initial_param="initial_value").build()
        )

        context = TestDataFactory.execution_context(
            container=container,
            pipeline_configuration=pipeline_config,
        )

        # Test parameter operations
        assert context.get_config_parameter("initial_param") == "initial_value"

        # Set new parameter
        context.set_config_parameter("new_param", "new_value")
        assert context.get_config_parameter("new_param") == "new_value"

        # Test with default
        assert context.get_config_parameter("missing", "default") == "default"

    def test_dialogue_configuration(self, container):
        """Test context with dialogue configuration - simplified."""
        # Use interactive pipeline helper
        pipeline_config = interactive_pipeline()

        context = TestDataFactory.execution_context(
            container=container,
            pipeline_configuration=pipeline_config,
        )

        # Verify dialogue config
        assert context.pipeline_configuration is not None
        assert context.pipeline_configuration.dialogue_config is not None
        assert (
            context.pipeline_configuration.dialogue_config.mode == DialogueMode.DIRECT
        )

    def test_complex_pipeline_setup(self, container):
        """Test complex pipeline configuration - simplified."""
        # Build complex pipeline with multiple steps and conditions
        pipeline_config = (
            PipelineBuilder("complex-pipe", "Complex Pipeline")
            .with_mode(ExecutionMode.DEBUG)
            .with_parameters(
                api_key="secret",
                timeout=30,
                retry_count=3,
            )
            .with_file_parameters("input_file", "config_file")
            .with_steps(
                StepBuilder("validate", "validator").with_config(strict=True).build(),
                StepBuilder("fetch", "fetcher")
                .with_dependencies("validate")
                .with_retry(3)
                .with_timeout(60)
                .build(),
                StepBuilder("process", "processor")
                .with_dependencies("fetch")
                .with_condition("fetch.status == 'success'")
                .build(),
                StepBuilder("aggregate", "aggregator")
                .with_dependencies("process")
                .with_loop(max_iterations=5)
                .build(),
            )
            .build()
        )

        context = TestDataFactory.execution_context(
            container=container,
            pipeline_configuration=pipeline_config,
        )

        # Verify complex configuration
        assert len(context.pipeline_configuration.steps) == 4
        assert context.pipeline_configuration.is_file_parameter("input_file")
        assert context.get_config_parameter("retry_count") == 3

        # Verify step configurations
        fetch_step = context.pipeline_configuration.steps[1]
        assert fetch_step.name == "fetch"
        assert fetch_step.retry_count == 3
        assert fetch_step.timeout == 60

    def test_execution_config_usage(self, container):
        """Test execution configuration - simplified."""
        # Create custom execution configuration
        from src.core.pipeline_config import ExecutionConfiguration

        exec_config = ExecutionConfiguration(
            max_concurrent_steps=20,
            step_timeout_default=600,
            fail_fast=False,
            log_level="DEBUG",
            enable_tracing=True,
        )

        context = TestDataFactory.execution_context(
            container=container,
            execution_config=exec_config,
        )

        # Verify execution config
        assert context.execution_config.max_concurrent_steps == 20
        assert context.execution_config.log_level == "DEBUG"
        assert context.execution_config.enable_tracing is True

    def test_spawn_child_context(self, container):
        """Test spawning child contexts - simplified."""
        # Create parent context with configuration
        parent_config = (
            PipelineBuilder().with_parameters(parent_param="parent_value").build()
        )

        parent_context = TestDataFactory.execution_context(
            container=container,
            pipeline_configuration=parent_config,
            session_id="parent-session",
        )

        # Spawn child with overrides
        child_context = parent_context.spawn_child(
            loop_iteration=1,
            step_name="child_step",
            session_id="child-session",
        )

        # Verify inheritance and overrides
        assert child_context.get_config_parameter("parent_param") == "parent_value"
        assert child_context.loop_iteration == 1
        assert child_context.step_name == "child_step"
        assert child_context.session_id == "child-session"

    def test_backward_compatibility(self, container):
        """Test backward compatibility with dict-based config."""
        # Create context with legacy dict config
        context = TestDataFactory.execution_context(
            container=container,
            pipeline_config={"old_param": "old_value"},  # Legacy dict
            extra_field="extra_value",
        )

        # Verify legacy access still works
        assert context.pipeline_config == {"old_param": "old_value"}
        assert context.get_config_parameter("old_param") == "old_value"
        assert context.extras["extra_field"] == "extra_value"

    def test_mixed_configuration_scenario(self, container):
        """Test mixing new and old configuration styles."""
        # New style configuration
        new_config = PipelineBuilder().with_parameters(new_param="new_value").build()

        # Create context with both styles
        context = TestDataFactory.execution_context(
            container=container,
            pipeline_configuration=new_config,  # New style
            pipeline_config={"old_param": "old_value"},  # Legacy style
        )

        # Verify both are accessible with proper precedence
        assert (
            context.get_config_parameter("new_param") == "new_value"
        )  # From new config
        assert context.get_config_parameter("old_param") == "old_value"  # From legacy

    def test_resume_configuration(self, container):
        """Test context with resume configuration."""
        from src.core.pipeline_config import ResumeStrategy

        # Create pipeline with resume config
        pipeline_config = (
            PipelineBuilder()
            .with_resume(
                checkpoint_id="checkpoint-789",
                strategy=ResumeStrategy.SKIP_COMPLETED,
            )
            .build()
        )

        context = TestDataFactory.execution_context(
            container=container,
            pipeline_config=pipeline_config,
            is_resume=True,
            checkpoint_id="checkpoint-789",
        )

        # Verify resume configuration
        assert context.is_resume is True
        assert context.checkpoint_id == "checkpoint-789"
        assert pipeline_config.resume_config is not None
        assert pipeline_config.resume_config.strategy == ResumeStrategy.SKIP_COMPLETED


class TestQuickScenarios:
    """Quick test scenarios using convenience functions."""

    def test_simple_pipeline_scenario(self):
        """Test using simple_pipeline convenience function."""
        # One-liner pipeline creation
        pipeline = simple_pipeline()

        assert len(pipeline.steps) == 2
        assert pipeline.steps[0].name == "fetch"
        assert pipeline.steps[1].dependencies == ["fetch"]

    def test_interactive_pipeline_scenario(self):
        """Test using interactive_pipeline convenience function."""
        # One-liner interactive pipeline
        pipeline = interactive_pipeline()

        assert pipeline.mode == ExecutionMode.INTERACTIVE
        assert pipeline.dialogue_config is not None
        assert pipeline.dialogue_config.mode == DialogueMode.DIRECT
