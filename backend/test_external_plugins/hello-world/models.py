"""Pydantic models for hello-world plugin interface."""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field


class HelloWorldInput(BaseModel):
    """Input interface for hello-world plugin."""

    # Example input field - customize based on your plugin's needs
    data: Any = Field(..., description="Input data to process")
    options: Dict[str, Any] = Field(default_factory=dict, description="Processing options")


class HelloWorldConfig(BaseModel):
    """Configuration for hello-world plugin."""

    # Example configuration fields
    mode: str = Field("default", description="Processing mode")
    verbose: bool = Field(False, description="Enable verbose logging")
    timeout: float = Field(30.0, description="Operation timeout in seconds")


class HelloWorldOutput(BaseModel):
    """Output interface for hello-world plugin."""

    # Example output fields - customize based on what your plugin produces
    result: Any = Field(..., description="Processed result")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Processing metadata")
    success: bool = Field(True, description="Whether processing was successful")
    error_message: Optional[str] = Field(None, description="Error message if processing failed")
