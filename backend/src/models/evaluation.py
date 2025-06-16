from typing import Annotated

from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    """Request model for evaluating a quiz answer."""

    question: str
    user_answer: str
    expected_answer: str


class EvaluationResponse(BaseModel):
    """Response model for the quiz answer evaluation."""

    score: Annotated[int, Field(ge=0, le=100)]
    feedback: str
    is_correct: bool
