from dataclasses import dataclass
from typing import List, Optional
from .step_config import StepConfig

@dataclass
class ParamDefinition:
    """Definition of a pipeline parameter.
    
    Attributes:
        name: Name of the parameter
        required: Whether the parameter is required
        description: Description of what the parameter is used for
        type: Type of the parameter (e.g., "string", "integer", "boolean")
    """
    name: str
    required: bool
    description: str
    type: str

@dataclass
class StepConfig:
    """Configuration for a pipeline step."""
    name: str
    plugin: str
    depends_on: List[str] = None
    fail_on_error: bool = True

    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []

@dataclass
class PipelineDefinition:
    """Definition of a pipeline.
    
    Attributes:
        id: Unique identifier for the pipeline
        name: Human-readable name of the pipeline
        description: Description of what the pipeline does
        params: List of parameter definitions
        steps: List of step configurations
    """
    id: str
    name: str
    description: str
    params: List[ParamDefinition]
    steps: List[StepConfig]
