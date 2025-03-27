from typing import Dict, Any, Optional
import logging
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

class DisplayMessagePlugin(PluginBase):
    """Plugin that displays messages to the user."""
    
    requirements = []
    outputs = []
    name: str = "display_message"
    
    async def run(self, context: PipelineContext) -> None:
        """Run the display message plugin."""
        # Get message configuration
        message = self.get_config("message", "")
        message_type = self.get_config("type", "info")  # info, warning, error, success
        
        # Get context-specific message if available
        if "current_message" in context:
            message = context["current_message"]
        
        # Display the message
        if message:
            if message_type == "info":
                logger.info(message)
            elif message_type == "warning":
                logger.warning(message)
            elif message_type == "error":
                logger.error(message)
            elif message_type == "success":
                logger.info(f"✓ {message}")
            else:
                logger.info(message)  # Default to info level 