from typing import Dict, Any, List, Optional, Union, Literal
from pydantic import BaseModel, Field
from pydantic_ai.agent import Agent
from pydantic_ai.settings import ModelSettings
import json
import logging
import asyncio
from functools import wraps
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
from src.core.artifact_manager import ArtifactManager
import time
from src.core.context import PraxisContext
import tiktoken
import re

logger = logging.getLogger(__name__)

def count_tokens(text: str, model: str = "gpt-3.5-turbo-0125") -> int:
    """Count the number of tokens in a text string."""
    try:
        encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except Exception as e:
        logger.warning(f"Failed to count tokens with tiktoken: {e}. Using rough estimate.")
        return len(text) // 4

def split_text(text: str, chunk_size: int = 8000, model: str = "gpt-3.5-turbo-0125") -> List[str]:
    """Split text into chunks while preserving context."""
    # Reserve tokens for system message and response
    available_tokens = chunk_size - 1000
    chunks: List[str] = []
    current_chunk: List[str] = []
    current_size = 0
    
    # Split into paragraphs first
    paragraphs = text.split('\n\n')
    
    for para in paragraphs:
        para_size = count_tokens(para, model)
        
        # If paragraph is too big, split into sentences
        if para_size > available_tokens:
            sentences = re.split(r'(?<=[.!?])\s+', para)
            for sentence in sentences:
                sent_size = count_tokens(sentence, model)
                if current_size + sent_size > available_tokens and current_chunk:
                    chunks.append('\n'.join(current_chunk))
                    current_chunk = [sentence]
                    current_size = sent_size
                else:
                    current_chunk.append(sentence)
                    current_size += sent_size
        # If adding paragraph exceeds limit, start new chunk
        elif current_size + para_size > available_tokens and current_chunk:
            chunks.append('\n'.join(current_chunk))
            current_chunk = [para]
            current_size = para_size
        else:
            current_chunk.append(para)
            current_size += para_size
    
    # Add final chunk
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks

