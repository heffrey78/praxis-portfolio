"""Internal type definitions for hello-world plugin."""

from dataclasses import dataclass
from typing import Dict, Any, Optional


@dataclass
class HelloWorldResult:
    """Internal result type for hello-world plugin."""

    processed_data: Any
    metadata: Dict[str, Any]
    success: bool = True
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "processed_data": self.processed_data,
            "metadata": self.metadata,
            "success": self.success,
            "error_message": self.error_message
        }
