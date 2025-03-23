from typing import Dict, Any, List, Protocol, Literal, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import time

logger = logging.getLogger(__name__)
# Domain types
@dataclass(frozen=True)
class QAConfig:
    transcript: str
    chapters: Optional[List[Dict[str, Any]]] = None
    output_dir: str = ""
    temperature: float = 0.3

@dataclass
class Option:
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

Question = MultipleChoiceQuestion | FreeResponseQuestion

@dataclass
class QAResult:
    qa_pairs: List[Question]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "qa_pairs": [
                q.to_dict() for q in self.qa_pairs
            ],
            "metadata": self.metadata
        }


@dataclass
class ContentQAPluginConfig:
    temperature: float = 0.3
    mock_mode: bool = False

class ContentQAPlugin(PluginBase):
    """Plugin for generating quiz questions from content using OpenAI.
    
    Requirements:
        - transcript: Content to generate questions from
        - chapters: (Optional) List of content chapters, each containing:
            - title: Chapter title
            - text: Chapter content
            - start: Start time/index
        
    Outputs:
        - qa_pairs: List of generated questions, each containing:
            - type: "MULTIPLE_CHOICE" or "FREE_RESPONSE"
            - question: Question text
            - chapter_title: (Optional) Title of the source chapter
            - chapter_start: (Optional) Start time/index of the source chapter
            - options: List of answers (for multiple choice)
            - expectedAnswer: Expected response (for free response)
        
    Config Options:
        - temperature: Temperature for OpenAI API calls (default: 0.3)
        - mock_mode: If True, returns mock questions instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["qa_pairs"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"transcript", "chapters"}  # Transcript and chapters to analyze
    OUTPUT_TYPES = {"qa_pairs"}  # Produces Q&A pairs
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "transcript": "Single text transcript to analyze",
        "chapters": "Chapter segments to structure Q&A around",
        "qa_pairs": "Generated question-answer pairs from the content"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = ContentQAPluginConfig(
            temperature=config.get("temperature", 0.3),
            mock_mode=config.get("mock_mode", False)
        )

    async def run(self, context: PipelineContext) -> None:
        """Run the plugin to generate Q&A pairs from content."""
        self.validate_requirements(context)
        
        # Get transcript and chapters from context
        transcript = context["transcript"]
        chapters = context.get("chapters", None)
        
        config = QAConfig(
            transcript=transcript,
            chapters=chapters,
            output_dir=context.artifacts_dir,
            temperature=self.cfg.temperature
        )
        
        try:
            logger.info("Starting Q&A generation...")
            start_time = time.time()
            result = (
                await self.create_mock_qa(config) if self.cfg.mock_mode
                else await self.process_content(context, config, [])
            )
            processing_time = time.time() - start_time
            
            # Update context with results
            context.update(self.update_context(result))

            # Save artifacts
            await self.save_artifacts(context, result)
            
            logger.info(f"Generated {len(result.qa_pairs)} Q&A pairs in {processing_time:.2f} seconds")
            
        except Exception as e:
            logger.error(f"Q&A generation failed: {str(e)}")
            raise
            
    async def save_artifacts(self, context: PipelineContext, result: QAResult) -> None:
        """Save Q&A generation artifacts."""
        # Save Q&A pairs as JSON
        qa_data = {
            "qa_pairs": [qa.to_dict() for qa in result.qa_pairs]
        }
        await context.save_artifact(
            "qa_pairs.json",
            json.dumps(qa_data, indent=2)
        )
        
        # Save readable text Q&A
        text_content = []
        for i, qa in enumerate(result.qa_pairs, 1):
            if isinstance(qa, MultipleChoiceQuestion):
                text_content.extend([
                    f"Q{i}: {qa.question}",
                    *[f"{chr(65+j)}. {opt.answer}" for j, opt in enumerate(qa.options)],
                    f"Correct: {next(opt.answer for opt in qa.options if opt.is_correct)}",
                    ""
                ])
            else:
                text_content.extend([
                    f"Q{i}: {qa.question}",
                    f"A: {qa.expected_answer}",
                    ""
                ])
        await context.save_artifact(
            "qa_pairs.txt",
            "\n".join(text_content)
        )

    # Pure functions for QA generation
    async def generate_qa_for_text(self, context: PipelineContext, text: str, title: Optional[str] = None) -> List[Question]:
        """Generate Q&A pairs for a text segment."""
        if not text:
            return []

        prompt = f"""You are an expert question generator designed to help learners recall and apply concepts.
    Your goal is to produce quiz questions that cover a variety of learning objectives:
    - Basic recall
    - Conceptual understanding
    - Application/scenario-based
    - Reflection prompts (open-ended)

    For the following content{f' from section "{title}"' if title else ''}, generate 4 questions:
    - 3 multiple-choice questions with 4 options each
    - 1 free-response question

    Content: {text}

    Return your response as a JSON array of questions. Each question must follow this format:

    For multiple-choice questions:
    {{
        "type": "MULTIPLE_CHOICE",
        "question": "string",
        "options": [
            {{
                "answer": "string",
                "isCorrect": boolean,
                "explanation": "string"
            }}
        ]
    }}

    For free-response questions:
    {{
        "type": "FREE_RESPONSE",
        "question": "string",
        "expectedAnswer": "string"
    }}"""

        try:
            # Make API call without shield to reduce overhead
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in generating educational questions. Return your response as a JSON array of questions."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            if response and "content" in response:
                try:
                    parsed_response = json.loads(response["content"])
                    # Handle both array and object responses
                    qa_items = parsed_response if isinstance(parsed_response, list) else parsed_response.get("questions", [])
                    
                    if not qa_items:
                        return []
                    
                    questions: List[Question] = []
                    for qa in qa_items:
                        if qa['type'] == 'MULTIPLE_CHOICE':
                            questions.append(MultipleChoiceQuestion(
                                type='MULTIPLE_CHOICE',
                                question=qa['question'],
                                chapter_title=title,
                                options=[
                                    Option(
                                        answer=opt['answer'],
                                        is_correct=opt['isCorrect'],
                                        explanation=opt['explanation']
                                    )
                                    for opt in qa['options']
                                ]
                            ))
                        elif qa['type'] == 'FREE_RESPONSE':
                            questions.append(FreeResponseQuestion(
                                type='FREE_RESPONSE',
                                question=qa['question'],
                                chapter_title=title,
                                expected_answer=qa['expectedAnswer']
                            ))
                    
                    return questions
                    
                except (json.JSONDecodeError, KeyError):
                    return []
            return []
            
        except Exception as e:
            logging.error(f"Failed to generate Q&A for text{f' in section {title}' if title else ''}: {e}")
            return []

    async def create_mock_qa(self, config: QAConfig) -> QAResult:
        """Create mock Q&A data for testing."""
        questions = [
            MultipleChoiceQuestion(
                type="MULTIPLE_CHOICE",
                question="What is the main topic of this mock content?",
                options=[
                    Option("Mock Topic A", True, "This is the correct answer"),
                    Option("Mock Topic B", False, "This is incorrect"),
                    Option("Mock Topic C", False, "This is incorrect")
                ]
            ),
            FreeResponseQuestion(
                type="FREE_RESPONSE",
                question="Explain the significance of this mock content.",
                expected_answer="This is a mock model answer explaining the significance."
            )
        ]
        
        metadata = {
            "source": "mock",
            "timestamp": time.time(),
            "question_count": len(questions),
            "difficulty": "medium"
        }
        
        return QAResult(qa_pairs=questions, metadata=metadata)

    async def process_content(self, context: PipelineContext, config: QAConfig, existing_qa: List[Question]) -> QAResult:
        """Process content to generate Q&A pairs with parallel processing and partial success handling."""
        all_questions = []
        metadata = {
            "total_sections": 0,
            "processed_sections": 0,
            "errors": []
        }

        try:
            if config.chapters:
                metadata["total_sections"] = len(config.chapters)
                # Process chapters concurrently with semaphore to limit concurrent tasks
                # Increase concurrency limit to improve performance
                sem = asyncio.Semaphore(5)  # Increased from 3 to 5 for better throughput
                tasks = []
                
                async def process_chapter_with_semaphore(chapter: Dict[str, Any]) -> None:
                    chapter_title = chapter.get('title', '')
                    chapter_start = chapter.get('start', None)
                    
                    # Skip if we already have Q&A pairs for this chapter
                    if any(qa.chapter_title == chapter_title for qa in existing_qa):
                        return
                    
                    try:
                        async with sem:
                            logger.info(f"Processing chapter: {chapter_title}")
                            chapter_questions = await asyncio.wait_for(
                                self.generate_qa_for_text(context, chapter['text'], chapter_title),
                                timeout=180  # Increased timeout per chapter for complex content (from 120 to 180)
                            )
                            
                            # Add chapter start time to questions if available
                            if chapter_questions and chapter_start is not None:
                                for question in chapter_questions:
                                    if isinstance(question, MultipleChoiceQuestion):
                                        question.chapter_start = float(chapter_start)
                                    elif isinstance(question, FreeResponseQuestion):
                                        question.chapter_start = float(chapter_start)
                            
                            if chapter_questions:
                                all_questions.extend(chapter_questions)
                                metadata["processed_sections"] += 1
                    except asyncio.TimeoutError:
                        logger.warning(f"Q&A generation timed out for chapter: {chapter_title}")
                        metadata["errors"].append(f"Timeout: {chapter_title}")
                    except asyncio.CancelledError:
                        logger.warning(f"Chapter {chapter_title} processing cancelled")
                        raise
                    except Exception as e:
                        logger.error(f"Error generating Q&A for chapter {chapter_title}: {str(e)}")
                        metadata["errors"].append(f"Error in {chapter_title}: {str(e)}")
                
                # Create tasks for each chapter
                tasks = [asyncio.create_task(process_chapter_with_semaphore(chapter)) for chapter in config.chapters]
                
                # Wait for all tasks with timeout
                done, pending = await asyncio.wait(
                    tasks,
                    timeout=max(300, 90 * len(config.chapters)),  # Generous timeout
                    return_when=asyncio.ALL_COMPLETED
                )
                
                # Cancel any pending coroutines
                if pending:
                    logger.warning(f"{len(pending)} chapter processing tasks timed out")
                    for task in pending:
                        task.cancel()
                    # Wait for cancellation to complete
                    await asyncio.gather(*pending, return_exceptions=True)
            else:
                metadata["total_sections"] = 1
                # Process the entire transcript with timeout
                try:
                    questions = await asyncio.wait_for(
                        self.generate_qa_for_text(context, config.transcript),
                        timeout=300  # Increased timeout for full transcript processing (from 180 to 300)
                    )
                    if questions:
                        all_questions.extend(questions)
                        metadata["processed_sections"] = 1
                except asyncio.TimeoutError:
                    logger.warning("Q&A generation timed out for full transcript")
                    metadata["errors"].append("Timeout: full transcript")
                except Exception as e:
                    logger.error(f"Error generating Q&A for transcript: {str(e)}")
                    metadata["errors"].append(f"Error: {str(e)}")

            # Return partial results if any questions were generated
            if all_questions:
                metadata["success"] = True
                metadata["questions_generated"] = len(all_questions)
                return QAResult(qa_pairs=all_questions, metadata=metadata)
            else:
                metadata["success"] = False
                return QAResult(
                    qa_pairs=[],
                    metadata={
                        **metadata,
                        "error": "No questions could be generated"
                    }
                )
        except Exception as e:
            logger.error(f"Q&A generation failed: {str(e)}")
            raise

    def update_context(self, result: QAResult) -> Dict[str, Any]:
        """Update context with QA results."""
        return {
            "qa_pairs": [
                {
                    "type": qa.type,
                    "question": qa.question,
                    "chapter_title": qa.chapter_title,
                    "chapter_start": qa.chapter_start,
                    **(
                        {"options": [
                            {
                                "answer": opt.answer,
                                "isCorrect": opt.is_correct,
                                "explanation": opt.explanation
                            }
                            for opt in qa.options
                        ]} if isinstance(qa, MultipleChoiceQuestion) else
                        {"expectedAnswer": qa.expected_answer}
                    )
                }
                for qa in result.qa_pairs
            ]
        }