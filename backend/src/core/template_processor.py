"""Template processor for pipeline configurations using Jinja2."""

import logging
from typing import Any, Dict

from jinja2 import Environment, TemplateSyntaxError, UndefinedError

logger = logging.getLogger(__name__)


class TemplateProcessor:
    """Process Jinja2 templates in pipeline configurations."""

    def __init__(self) -> None:
        """Initialize the template processor with a Jinja2 environment."""
        self.env = Environment(
            # Don't strip newlines or spaces
            trim_blocks=False,
            lstrip_blocks=False,
            # Enable autoescape for security (prevents XSS)
            autoescape=True,
            # Keep undefined variables as empty strings instead of raising errors
            # This maintains backwards compatibility
            # undefined=lambda x: "",
        )

    def process_config(
        self, config: Dict[str, Any], context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process all string values in a config dictionary as Jinja2 templates.

        Args:
            config: The configuration dictionary
            context: The context dictionary with variables for template substitution

        Returns:
            A new dictionary with all string values processed as templates
        """
        return self._process_value(config, context)

    def _process_value(self, value: Any, context: Dict[str, Any]) -> Any:
        """Recursively process a value, handling strings as templates.

        Args:
            value: The value to process
            context: The context for template substitution

        Returns:
            The processed value
        """
        if isinstance(value, str):
            try:
                # Only process strings that contain template syntax
                if "{{" in value and "}}" in value:
                    template = self.env.from_string(value)
                    return template.render(**context)
                return value
            except (TemplateSyntaxError, UndefinedError) as e:
                logger.warning(f"Template processing error: {e}. Using original value.")
                return value
        elif isinstance(value, dict):
            return {k: self._process_value(v, context) for k, v in value.items()}
        elif isinstance(value, list):
            return [self._process_value(item, context) for item in value]
        else:
            # Return other types unchanged (int, float, bool, None, etc.)
            return value
