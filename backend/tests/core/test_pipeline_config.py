"""Tests for pipeline configuration objects."""

import pytest

from src.core.dialogue_config import DialogueConfiguration, DialogueMode
from src.core.pipeline_config import (
    ConfigurationBuilder,
    ExecutionConfiguration,
    ExecutionMode,
    PipelineConfiguration,
    ResumeConfiguration,
    ResumeStrategy,
    StepConfiguration,
)


class TestStepConfiguration:
    """Test cases for StepConfiguration."""

    def test_step_config_creation(self) -> None:
        """Test creating a step configuration."""
        config = StepConfiguration(
            name="extract",
            plugin="web_scraper",
            dependencies=["fetch"],
            condition="url is not None",
            config={"timeout": 30},
            retry_count=3,
            timeout=60,
        )

        assert config.name == "extract"
        assert config.plugin == "web_scraper"
        assert config.dependencies == ["fetch"]
        assert config.condition == "url is not None"
        assert config.config["timeout"] == 30
        assert config.retry_count == 3
        assert config.timeout == 60

    def test_step_config_validation(self) -> None:
        """Test step configuration validation."""
        # Missing name
        with pytest.raises(ValueError, match="Step name is required"):
            StepConfiguration(name="", plugin="test")

        # Missing plugin
        with pytest.raises(ValueError, match="Plugin name is required"):
            StepConfiguration(name="test", plugin="")

        # Negative retry count
        with pytest.raises(ValueError, match="Retry count must be non-negative"):
            StepConfiguration(name="test", plugin="test", retry_count=-1)

        # Invalid timeout
        with pytest.raises(ValueError, match="Timeout must be positive"):
            StepConfiguration(name="test", plugin="test", timeout=0)

    def test_step_config_to_dict(self) -> None:
        """Test converting step config to dict."""
        config = StepConfiguration(
            name="process",
            plugin="processor",
            dependencies=["input"],
            config={"mode": "fast"},
        )

        result = config.to_dict()
        assert result == {
            "name": "process",
            "plugin": "processor",
            "dependencies": ["input"],
            "config": {"mode": "fast"},
        }

    def test_step_config_from_dict(self) -> None:
        """Test creating step config from dict."""
        data = {
            "name": "analyze",
            "plugin": "analyzer",
            "dependencies": ["process"],
            "condition": "data.valid == True",
            "config": {"depth": 3},
            "retry_count": 2,
            "timeout": 120,
            "skip_on_failure": True,
            "loop_config": {"max_iterations": 10},
        }

        config = StepConfiguration.from_dict(data)
        assert config.name == "analyze"
        assert config.plugin == "analyzer"
        assert config.dependencies == ["process"]
        assert config.condition == "data.valid == True"
        assert config.config["depth"] == 3
        assert config.retry_count == 2
        assert config.timeout == 120
        assert config.skip_on_failure is True
        assert config.loop_config is not None
        assert config.loop_config["max_iterations"] == 10

    def test_step_config_frozen(self) -> None:
        """Test that step configuration is frozen."""
        config = StepConfiguration(name="test", plugin="test_plugin")

        with pytest.raises(AttributeError):
            config.name = "modified"  # type: ignore[misc]


