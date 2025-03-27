from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class LoopControllerInput(BaseModel):
    """Input model for the loop controller plugin."""
    condition: str = Field(..., description="Expression or function name to evaluate")
    max_iterations: int = Field(default=100, description="Maximum number of iterations")
    variables: Dict[str, Any] = Field(default_factory=dict, description="Loop variables")
    current_question: Optional[str] = Field(None, description="Current question being answered")
    remaining_questions: int = Field(0, description="Number of remaining questions")
    has_more_questions: bool = Field(False, description="Whether there are more questions")

class LoopControllerOutput(BaseModel):
    """Output model for the loop controller plugin."""
    loop_completed: bool = Field(..., description="Whether the loop should continue")
    loop_iterations: int = Field(..., description="Current iteration count")
    variables: Dict[str, Any] = Field(..., description="Updated loop variables")

class LoopControllerConfig(BaseModel):
    """Configuration model for the loop controller plugin."""
    condition: str = Field(..., description="Expression or function name to evaluate")
    max_iterations: int = Field(default=100, description="Maximum number of iterations") 