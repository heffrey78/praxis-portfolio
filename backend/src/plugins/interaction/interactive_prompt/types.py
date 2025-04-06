from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class InteractivePromptInput(BaseModel):
    """Input model for the interactive prompt plugin."""
    current_question: str = Field(..., description="The current question to ask")
    prompt: str = Field(default="Please enter a {current_question}: ", description="Prompt template")
    question_index: int = Field(default=0, description="Current question index")
    total_questions: int = Field(default=0, description="Total number of questions")
    answers: Dict[str, str] = Field(default_factory=dict, description="Previous answers")

class InteractivePromptOutput(BaseModel):
    """Output model for the interactive prompt plugin."""
    user_response: str = Field(..., description="User's response to the prompt")
    
class InteractivePromptConfig(BaseModel):
    """Configuration model for the interactive prompt plugin."""
    prompt: str = Field(default="Please enter a {current_question}: ", description="Prompt template")
    validate_input: bool = Field(default=False, description="Whether to validate user input") 