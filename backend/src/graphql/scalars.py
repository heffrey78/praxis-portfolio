"""Shared GraphQL scalar types."""

from typing import Any

import strawberry


@strawberry.scalar(
    description="JSON-like value that can be string, number, boolean, list, or object"
)
class JSONScalar:
    """Represents any JSON-serializable value."""

    @staticmethod
    def serialize(value: Any) -> Any:
        """Convert the value to a JSON-serializable format."""
        return value

    @staticmethod
    def parse_value(value: Any) -> Any:
        """Parse a JSON value from user input."""
        return value
