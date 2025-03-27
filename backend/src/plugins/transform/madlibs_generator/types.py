from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class MadlibsGeneratorInput(BaseModel):
    """Input model for the Madlibs generator plugin."""
    template: Dict[str, Any] = Field(..., description="Madlibs template containing story and questions")
    answers: Dict[str, str] = Field(..., description="User's answers to the questions")

class MadlibsGeneratorOutput(BaseModel):
    """Output model for the Madlibs generator plugin."""
    story_text: str = Field(..., description="Generated story with answers inserted")
    story_path: str = Field(..., description="Path to the saved story file")

class MadlibsGeneratorConfig(BaseModel):
    """Configuration model for the Madlibs generator plugin."""
    output_filename: str = Field(default="story.txt", description="Name of the output file") 