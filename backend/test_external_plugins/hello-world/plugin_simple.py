"""Simple Hello-World plugin implementation without internal dependencies."""

import logging
from typing import Any, Dict, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class HelloWorldInput(BaseModel):
    """Input for hello world plugin."""
    message: str = "Hello"
    name: str = "World"


class HelloWorldOutput(BaseModel):
    """Output from hello world plugin."""
    greeting: str
    character_count: int


class HelloWorldPlugin:
    """Simple hello world plugin for testing external plugin loading."""
    
    # Plugin metadata
    NAME = "hello-world"
    VERSION = "0.1.0"
    DESCRIPTION = "A simple external plugin that creates greetings"
    
    # Model declarations
    InputModel = HelloWorldInput
    OutputModel = HelloWorldOutput
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize plugin with optional config."""
        self.config = config or {}
        
    async def run(self, context: Dict[str, Any]) -> HelloWorldOutput:
        """Execute the plugin.
        
        Args:
            context: Dictionary containing input data
            
        Returns:
            HelloWorldOutput with greeting
        """
        # Get input from context
        message = context.get("message", "Hello")
        name = context.get("name", "World")
        
        # Create greeting
        greeting = f"{message}, {name}!"
        
        logger.info(f"Created greeting: {greeting}")
        
        return HelloWorldOutput(
            greeting=greeting,
            character_count=len(greeting)
        )
        
    def get_config(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self.config.get(key, default)