from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union


@dataclass
class ConditionalDependency:
    """Represents a dependency with an inline condition."""

    step: str
    when: Optional[str] = None  # Condition expression

    def __str__(self) -> str:
        if self.when:
            return f"{self.step} (when: {self.when})"
        return self.step


@dataclass
class LoopConfig:
    """Configuration for a loop step."""

    body: List["StepConfig"] = field(default_factory=list)  # Steps to execute in loop
    collection: Optional[str] = None  # Name of collection to iterate over in context
    item_name: Optional[str] = None  # Name to use for the current item in context
    index_name: Optional[str] = None  # Name to use for the index in context
    result_name: Optional[str] = None  # Name to store results in parent context
    count: Optional[int] = (
        None  # Fixed number of iterations (alternative to collection)
    )
    delay: Optional[int] = None  # Delay between iterations in milliseconds
    fail_fast: bool = False  # Whether to stop on first failure
    max_iterations: int = 100  # Safety limit for condition-based loops
    condition: Optional[str] = None  # Expression or function name to evaluate

    def debug_print(self) -> str:
        """Return a debug string representation of the loop config."""
        body_steps: List[str] = [step.name for step in self.body] if self.body else []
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

    def __post_init__(self) -> None:
        # Convert string connections to ConnectionInput objects
        processed_inputs: Dict[str, ConnectionInput] = {}
        for target_field, source in self.inputs.items():
            if isinstance(source, str):
                # Parse ${step.field} format
                if source.startswith("${") and source.endswith("}"):
                    ref: List[str] = source[2:-1].split(".")
                    if len(ref) == 2:
                        processed_inputs[target_field] = ConnectionInput(
                            source_step=ref[0], source_field=ref[1]
                        )
                    else:
                        raise ValueError(
                            f"Invalid connection format: {source}. Expected format: ${{step_name.field_name}}"
                        )
                else:
                    # Treat as a direct context key lookup
                    processed_inputs[target_field] = ConnectionInput(
                        source_step="__CONTEXT_KEY__",  # Special marker for context lookup
                        source_field=source,
                    )
            elif isinstance(
                source, ConnectionInput
            ):  # Ensure ConnectionInput objects are passed through
                processed_inputs[target_field] = source
            elif isinstance(
                source, dict
            ):  # Handle cases where ConnectionInput might be provided as a dict
                try:
                    processed_inputs[target_field] = ConnectionInput(**source)
                except TypeError as e:
                    raise ValueError(
                        f"Invalid dictionary for ConnectionInput for target_field '{target_field}': {source}. Error: {e}"
                    ) from e
            else:
                # If it's not a string, not a ConnectionInput, and not a dict, it's an invalid type.
                raise ValueError(
                    f"Invalid source type for connection '{target_field}': {type(source)}. Expected str, ConnectionInput, or dict."
                )

        # Replace the inputs with processed ones
        self.inputs.clear()
        self.inputs.update(processed_inputs)  # type: ignore[arg-type]


@dataclass
class StepConfig:
    name: str
    plugin: str
    depends_on: List[Union[str, ConditionalDependency]] = field(default_factory=list)
    critical: bool = True
    fail_on_error: Optional[bool] = None
    loop_config: Optional[LoopConfig] = None
    config: Dict[str, Any] = field(default_factory=dict)
    connections: Optional[StepConnections] = None

    def __post_init__(self) -> None:
        if self.depends_on is None:
            self.depends_on = []

        # Process dependencies to handle ConditionalDependency
        processed_deps: List[Union[str, ConditionalDependency]] = []
        for dep in self.depends_on:
            if isinstance(dep, str):
                # Keep string dependencies as-is for backward compatibility
                processed_deps.append(dep)
            elif isinstance(dep, ConditionalDependency):
                processed_deps.append(dep)
            elif isinstance(dep, dict):
                # Convert dict to ConditionalDependency
                processed_deps.append(ConditionalDependency(**dep))
            else:
                raise ValueError(
                    f"Invalid dependency type: {type(dep)}. Expected str, ConditionalDependency, or dict."
                )
        self.depends_on = processed_deps

        if self.fail_on_error is None:
            self.fail_on_error = self.critical
        if self.loop_config is not None and not isinstance(
            self.loop_config, LoopConfig
        ):
            # Convert dict to LoopConfig if needed
            if isinstance(self.loop_config, dict):
                self.loop_config = LoopConfig(**self.loop_config)
            else:
                raise TypeError("loop_config must be a LoopConfig instance or dict")
        if self.connections is not None and not isinstance(
            self.connections, StepConnections
        ):
            # Convert dict to StepConnections if needed
            if isinstance(self.connections, dict):
                self.connections = StepConnections(**self.connections)
            else:
                raise TypeError(
                    "connections must be a StepConnections instance or dict"
                )
