from typing import Dict, Any, Optional
import logging
import re # Import re for templating

# Import rich console for better output
from rich.console import Console

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)
console = Console() # Create a console instance

# Simple regex for finding {{key}} or {{key | default('value')}}
TEMPLATE_REGEX = re.compile(r"{{\s*([a-zA-Z0-9_\.]+)\s*(?:\|\s*default\(([^)]+)\))?\s*}}")

class DisplayMessagePlugin(PluginBase):
    """Plugin that displays messages to the user via the console."""
    
    requirements = []
    outputs = []
    # name: str = "display_message" # NAME is usually defined as a class constant
    NAME = "display_message"
    VERSION = "0.1.0"
    DESCRIPTION = "Displays a formatted message to the console during pipeline execution."
    
    # Define config model for clarity and validation
    # class ConfigModel(BaseModel):
    #     message: str = ""
    #     level: Literal["INFO", "WARNING", "ERROR", "SUCCESS", "DEBUG"] = "INFO"
    # ConfigModel requires importing BaseModel etc., keep it simple for now

    def _render_message(self, message_template: str, context: PipelineContext) -> str:
        """Replace placeholders like {{key}} or {{key | default('val')}} with context values."""
        
        def replace_match(match):
            full_match = match.group(0)
            key_path = match.group(1)
            default_part = match.group(2)
            
            # Use helper from condition_if plugin (or duplicate if necessary)
            # For now, duplicate the core logic for simplicity here
            keys = key_path.split('.')
            value = context._data
            found = True
            try:
                for key in keys:
                    if isinstance(value, dict):
                        value = value[key]
                    # Add list index handling if needed later
                    else:
                        found = False
                        break
            except (KeyError, TypeError):
                found = False

            if found:
                return str(value)
            elif default_part is not None:
                # Basic handling of default filter string
                # Remove surrounding quotes if present
                default_value = default_part.strip().strip('\'"') 
                return default_value
            else:
                logger.warning(f"Context key '{key_path}' not found for message template and no default provided.")
                return full_match # Return the original placeholder if key not found and no default

        return TEMPLATE_REGEX.sub(replace_match, message_template)

    async def run(self, context: PipelineContext) -> None:
        """Run the display message plugin."""
        # Get message configuration
        message_template = self.get_config("message", "")
        level = self.get_config("level", "INFO").upper() # Use 'level', default INFO
        
        # Get context-specific message if available (overrides config)
        if "current_message" in context:
            message_template = context["current_message"]
        
        # Render message using context data
        message = self._render_message(message_template, context)

        # Display the message using rich console
        if message:
            style = ""
            if level == "INFO":
                style = "blue"
                prefix = "[INFO] "
            elif level == "WARNING":
                style = "yellow"
                prefix = "[WARNING] "
            elif level == "ERROR":
                style = "bold red"
                prefix = "[ERROR] "
            elif level == "SUCCESS":
                style = "bold green"
                prefix = "[SUCCESS] ✓ "
            elif level == "DEBUG": # Add debug level
                style = "dim"
                prefix = "[DEBUG] "
                # Only print if logger level allows debug
                if logger.getEffectiveLevel() > logging.DEBUG:
                    return # Don't print debug messages if level is higher
            else:
                 prefix = "[INFO] " # Default prefix
                 style = "blue"
            
            console.print(f"[{style}]{prefix}{message}[/{style}]") 