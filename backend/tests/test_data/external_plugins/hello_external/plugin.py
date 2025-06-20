"""A simple external plugin for testing."""

from pydantic import BaseModel

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext


class HelloInput(BaseModel):
    """Input model for hello plugin."""
    name: str
    greeting: str = "Hello"


class HelloOutput(BaseModel):
    """Output model for hello plugin."""
    message: str
    source: str = "external"


class HelloExternalPlugin(PluginBase):
    """A simple external plugin that creates a greeting."""
    
    NAME = "hello-external"
    VERSION = "1.0.0"
    DESCRIPTION = "External hello plugin for testing"
    
    InputModel = HelloInput
    OutputModel = HelloOutput
    
    async def initialize(self) -> None:
        """Initialize the plugin."""
        pass
    
    async def cleanup(self) -> None:
        """Cleanup the plugin."""
        pass
    
    async def run(self, context: PipelineContext) -> HelloOutput:
        """Run the plugin."""
        # Extract inputs from context
        inputs = self.InputModel(**context.get_data())
        
        # Create greeting message
        message = f"{inputs.greeting}, {inputs.name}! (from external plugin)"
        
        return HelloOutput(message=message)