class TestPipelineConfiguration:
    """Test cases for PipelineConfiguration."""

    def test_pipeline_config_creation(self) -> None:
        """Test creating pipeline configuration."""
        config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test Pipeline",
            task_id="task-456",
            mode=ExecutionMode.INTERACTIVE,
            quiet=True,
        )

        assert config.pipeline_id == "pipe-123"
        assert config.pipeline_name == "Test Pipeline"
        assert config.task_id == "task-456"
        assert config.mode == ExecutionMode.INTERACTIVE
        assert config.quiet is True

    def test_pipeline_config_validation(self) -> None:
        """Test pipeline configuration validation."""
        # Missing pipeline ID
        with pytest.raises(ValueError, match="Pipeline ID is required"):
            PipelineConfiguration(
                pipeline_id="",
                pipeline_name="Test",
                task_id="task-123",
            )

        # Missing task ID
        with pytest.raises(ValueError, match="Task ID is required"):
            PipelineConfiguration(
                pipeline_id="pipe-123",
                pipeline_name="Test",
                task_id="",
            )

    def test_parameter_operations(self) -> None:
        """Test parameter operations."""
        config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            parameters={"key1": "value1"},
        )

        # Get parameter
        assert config.get_parameter("key1") == "value1"
        assert config.get_parameter("missing", "default") == "default"

        # Set parameter
        config.set_parameter("key2", "value2")
        assert config.get_parameter("key2") == "value2"

        # Check parameter existence
        assert config.has_parameter("key1") is True
        assert config.has_parameter("missing") is False

    def test_file_parameters(self) -> None:
        """Test file parameter tracking."""
        config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            file_parameters={"input_file", "config_file"},
        )

        assert config.is_file_parameter("input_file") is True
        assert config.is_file_parameter("regular_param") is False

    def test_pipeline_config_with_steps(self) -> None:
        """Test pipeline config with steps."""
        steps = [
            StepConfiguration(name="fetch", plugin="fetcher"),
            StepConfiguration(
                name="process", plugin="processor", dependencies=["fetch"]
            ),
        ]

        finally_steps = [
            StepConfiguration(name="cleanup", plugin="cleaner"),
        ]

        config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            steps=steps,
            finally_steps=finally_steps,
        )

        assert len(config.steps) == 2
        assert config.steps[0].name == "fetch"
        assert config.steps[1].dependencies == ["fetch"]
        assert len(config.finally_steps) == 1
        assert config.finally_steps[0].name == "cleanup"

    def test_pipeline_config_with_dialogue(self) -> None:
        """Test pipeline config with dialogue configuration."""
        dialogue_config = DialogueConfiguration(
            mode=DialogueMode.DIRECT,
            responses=["Yes", "No", "/exit"],
        )

        config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test",
            task_id="task-456",
            dialogue_config=dialogue_config,
        )

        assert config.dialogue_config is not None
        assert config.dialogue_config.mode == DialogueMode.DIRECT
        assert config.dialogue_config.responses == ["Yes", "No", "/exit"]

    def test_pipeline_config_to_dict(self) -> None:
        """Test converting pipeline config to dict."""
        config = PipelineConfiguration(
            pipeline_id="pipe-123",
            pipeline_name="Test Pipeline",
            task_id="task-456",
            mode=ExecutionMode.DRY_RUN,
            parameters={"param1": "value1"},
            file_parameters={"file1"},
        )

        result = config.to_dict()
        assert result["pipeline_id"] == "pipe-123"
        assert result["pipeline_name"] == "Test Pipeline"
        assert result["task_id"] == "task-456"
        assert result["mode"] == "dry_run"
        assert result["parameters"] == {"param1": "value1"}
        assert result["file_parameters"] == ["file1"]


class TestResumeConfiguration:
    """Test cases for ResumeConfiguration."""

    def test_resume_config_creation(self) -> None:
        """Test creating resume configuration."""
        config = ResumeConfiguration(
            checkpoint_id="checkpoint-789",
            resume_data={"step": "process", "iteration": 5},
            strategy=ResumeStrategy.SKIP_COMPLETED,
        )

        assert config.checkpoint_id == "checkpoint-789"
        assert config.resume_data["step"] == "process"
        assert config.resume_data["iteration"] == 5
        assert config.strategy == ResumeStrategy.SKIP_COMPLETED
        assert config.skip_completed_steps is True
        assert config.preserve_artifacts is True

    def test_resume_config_to_from_dict(self) -> None:
        """Test converting resume config to/from dict."""
        config = ResumeConfiguration(
            checkpoint_id="checkpoint-123",
            resume_data={"key": "value"},
            strategy=ResumeStrategy.CONTINUE,
            skip_completed_steps=False,
            preserve_artifacts=False,
        )

        data = config.to_dict()
        assert data["checkpoint_id"] == "checkpoint-123"
        assert data["resume_data"] == {"key": "value"}
        assert data["strategy"] == "continue"
        assert data["skip_completed_steps"] is False
        assert data["preserve_artifacts"] is False

        # Round trip
        restored = ResumeConfiguration.from_dict(data)
        assert restored.checkpoint_id == config.checkpoint_id
        assert restored.resume_data == config.resume_data
        assert restored.strategy == config.strategy
        assert restored.skip_completed_steps == config.skip_completed_steps
        assert restored.preserve_artifacts == config.preserve_artifacts


