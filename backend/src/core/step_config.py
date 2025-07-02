from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union, cast

from typing_extensions import override


@dataclass
class ConditionalDependency:
    """Represents a dependency with an inline condition."""

    step: str
    when: Optional[str] = None  # Condition expression

    @override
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

    def to_dict(self) -> Dict[str, Any]:
        """Convert LoopConfig to dictionary for serialization."""
        return {
            "body": [
                {
                    "name": step.name,
                    "plugin": step.plugin,
                    "depends_on": step.depends_on,
                    "config": step.config,
                    "connections": step.connections,
                    "loop_config": step.loop_config,
                    "fail_on_error": step.fail_on_error,
                }
                for step in self.body
            ]
            if self.body
            else [],
            "collection": self.collection,
            "item_name": self.item_name,
            "index_name": self.index_name,
            "result_name": self.result_name,
            "count": self.count,
            "delay": self.delay,
            "fail_fast": self.fail_fast,
            "max_iterations": self.max_iterations,
            "condition": self.condition,
        }


@dataclass
class ConnectionInput:
    """Definition of an input connection."""

    source_step: str
    source_field: str


@dataclass
class StepConnections:
    """Configuration for step connections."""

    inputs: Dict[str, Union[str, ConnectionInput, Dict[str, Any]]] = field(
        default_factory=dict
    )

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
            elif isinstance(source, ConnectionInput):
                # ConnectionInput objects are passed through directly
                processed_inputs[target_field] = source
            else:
                # Must be a dict at this point based on the type annotation
                # Handle cases where ConnectionInput might be provided as a dict
                try:
                    # Extract and validate the required fields
                    source_step = source.get("source_step", "")
                    source_field = source.get("source_field", "")
                    if not isinstance(source_step, str) or not isinstance(
                        source_field, str
                    ):
                        raise ValueError("source_step and source_field must be strings")
                    processed_inputs[target_field] = ConnectionInput(
                        source_step=source_step, source_field=source_field
                    )
                except TypeError as e:
                    raise ValueError(
                        f"Invalid dictionary for ConnectionInput for target_field '{target_field}': {source}. Error: {e}"
                    ) from e

        # Replace the inputs with processed ones
        self.inputs = cast(
            Dict[str, Union[str, ConnectionInput, Dict[str, Any]]], processed_inputs
        )


@dataclass
class StepConfig:
    name: str
    plugin: str
    depends_on: List[Union[str, ConditionalDependency, Dict[str, Any]]] = field(
        default_factory=list
    )
    critical: bool = True
    fail_on_error: Optional[bool] = None
    is_finally: bool = False
    loop_config: Optional[Union[LoopConfig, Dict[str, Any]]] = None
    config: Dict[str, Any] = field(default_factory=dict)
    connections: Optional[Union[StepConnections, Dict[str, Any]]] = None

    def __post_init__(self) -> None:
        # Process dependencies - no need to check for None with field(default_factory=list)

        # Process dependencies to handle ConditionalDependency
        processed_deps: List[Union[str, ConditionalDependency]] = []
        for dep in self.depends_on:
            if isinstance(dep, str):
                # Keep string dependencies as-is for backward compatibility
                processed_deps.append(dep)
            elif isinstance(dep, ConditionalDependency):
                # ConditionalDependency objects are passed through directly
                processed_deps.append(dep)
            else:
                # Must be a dict at this point based on the type annotation
                # Convert dict to ConditionalDependency
                # Extract and validate the required fields
                step = dep.get("step", "")
                when = dep.get("when")
                if not isinstance(step, str):
                    raise ValueError(f"step must be a string, got {type(step)}")
                if when is not None and not isinstance(when, str):
                    raise ValueError(f"when must be a string or None, got {type(when)}")
                processed_deps.append(ConditionalDependency(step=step, when=when))
        self.depends_on = cast(
            List[Union[str, ConditionalDependency, Dict[str, Any]]], processed_deps
        )

        if self.fail_on_error is None:
            # Finally steps default to fail_on_error=False
            if self.is_finally:
                self.fail_on_error = False
            else:
                self.fail_on_error = self.critical

        # Validate that finally steps cannot be critical
        if self.is_finally and self.fail_on_error:
            raise ValueError(
                f"Finally step '{self.name}' cannot have fail_on_error=true"
            )
        if self.loop_config is not None:
            if isinstance(self.loop_config, LoopConfig):
                # Already a LoopConfig, nothing to do
                pass
            else:
                # Must be a dict at this point
                # Convert dict to LoopConfig with proper type handling
                loop_dict = self.loop_config
                self.loop_config = LoopConfig(
                    body=loop_dict.get("body", []),
                    collection=loop_dict.get("collection"),
                    item_name=loop_dict.get("item_name"),
                    index_name=loop_dict.get("index_name"),
                    result_name=loop_dict.get("result_name"),
                    count=loop_dict.get("count"),
                    delay=loop_dict.get("delay"),
                    fail_fast=loop_dict.get("fail_fast", False),
                    max_iterations=loop_dict.get("max_iterations", 100),
                    condition=loop_dict.get("condition"),
                )
        if self.connections is not None:
            if isinstance(self.connections, StepConnections):
                # Already a StepConnections, nothing to do
                pass
            else:
                # Must be a dict at this point
                # Convert dict to StepConnections with proper type handling
                conn_dict = self.connections
                self.connections = StepConnections(inputs=conn_dict.get("inputs", {}))
