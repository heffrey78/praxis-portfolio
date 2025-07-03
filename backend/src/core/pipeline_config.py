"""Type-safe configuration objects for pipeline execution.

This module provides structured configuration classes to replace context
dictionaries throughout the pipeline execution stack. These classes provide:
- Type safety with proper validation
- Clear documentation of configuration options
- Default values and inheritance support
- Easier testing and mocking
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

from src.core.dialogue_config import DialogueConfiguration


class ExecutionMode(str, Enum):
    """Pipeline execution modes."""

    NORMAL = "normal"
    DRY_RUN = "dry_run"
    INTERACTIVE = "interactive"
    QUIET = "quiet"
    DEBUG = "debug"


class ResumeStrategy(str, Enum):
    """Strategies for resuming suspended pipelines."""

    CHECKPOINT = "checkpoint"
    SKIP_COMPLETED = "skip_completed"
    RESTART = "restart"
    CONTINUE = "continue"


@dataclass(frozen=True)
class StepConfiguration:
    """Configuration for an individual pipeline step.

    This replaces the step dictionaries in pipeline definitions with
    a typed, validated structure.
    """

    name: str
    plugin: str
    dependencies: List[str] = field(default_factory=list)
    condition: Optional[str] = None
    config: Dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0
    timeout: Optional[int] = None
    skip_on_failure: bool = False
    loop_config: Optional[Dict[str, Any]] = None

    def __post_init__(self) -> None:
        """Validate step configuration."""
        if not self.name:
            raise ValueError("Step name is required")
        if not self.plugin:
            raise ValueError("Plugin name is required")
        if self.retry_count < 0:
            raise ValueError("Retry count must be non-negative")
        if self.timeout is not None and self.timeout <= 0:
            raise ValueError("Timeout must be positive")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for backward compatibility."""
        result: Dict[str, Any] = {
            "name": self.name,
            "plugin": self.plugin,
        }

        if self.dependencies:
            result["dependencies"] = self.dependencies
        if self.condition:
            result["condition"] = self.condition
        if self.config:
            result["config"] = self.config
        if self.retry_count > 0:
            result["retry_count"] = self.retry_count
        if self.timeout:
            result["timeout"] = self.timeout
        if self.skip_on_failure:
            result["skip_on_failure"] = self.skip_on_failure
        if self.loop_config:
            result["loop_config"] = self.loop_config

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StepConfiguration":
        """Create from dictionary for backward compatibility."""
        return cls(
            name=data["name"],
            plugin=data["plugin"],
            dependencies=data.get("dependencies", []),
            condition=data.get("condition"),
            config=data.get("config", {}),
            retry_count=data.get("retry_count", 0),
            timeout=data.get("timeout"),
            skip_on_failure=data.get("skip_on_failure", False),
            loop_config=data.get("loop_config"),
        )


@dataclass
class PipelineConfiguration:
    """Configuration for pipeline execution.

    This replaces the various context dictionaries and parameters
    passed through the pipeline execution stack.
    """

    # Pipeline identity
    pipeline_id: str
    pipeline_name: str
    task_id: str

    # Execution settings
    mode: ExecutionMode = ExecutionMode.NORMAL
    quiet: bool = False

    # Parameters
    parameters: Dict[str, Any] = field(default_factory=dict)
    file_parameters: Set[str] = field(default_factory=set)

    # Steps configuration
    steps: List[StepConfiguration] = field(default_factory=list)
    finally_steps: List[StepConfiguration] = field(default_factory=list)

    # Optional configurations
    dialogue_config: Optional[DialogueConfiguration] = None
    resume_config: Optional["ResumeConfiguration"] = None

    # Runtime paths
    config_file: Optional[Path] = None
    artifacts_dir: Optional[Path] = None

    def __post_init__(self) -> None:
        """Validate pipeline configuration."""
        if not self.pipeline_id:
            raise ValueError("Pipeline ID is required")
        if not self.task_id:
            raise ValueError("Task ID is required")

    def get_parameter(self, key: str, default: Any = None) -> Any:
        """Get parameter value with optional default."""
        return self.parameters.get(key, default)

    def set_parameter(self, key: str, value: Any) -> None:
        """Set parameter value."""
        self.parameters[key] = value

    def has_parameter(self, key: str) -> bool:
        """Check if parameter exists."""
        return key in self.parameters

    def is_file_parameter(self, key: str) -> bool:
        """Check if parameter is marked as file parameter."""
        return key in self.file_parameters

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "pipeline_id": self.pipeline_id,
            "pipeline_name": self.pipeline_name,
            "task_id": self.task_id,
            "mode": self.mode.value,
            "quiet": self.quiet,
            "parameters": self.parameters,
            "file_parameters": list(self.file_parameters),
            "steps": [step.to_dict() for step in self.steps],
            "finally_steps": [step.to_dict() for step in self.finally_steps],
            "dialogue_config": self.dialogue_config.to_dict()
            if self.dialogue_config
            else None,
            "resume_config": self.resume_config.to_dict()
            if self.resume_config
            else None,
            "config_file": str(self.config_file) if self.config_file else None,
            "artifacts_dir": str(self.artifacts_dir) if self.artifacts_dir else None,
        }


