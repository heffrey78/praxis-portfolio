from typing import Any


class PraxisError(Exception):
    """Base class for all Praxis-specific application errors."""


class PluginError(PraxisError):
    """Base class for errors specifically related to plugin operations or execution."""


class PluginExecutionError(PluginError):
    """Raised when an unrecoverable error occurs during a plugin's `run` method."""


class PluginConfigError(PluginError):
    """Raised when a plugin's configuration is invalid or missing required values."""


class PluginInputError(PluginError):
    """Raised when the input data provided to a plugin is invalid or incomplete."""


class RetryablePluginError(PluginError):
    """Raised when a plugin encounters a transient error that may succeed on retry."""


class PipelineError(PraxisError):
    """Base class for errors specifically related to pipeline definition or execution."""


class PipelineDefinitionError(PipelineError):
    """Raised for errors encountered in a pipeline's structural definition (e.g., YAML)."""


class PipelineRuntimeError(PipelineError):
    """Raised for errors that occur during the execution of a pipeline."""


class PluginSuspendedException(PluginError):
    """Raised by plugins to request suspension of execution."""

    def __init__(
        self,
        message: str,
        suspend_info: dict[str, Any],
        resume_schema: dict[str, Any] | None = None,
    ) -> None:
        """Initialize suspension exception.

        Args:
            message: Human-readable suspension reason
            suspend_info: Data to persist for resume
            resume_schema: Optional schema describing expected resume data
        """
        super().__init__(message)
        self.suspend_info = suspend_info
        self.resume_schema = resume_schema


class PipelineSuspendedException(PipelineError):
    """Raised when entire pipeline suspends execution."""

    def __init__(
        self,
        message: str,
        checkpoint_id: str,
        suspended_steps: list[str],
        suspend_info: dict[str, Any] | None = None,
    ) -> None:
        """Initialize pipeline suspension exception.

        Args:
            message: Human-readable suspension reason
            checkpoint_id: ID of checkpoint for resumption
            suspended_steps: List of step names that were suspended
            suspend_info: Optional suspension info from plugins (e.g., executor details)
        """
        super().__init__(message)
        self.checkpoint_id = checkpoint_id
        self.suspended_steps = suspended_steps
        self.suspend_info = suspend_info or {}
