from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from .step_config import StepConfig

@dataclass
class ParamDefinition:
    """Definition of a pipeline parameter.
    
    Attributes:
        name: Name of the parameter
        required: Whether the parameter is required
        description: Description of what the parameter is used for
        type: Type of the parameter (e.g., "string", "integer", "boolean")
        default: Default value for the parameter
    """
    name: str
    required: bool
    description: str
    type: str
    default: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "name": self.name,
            "required": self.required,
            "description": self.description,
            "type": self.type,
            "default": self.default
        }

@dataclass
class StepConfig:
    """Configuration for a pipeline step."""
    name: str
    plugin: str
    depends_on: List[str] = field(default_factory=list)
    fail_on_error: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "name": self.name,
            "plugin": self.plugin,
            "depends_on": self.depends_on,
            "fail_on_error": self.fail_on_error
        }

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

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "params": [p.to_dict() for p in self.params],
            "steps": [s.to_dict() for s in self.steps]
        }
