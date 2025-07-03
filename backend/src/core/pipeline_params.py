"""Type-safe pipeline parameter handling."""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Set

from src.core.file_loader import FileLoaderProtocol


@dataclass
class PipelineParameters:
    """Type-safe container for pipeline parameters.

    This replaces dictionary-based parameter passing with a structured
    object that provides type safety, validation, and documentation.
    """

    # Core parameters stored as a dictionary for flexibility
    values: Dict[str, Any] = field(default_factory=dict)

    # Tracking which parameters came from files
    file_parameters: Set[str] = field(default_factory=set)

    # Optional file loader for testing
    file_loader: Optional[FileLoaderProtocol] = None

    def get(self, key: str, default: Any = None) -> Any:
        """Get parameter value with optional default."""
        return self.values.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set parameter value."""
        self.values[key] = value

    def __getitem__(self, key: str) -> Any:
        """Dictionary-style access for backward compatibility."""
        return self.values[key]

    def __setitem__(self, key: str, value: Any) -> None:
        """Dictionary-style assignment for backward compatibility."""
        self.values[key] = value

    def __contains__(self, key: str) -> bool:
        """Check if parameter exists."""
        return key in self.values

    def __iter__(self):  # type: ignore[no-untyped-def]
        """Iterate over parameter keys."""
        return iter(self.values)

    def items(self):  # type: ignore[no-untyped-def]
        """Get parameter items for iteration."""
        return self.values.items()

    def keys(self):  # type: ignore[no-untyped-def]
        """Get parameter keys."""
        return self.values.keys()

    def update(self, other: Dict[str, Any]) -> None:
        """Update parameters from dictionary."""
        self.values.update(other)

    def copy(self) -> "PipelineParameters":
        """Create a copy of the parameters."""
        return PipelineParameters(
            values=self.values.copy(),
            file_parameters=self.file_parameters.copy(),
            file_loader=self.file_loader,
        )

    def mark_as_file_parameter(self, key: str) -> None:
        """Mark a parameter as having been loaded from a file."""
        self.file_parameters.add(key)

    def is_file_parameter(self, key: str) -> bool:
        """Check if a parameter was loaded from a file."""
        return key in self.file_parameters

    def validate_required(self, required_keys: Set[str]) -> Optional[str]:
        """Validate that all required parameters are present.

        Returns:
            Error message if validation fails, None if successful.
        """
        missing = required_keys - set(self.values.keys())
        if missing:
            return f"Missing required parameters: {', '.join(sorted(missing))}"
        return None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for backward compatibility."""
        return self.values.copy()

    @classmethod
    def from_dict(
        cls, values: Dict[str, Any], file_loader: Optional[FileLoaderProtocol] = None
    ) -> "PipelineParameters":
        """Create from dictionary for backward compatibility."""
        return cls(values=values.copy(), file_loader=file_loader)

    @classmethod
    def from_cli_params(
        cls,
        params: Dict[str, str],
        file_loader: Optional[FileLoaderProtocol] = None,
    ) -> "PipelineParameters":
        """Create from CLI parameters, processing @ syntax for files.

        This maintains the same behavior as process_file_parameters but
        returns a typed object instead of a dictionary.
        """
        instance = cls(file_loader=file_loader)

        for key, value in params.items():
            if value.startswith("@"):
                # This is a file parameter
                instance.mark_as_file_parameter(key)
                # The actual file loading will be handled by process_file_parameters
                # We just store the raw value for now
            instance.values[key] = value

        return instance