@dataclass
class ResumeConfiguration:
    """Configuration for resuming suspended pipelines."""

    checkpoint_id: str
    resume_data: Dict[str, Any] = field(default_factory=dict)
    strategy: ResumeStrategy = ResumeStrategy.CHECKPOINT
    skip_completed_steps: bool = True
    preserve_artifacts: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "checkpoint_id": self.checkpoint_id,
            "resume_data": self.resume_data,
            "strategy": self.strategy.value,
            "skip_completed_steps": self.skip_completed_steps,
            "preserve_artifacts": self.preserve_artifacts,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ResumeConfiguration":
        """Create from dictionary."""
        return cls(
            checkpoint_id=data["checkpoint_id"],
            resume_data=data.get("resume_data", {}),
            strategy=ResumeStrategy(data.get("strategy", "checkpoint")),
            skip_completed_steps=data.get("skip_completed_steps", True),
            preserve_artifacts=data.get("preserve_artifacts", True),
        )


@dataclass
class ExecutionConfiguration:
    """Runtime configuration for pipeline execution.

    This holds execution-specific settings that affect how the
    pipeline runs but aren't part of the pipeline definition.
    """

    # Async settings
    max_concurrent_steps: int = 10
    step_timeout_default: int = 300  # 5 minutes
    use_thread_pool: bool = True
    thread_pool_size: int = 10

    # Error handling
    fail_fast: bool = True
    retry_on_error: bool = True
    max_retries: int = 3
    retry_delay: float = 1.0

    # Logging and monitoring
    log_level: str = "INFO"
    enable_metrics: bool = True
    enable_tracing: bool = False

    # Resource limits
    max_memory_mb: Optional[int] = None
    max_cpu_percent: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "max_concurrent_steps": self.max_concurrent_steps,
            "step_timeout_default": self.step_timeout_default,
            "use_thread_pool": self.use_thread_pool,
            "thread_pool_size": self.thread_pool_size,
            "fail_fast": self.fail_fast,
            "retry_on_error": self.retry_on_error,
            "max_retries": self.max_retries,
            "retry_delay": self.retry_delay,
            "log_level": self.log_level,
            "enable_metrics": self.enable_metrics,
            "enable_tracing": self.enable_tracing,
            "max_memory_mb": self.max_memory_mb,
            "max_cpu_percent": self.max_cpu_percent,
        }


class ConfigurationBuilder:
    """Builder for creating pipeline configurations from various sources."""

    def __init__(self) -> None:
        """Initialize the builder."""
        self._config: Optional[PipelineConfiguration] = None
        self._steps: List[StepConfiguration] = []
        self._finally_steps: List[StepConfiguration] = []

    def from_pipeline_definition(
        self,
        pipeline_def: Any,
        task_id: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> "ConfigurationBuilder":
        """Build from pipeline definition object."""
        self._config = PipelineConfiguration(
            pipeline_id=pipeline_def.id,
            pipeline_name=pipeline_def.name,
            task_id=task_id,
            parameters=parameters or {},
        )

        # Convert steps
        if hasattr(pipeline_def, "steps"):
            self._steps = [
                StepConfiguration.from_dict(step) for step in pipeline_def.steps
            ]

        # Convert finally steps
        if hasattr(pipeline_def, "finally_steps"):
            self._finally_steps = [
                StepConfiguration.from_dict(step) for step in pipeline_def.finally_steps
            ]

        return self

    def with_dialogue(
        self, dialogue_config: Optional[DialogueConfiguration]
    ) -> "ConfigurationBuilder":
        """Add dialogue configuration."""
        if self._config:
            self._config.dialogue_config = dialogue_config
        return self

    def with_resume(
        self, resume_config: Optional[ResumeConfiguration]
    ) -> "ConfigurationBuilder":
        """Add resume configuration."""
        if self._config:
            self._config.resume_config = resume_config
        return self

    def with_mode(self, mode: Union[str, ExecutionMode]) -> "ConfigurationBuilder":
        """Set execution mode."""
        if self._config:
            if isinstance(mode, str):
                mode = ExecutionMode(mode)
            self._config.mode = mode
        return self

    def with_parameters(
        self, parameters: Dict[str, Any], file_parameters: Optional[Set[str]] = None
    ) -> "ConfigurationBuilder":
        """Add parameters."""
        if self._config:
            self._config.parameters.update(parameters)
            if file_parameters:
                self._config.file_parameters.update(file_parameters)
        return self

    def build(self) -> PipelineConfiguration:
        """Build the final configuration."""
        if not self._config:
            raise ValueError("No configuration to build")

        self._config.steps = self._steps
        self._config.finally_steps = self._finally_steps

        return self._config
