from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class MadlibsProcessorInput(BaseModel):
    """Input model for the Madlibs processor plugin."""
    template_path: str = Field(..., description="Path to the Madlibs template file")
    current_question: Optional[str] = Field(None, description="Current question being answered")
    user_response: Optional[str] = Field(None, description="User's response to the current question")
    answers: Dict[str, str] = Field(default_factory=dict, description="Previous answers")

class MadlibsProcessorOutput(BaseModel):
    """Output model for the Madlibs processor plugin."""
    remaining_questions: int = Field(..., description="Number of remaining questions")
    current_question: Optional[str] = Field(None, description="Next question to ask")
    answers: Dict[str, str] = Field(..., description="Updated answers dictionary")
    question_index: int = Field(..., description="Current question index")
    total_questions: int = Field(..., description="Total number of questions")

class MadlibsProcessorConfig(BaseModel):
    """Configuration model for the Madlibs processor plugin."""
    template_path: str = Field(..., description="Path to the Madlibs template file") 