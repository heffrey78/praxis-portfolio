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


class PipelineError(PraxisError):
    """Base class for errors specifically related to pipeline definition or execution."""


class PipelineDefinitionError(PipelineError):
    """Raised for errors encountered in a pipeline's structural definition (e.g., YAML)."""


class PipelineRuntimeError(PipelineError):
    """Raised for errors that occur during the execution of a pipeline."""
