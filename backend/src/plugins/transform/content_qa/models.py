from typing import Dict, Any, List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict

class ContentQAInput(BaseModel):
    """Input for content QA generation."""
    transcript: str = Field(
        ...,
        description="Single text transcript to analyze"
    )
    chapters: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="Chapter segments to structure Q&A around",
        json_schema_extra={"rerun_artifact_format": "json"}
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "text_content",
            "compatible_with": ["transcript", "content"]
        }
    )

class Option(BaseModel):
    """Answer option for multiple choice questions."""
    answer: str = Field(..., description="The text of the answer option")
    is_correct: bool = Field(..., description="Whether this is the correct answer")
    explanation: str = Field(..., description="Explanation for why this answer is correct/incorrect")

class MultipleChoiceQuestion(BaseModel):
    """A multiple choice question with options."""
    type: Literal["MULTIPLE_CHOICE"] = Field("MULTIPLE_CHOICE", description="Question type")
    question: str = Field(..., description="The question text")
    chapter_title: Optional[str] = Field(None, description="Title of the source chapter")
    chapter_start: Optional[float] = Field(None, description="Start time/index of the source chapter")
    options: List[Option] = Field(..., description="List of answer options")

class FreeResponseQuestion(BaseModel):
    """A free response question with expected answer."""
    type: Literal["FREE_RESPONSE"] = Field("FREE_RESPONSE", description="Question type")
    question: str = Field(..., description="The question text")
    chapter_title: Optional[str] = Field(None, description="Title of the source chapter")
    chapter_start: Optional[float] = Field(None, description="Start time/index of the source chapter")
    expected_answer: str = Field(..., description="The expected answer")

class ContentQAOutput(BaseModel):
    """Output from content QA generation."""
    qa_pairs: List[Dict[str, Any]] = Field(
        ...,
        description="Generated question-answer pairs from the content"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "qa_content",
            "compatible_with": ["qa", "analysis"]
        }
    )

class ContentQAConfig(BaseModel):
    """Configuration for content QA plugin."""
    temperature: float = Field(0.3, description="Temperature for OpenAI API calls")
    mock_mode: bool = Field(False, description="Use mock data instead of real processing")
    model: Optional[str] = Field(None, description="The specific LLM model to use (e.g., 'gpt-4o-mini', 'claude-3-opus-20240229'). If None, uses a default model for the task.") 