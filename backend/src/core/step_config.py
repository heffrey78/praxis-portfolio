from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Union

@dataclass
class LoopConfig:
    """Configuration for a loop step."""
    body: List["StepConfig"] = field(default_factory=list)  # Steps to execute in loop
    collection: Optional[str] = None  # Name of collection to iterate over in context
    item_name: Optional[str] = None  # Name to use for the current item in context
    index_name: Optional[str] = None  # Name to use for the index in context
    result_name: Optional[str] = None  # Name to store results in parent context
    count: Optional[int] = None  # Fixed number of iterations (alternative to collection)
    delay: Optional[int] = None  # Delay between iterations in milliseconds
    fail_fast: bool = False  # Whether to stop on first failure
    max_iterations: int = 100  # Safety limit for condition-based loops
    condition: Optional[str] = None  # Expression or function name to evaluate
    
    def debug_print(self) -> str:
        """Return a debug string representation of the loop config."""
        body_steps = [step.name for step in self.body] if self.body else []
        return (
            f"LoopConfig(\n"
            f"  condition: {self.condition}\n"
            f"  collection: {self.collection}\n"
            f"  count: {self.count}\n"
            f"  item_name: {self.item_name}\n"
            f"  index_name: {self.index_name}\n"
            f"  result_name: {self.result_name}\n"
            f"  max_iterations: {self.max_iterations}\n"
            f"  body_steps: {body_steps}\n"
            f")"
        )

@dataclass
class ConnectionInput:
    """Definition of an input connection."""
    source_step: str
    source_field: str

@dataclass
class StepConnections:
    """Configuration for step connections."""
    inputs: Dict[str, Union[str, ConnectionInput]] = field(default_factory=dict)
    
    def __post_init__(self):
        # Convert string connections to ConnectionInput objects
        processed_inputs = {}
        for target_field, source in self.inputs.items():
            if isinstance(source, str):
                # Parse ${step.field} format
                if source.startswith("${") and source.endswith("}"):
                    ref = source[2:-1].split(".")
                    if len(ref) == 2:
                        processed_inputs[target_field] = ConnectionInput(
                            source_step=ref[0],
                            source_field=ref[1]
                        )
                    else:
                        raise ValueError(f"Invalid connection format: {source}. Expected format: ${{step_name.field_name}}")
                else:
                    raise ValueError(f"Invalid connection format: {source}. Expected format: ${{step_name.field_name}}")
            else:
                processed_inputs[target_field] = source
        
        self.inputs = processed_inputs

@dataclass
class StepConfig:
    name: str
    plugin: str
    depends_on: List[str] = field(default_factory=list)
    critical: bool = True
    fail_on_error: Optional[bool] = None
    loop_config: Optional[LoopConfig] = None
    config: Dict[str, Any] = field(default_factory=dict)
    connections: Optional[StepConnections] = None

    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []
        if self.fail_on_error is None:
            self.fail_on_error = self.critical
        if self.loop_config is not None and not isinstance(self.loop_config, LoopConfig):
            # Convert dict to LoopConfig if needed
            if isinstance(self.loop_config, dict):
                self.loop_config = LoopConfig(**self.loop_config)
            else:
                raise TypeError("loop_config must be a LoopConfig instance or dict")
        if self.connections is not None and not isinstance(self.connections, StepConnections):
            # Convert dict to StepConnections if needed
            if isinstance(self.connections, dict):
                self.connections = StepConnections(**self.connections)
            else:
                raise TypeError("connections must be a StepConnections instance or dict")