class TestExecutionConfiguration:
    """Test cases for ExecutionConfiguration."""

    def test_execution_config_defaults(self) -> None:
        """Test execution config default values."""
        config = ExecutionConfiguration()

        assert config.max_concurrent_steps == 10
        assert config.step_timeout_default == 300
        assert config.use_thread_pool is True
        assert config.thread_pool_size == 10
        assert config.fail_fast is True
        assert config.retry_on_error is True
        assert config.max_retries == 3
        assert config.retry_delay == 1.0
        assert config.log_level == "INFO"
        assert config.enable_metrics is True
        assert config.enable_tracing is False
        assert config.max_memory_mb is None
        assert config.max_cpu_percent is None

    def test_execution_config_custom(self) -> None:
        """Test execution config with custom values."""
        config = ExecutionConfiguration(
            max_concurrent_steps=5,
            step_timeout_default=600,
            fail_fast=False,
            log_level="DEBUG",
            max_memory_mb=2048,
            max_cpu_percent=80.0,
        )

        assert config.max_concurrent_steps == 5
        assert config.step_timeout_default == 600
        assert config.fail_fast is False
        assert config.log_level == "DEBUG"
        assert config.max_memory_mb == 2048
        assert config.max_cpu_percent == 80.0

    def test_execution_config_to_dict(self) -> None:
        """Test converting execution config to dict."""
        config = ExecutionConfiguration(
            max_concurrent_steps=20,
            enable_tracing=True,
        )

        result = config.to_dict()
        assert result["max_concurrent_steps"] == 20
        assert result["enable_tracing"] is True
        assert "step_timeout_default" in result
        assert "retry_delay" in result


class TestConfigurationBuilder:
    """Test cases for ConfigurationBuilder."""

    def test_builder_basic(self) -> None:
        """Test basic builder usage."""
        # Mock pipeline definition
        pipeline_def = type(
            "PipelineDef",
            (),
            {
                "id": "pipe-123",
                "name": "Test Pipeline",
                "steps": [
                    {"name": "step1", "plugin": "plugin1"},
                    {"name": "step2", "plugin": "plugin2", "dependencies": ["step1"]},
                ],
                "finally_steps": [],
            },
        )()

        builder = ConfigurationBuilder()
        config = (
            builder.from_pipeline_definition(pipeline_def, "task-456")
            .with_mode(ExecutionMode.QUIET)
            .with_parameters({"param1": "value1"}, {"param1"})
            .build()
        )

        assert config.pipeline_id == "pipe-123"
        assert config.pipeline_name == "Test Pipeline"
        assert config.task_id == "task-456"
        assert config.mode == ExecutionMode.QUIET
        assert config.parameters == {"param1": "value1"}
        assert config.file_parameters == {"param1"}
        assert len(config.steps) == 2
        assert config.steps[0].name == "step1"
        assert config.steps[1].dependencies == ["step1"]

    def test_builder_with_dialogue(self) -> None:
        """Test builder with dialogue configuration."""
        pipeline_def = type(
            "PipelineDef",
            (),
            {
                "id": "pipe-123",
                "name": "Test",
                "steps": [],
            },
        )()

        dialogue_config = DialogueConfiguration(
            mode=DialogueMode.LLM,
            model="gpt-4",
            system_prompt="You are a helpful assistant.",
        )

        builder = ConfigurationBuilder()
        config = (
            builder.from_pipeline_definition(pipeline_def, "task-456")
            .with_dialogue(dialogue_config)
            .build()
        )

        assert config.dialogue_config is not None
        assert config.dialogue_config.mode == DialogueMode.LLM
        assert config.dialogue_config.model == "gpt-4"

    def test_builder_with_resume(self) -> None:
        """Test builder with resume configuration."""
        pipeline_def = type(
            "PipelineDef",
            (),
            {
                "id": "pipe-123",
                "name": "Test",
                "steps": [],
            },
        )()

        resume_config = ResumeConfiguration(
            checkpoint_id="checkpoint-789",
            strategy=ResumeStrategy.RESTART,
        )

        builder = ConfigurationBuilder()
        config = (
            builder.from_pipeline_definition(pipeline_def, "task-456")
            .with_resume(resume_config)
            .build()
        )

        assert config.resume_config is not None
        assert config.resume_config.checkpoint_id == "checkpoint-789"
        assert config.resume_config.strategy == ResumeStrategy.RESTART

    def test_builder_error_no_config(self) -> None:
        """Test builder error when no config to build."""
        builder = ConfigurationBuilder()

        with pytest.raises(ValueError, match="No configuration to build"):
            builder.build()

    def test_execution_mode_enum(self) -> None:
        """Test ExecutionMode enum values."""
        assert ExecutionMode.NORMAL.value == "normal"
        assert ExecutionMode.DRY_RUN.value == "dry_run"
        assert ExecutionMode.INTERACTIVE.value == "interactive"
        assert ExecutionMode.QUIET.value == "quiet"
        assert ExecutionMode.DEBUG.value == "debug"

    def test_resume_strategy_enum(self) -> None:
        """Test ResumeStrategy enum values."""
        assert ResumeStrategy.CHECKPOINT.value == "checkpoint"
        assert ResumeStrategy.SKIP_COMPLETED.value == "skip_completed"
        assert ResumeStrategy.RESTART.value == "restart"
        assert ResumeStrategy.CONTINUE.value == "continue"