def async_error_handler(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except asyncio.TimeoutError:
            logger.error(f"{func.__name__} timed out")
            return []
        except Exception as e:
            logger.error(f"{func.__name__} failed: {str(e)}")
            return []
    return wrapper

# Domain models
class Option(BaseModel):
    answer: str = Field(..., description="The answer text")
    is_correct: bool = Field(..., description="Whether this is the correct answer")
    explanation: str = Field(..., description="Explanation for why this answer is correct or incorrect")

class MultipleChoiceQuestion(BaseModel):
    type: Literal["MULTIPLE_CHOICE"] = "MULTIPLE_CHOICE"
    question: str = Field(..., description="The question text")
    chapter_title: Optional[str] = Field(None, description="Title of the source chapter")
    chapter_start: Optional[float] = Field(None, description="Start time/index of the source chapter")
    options: List[Option] = Field(
        default_factory=list,
        description="List of possible answers",
        min_length=2,
        max_length=6
    )

class FreeResponseQuestion(BaseModel):
    type: Literal["FREE_RESPONSE"] = "FREE_RESPONSE"
    question: str = Field(..., description="The question text")
    chapter_title: Optional[str] = Field(None, description="Title of the source chapter")
    chapter_start: Optional[float] = Field(None, description="Start time/index of the source chapter")
    expected_answer: str = Field(..., description="The expected answer or key points")

Question = Union[MultipleChoiceQuestion, FreeResponseQuestion]

class QAResult(BaseModel):
    qa_pairs: List[Dict[str, Any]] = Field(..., description="List of generated questions")
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ContentQAPluginConfig(BaseModel):
    """Configuration for the ContentQA plugin."""
    temperature: float = Field(default=0.3, ge=0.0, le=1.0, description="Temperature for generation")
    questions_count: int = Field(default=4, gt=0, description="Number of questions to generate")
    qa_types: List[Literal["MULTIPLE_CHOICE", "FREE_RESPONSE"]] = Field(
        default=["MULTIPLE_CHOICE", "FREE_RESPONSE"],
        description="Types of questions to generate"
    )
    mock_mode: bool = Field(default=False, description="Whether to use mock data")
    model: str = Field(default="gpt-4o", description="Model to use for generation")

class ContentQAPlugin(PluginBase):
    """Plugin for generating quiz questions from content using OpenAI.
    
    Requirements:
        - text: Content to generate questions from
        - chapters: (Optional) List of content chapters
        
    Outputs:
        - qa_pairs: List of generated questions
    """
    
    requirements = ["text"]
    outputs = ["qa_pairs"]
    INPUT_TYPES = {"text", "chapters"}
    OUTPUT_TYPES = {"qa_pairs"}
    TYPE_DESCRIPTIONS = {
        "text": "Single text text to analyze",
        "chapters": "Chapter segments to structure Q&A around",
        "qa_pairs": "Generated question-answer pairs from the content"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = ContentQAPluginConfig(**(config or {}))
        
        self.agent = Agent(
            f"openai:{self.cfg.model}",
            model_settings={
                'temperature': self.cfg.temperature
            },
            result_type=Question,
            system_prompt="""You are an expert question generator designed to help learners recall and apply concepts.
            Your goal is to produce quiz questions that cover a variety of learning objectives:
            - Basic recall
            - Conceptual understanding
            - Application/scenario-based
            - Reflection prompts (open-ended)
            
            You must generate questions that accurately reflect the content while being engaging and educational.
            Each question should test a different aspect of understanding.
            
            For multiple choice questions, ensure:
            - Each option is plausible but only one is correct
            - Include 3-4 options
            - Provide clear explanations for each option
            
            For free response questions:
            - Make questions specific and focused
            - Provide a detailed expected answer
            - Include key points that should be covered
            
            Before submitting each question, validate that it:
            1. Matches the requested type (multiple choice or free response)
            2. Is clear and unambiguous
            3. Has correct formatting and structure
            4. For multiple choice: has exactly one correct answer
            5. For free response: has a detailed expected answer"""
        )

    @async_error_handler
    async def run(self, context: PraxisContext) -> None:
        """Run the plugin to generate Q&A pairs from content."""
        self.validate_requirements(context)
        
        text = context["text"]
        chapters = context.get("chapters", None)
        
        logger.info(f"Starting Q&A generation with config: temperature={self.cfg.temperature}, "
                   f"questions_count={self.cfg.questions_count}, "
                   f"qa_types={self.cfg.qa_types}, mock_mode={self.cfg.mock_mode}")

        if self.cfg.mock_mode:
            result = await self.create_mock_qa()
        else:
            result = await self._generate_qa(context, text, chapters)

        # Update context and save artifacts
        context.update({"qa_pairs": result.qa_pairs})
        await self._save_artifacts(context, result)

    async def _generate_qa(
        self, 
        context: PraxisContext, 
        text: str,
        chapters: Optional[List[Dict[str, Any]]]
    ) -> QAResult:
        """Generate Q&A pairs from content using chunked processing."""
        qa_pairs: Dict[str, List[Dict[str, Any]]] = {qa_type: [] for qa_type in self.cfg.qa_types}
        completion_status: Dict[str, bool] = {qa_type: False for qa_type in self.cfg.qa_types}
        
        # Split text into chunks
        chunks = split_text(text, chunk_size=8000)
        logger.info(f"Split text into {len(chunks)} chunks")
        
        # Calculate total questions based on content length
        questions_per_chunk = self.cfg.questions_count  # Use config as per-chunk target
        max_chunks_to_use = min(len(chunks), 10)  # Cap at 10 chunks to avoid excessive questions
        
        # Select chunks to use - try to spread across the content
        if len(chunks) <= max_chunks_to_use:
            chunks_to_use = chunks
        else:
            # Select chunks evenly spread through the content
            step = len(chunks) / max_chunks_to_use
            indices = [int(i * step) for i in range(max_chunks_to_use)]
            chunks_to_use = [chunks[i] for i in indices]
            
        logger.info(f"Using {len(chunks_to_use)} chunks with {questions_per_chunk} questions per chunk")
        
        # Calculate questions per type per chunk
        questions_per_type = questions_per_chunk // len(self.cfg.qa_types)
        remainder = questions_per_chunk % len(self.cfg.qa_types)
        
        questions_needed = {
            qa_type: questions_per_type + (1 if i < remainder else 0)
            for i, qa_type in enumerate(self.cfg.qa_types)
        }
        
        # Process chunks in parallel
        tasks = []
        chunk_mapping = {}  # Keep track of which chunk each task is for
        
        for chunk_idx, chunk in enumerate(chunks_to_use):
            for qa_type in self.cfg.qa_types:
                questions_for_type = questions_needed[qa_type]
                
                # For each question needed from this chunk
                for q_idx in range(questions_for_type):
                    # Add variety hint to prompt based on position
                    variety_hint = ""
                    if q_idx > 0:
                        variety_hint = " Make this question different from previous questions, focusing on different aspects or concepts."
                    
                    task = asyncio.create_task(
                        self.agent.run(
                            f"Generate a {qa_type.lower().replace('_', ' ')} question for this content section "
                            f"(chunk {chunk_idx + 1} of {len(chunks_to_use)}, question {q_idx + 1} of {questions_for_type})."
                            f"{variety_hint}\n\n{chunk}"
                        )
                    )
                    tasks.append((qa_type, task))
                    chunk_mapping[task] = chunk_idx

        # Process results as they complete
        failed_tasks = []
        for qa_type, task in tasks:
            try:
                result = await asyncio.wait_for(task, timeout=300)
                if result and result.data:
                    question_data = result.data.model_dump()  # Fix linter error: use model_dump() instead of dict()
                    # Add chunk index metadata
                    chunk_idx = chunk_mapping[task]
                    question_data["chunk_index"] = chunk_idx
                    qa_pairs[qa_type].append(question_data)
                    completion_status[qa_type] = True
                    logger.info(f"Generated {qa_type} question successfully from chunk {chunk_idx}")
            except asyncio.TimeoutError:
                logger.error(f"Task for {qa_type} chunk {chunk_mapping[task]} timed out")
                failed_tasks.append((qa_type, chunk_mapping[task]))
            except Exception as e:
                logger.error(f"Task for {qa_type} chunk {chunk_mapping[task]} failed: {str(e)}")
                failed_tasks.append((qa_type, chunk_mapping[task]))
            finally:
                if not task.done():
                    task.cancel()

        # If we have failed tasks and still have unused chunks, try to generate replacement questions
        if failed_tasks and len(chunks_to_use) < len(chunks):
            logger.info(f"Attempting to generate {len(failed_tasks)} replacement questions")
            unused_chunks = [c for c in chunks if c not in chunks_to_use]
            
            for qa_type, failed_chunk_idx in failed_tasks:
                if not unused_chunks:
                    break
                    
                chunk = unused_chunks.pop(0)
                try:
                    result = await asyncio.wait_for(
                        self.agent.run(
                            f"Generate a {qa_type.lower().replace('_', ' ')} question for this content section (replacement for failed chunk):\n\n{chunk}"
                        ),
                        timeout=300
                    )
                    if result and result.data:
                        question_data = result.data.model_dump()  # Fix linter error: use model_dump() instead of dict()
                        question_data["chunk_index"] = failed_chunk_idx
                        qa_pairs[qa_type].append(question_data)
                        logger.info(f"Generated replacement {qa_type} question successfully")
                except Exception as e:
                    logger.error(f"Failed to generate replacement question: {str(e)}")

        # Combine and sort questions
        final_qa_pairs = []
        total_questions = len(chunks_to_use) * questions_per_chunk
        questions_per_type_total = total_questions // len(self.cfg.qa_types)
        
        for qa_type in self.cfg.qa_types:
            type_questions = qa_pairs[qa_type]
            # Sort by quality (using question length as a proxy)
            type_questions.sort(key=lambda x: len(x.get("question", "")), reverse=True)
            final_qa_pairs.extend(type_questions[:questions_per_type_total])

        # Sort final questions by chunk index to maintain content flow
        final_qa_pairs.sort(key=lambda x: x.get("chunk_index", 0))
        # Remove the chunk_index from the output
        for qa in final_qa_pairs:
            qa.pop("chunk_index", None)

        return QAResult(
            qa_pairs=final_qa_pairs,
            metadata={
                "total_questions": len(final_qa_pairs),
                "qa_types": list(self.cfg.qa_types),
                "completion_status": completion_status,
                "chunks_processed": len(chunks),
                "questions_per_type": {
                    qa_type: len([q for q in final_qa_pairs if q["type"] == qa_type])
                    for qa_type in self.cfg.qa_types
                },
                "chunks_total": len(chunks),
                "chunks_used": len(chunks_to_use),
                "questions_per_chunk": questions_per_chunk,
                "failed_tasks": len(failed_tasks),
                "replacement_attempts": len(failed_tasks)
            }
        )

    async def create_mock_qa(self) -> QAResult:
        """Create mock Q&A data for testing."""
        questions = [
            MultipleChoiceQuestion(
                question="What is the main topic of this mock content?",
                options=[
                    Option(answer="Mock Topic A", is_correct=True, explanation="This is the correct answer"),
                    Option(answer="Mock Topic B", is_correct=False, explanation="This is incorrect"),
                    Option(answer="Mock Topic C", is_correct=False, explanation="This is incorrect")
                ]
            ),
            FreeResponseQuestion(
                question="Explain the significance of this mock content.",
                expected_answer="This is a mock model answer explaining the significance."
            )
        ]
        
        return QAResult(
            qa_pairs=questions,
            metadata={"source": "mock", "timestamp": time.time(), "question_count": len(questions)}
        )

    async def _save_artifacts(self, context: PraxisContext, result: QAResult) -> None:
        """Save Q&A results as artifacts."""
        await context.save_artifact(
            "qa_pairs.json",
            json.dumps(result.model_dump(), indent=2)
        )
        
        # Save readable text format
        text_content = []
        for i, qa in enumerate(result.qa_pairs, 1):
            if qa["type"] == "MULTIPLE_CHOICE":
                text_content.extend([
                    f"Q{i}: {qa['question']}",
                    *[f"{chr(65+j)}. {opt['answer']}" for j, opt in enumerate(qa['options'])],
                    f"Correct: {next(opt['answer'] for opt in qa['options'] if opt['is_correct'])}",
                    ""
                ])
            else:  # FREE_RESPONSE
                text_content.extend([
                    f"Q{i}: {qa['question']}",
                    f"A: {qa['expected_answer']}",
                    ""
                ])
        await context.save_artifact("qa_pairs.txt", "\n".join(text_content))
