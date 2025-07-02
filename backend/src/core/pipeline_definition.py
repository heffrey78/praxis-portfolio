from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from src.core.step_config import ConnectionInput, StepConfig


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
            "default": self.default,
        }


# Add to_dict method for StepConfig
def step_config_to_dict(step: StepConfig) -> Dict[str, Any]:
    """Convert StepConfig to dictionary for JSON serialization."""
    result: Dict[str, Any] = {
        "name": step.name,
        "plugin": step.plugin,
        "depends_on": step.depends_on,
        "fail_on_error": step.fail_on_error,
    }

    # Add connections if present
    if step.connections:
        from src.core.step_config import StepConnections

        connections_dict: Dict[str, Dict[str, str]] = {"inputs": {}}
        if isinstance(step.connections, StepConnections):
            for target_field, connection in step.connections.inputs.items():
                if isinstance(connection, ConnectionInput):
                    connections_dict["inputs"][target_field] = (
                        f"${{{connection.source_step}.{connection.source_field}}}"
                    )
                else:
                    # This should not happen after StepConnections __post_init__
                    connections_dict["inputs"][target_field] = str(connection)
            result["connections"] = connections_dict

    # Add other fields if present
    if step.config:
        result["config"] = step.config

    return result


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
            "steps": [step_config_to_dict(s) for s in self.steps],
        }
