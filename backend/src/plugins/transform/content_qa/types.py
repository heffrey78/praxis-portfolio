from typing import Dict, Any, List, Optional, Literal, Union
from dataclasses import dataclass, field

@dataclass
class QAConfig:
    """Configuration for QA generation."""
    transcript: str
    chapters: Optional[List[Dict[str, Any]]] = None
    output_dir: str = ""
    temperature: float = 0.3
    model: Optional[str] = None

@dataclass
class Option:
    """Answer option for multiple choice questions."""
    answer: str
    is_correct: bool
    explanation: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "answer": self.answer,
            "is_correct": self.is_correct,
            "explanation": self.explanation
        }

@dataclass
class MultipleChoiceQuestion:
    """A multiple choice question with options."""
    type: Literal["MULTIPLE_CHOICE"]
    question: str
    chapter_title: Optional[str] = None
    chapter_start: Optional[float] = None
    options: List[Option] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "question": self.question,
            "chapter_title": self.chapter_title,
            "chapter_start": self.chapter_start,
            "options": [opt.to_dict() for opt in self.options]
        }

@dataclass
class FreeResponseQuestion:
    """A free response question with expected answer."""
    type: Literal["FREE_RESPONSE"]
    question: str
    chapter_title: Optional[str] = None
    chapter_start: Optional[float] = None
    expected_answer: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "question": self.question,
            "chapter_title": self.chapter_title,
            "chapter_start": self.chapter_start,
            "expected_answer": self.expected_answer
        }

# Question type union
Question = Union[MultipleChoiceQuestion, FreeResponseQuestion]

@dataclass
class QAResult:
    """Result of QA generation."""
    qa_pairs: List[Question]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "qa_pairs": [
                q.to_dict() for q in self.qa_pairs
            ],
            "metadata": self.metadata
        } 