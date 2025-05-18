import json
import logging
import time
import asyncio
from typing import Dict, Any, List, Optional

from src.core.context import PipelineContext
from src.plugins.transform.content_qa.types import (
    QAConfig,
    QAResult,
    Option,
    MultipleChoiceQuestion,
    FreeResponseQuestion,
    Question
)

logger = logging.getLogger(__name__)

async def create_mock_qa(config: QAConfig) -> QAResult:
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

async def generate_qa_for_text(context: PipelineContext, text: str, plugin, title: Optional[str] = None, model_name: Optional[str] = None) -> List[Question]:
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
        response = await plugin.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in generating educational questions. Return your response as a JSON array of questions."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
            model_name=model_name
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
                
            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"Failed to parse response: {e}")
                return []
        return []
        
    except Exception as e:
        logger.error(f"Failed to generate Q&A for text{f' in section {title}' if title else ''}: {e}")
        return []

async def process_content(context: PipelineContext, config: QAConfig, plugin, existing_qa: List[Question]) -> QAResult:
    """Process content to generate Q&A pairs with parallel processing and partial success handling."""
    all_questions = []
    metadata = {
        "total_sections": 0,
        "processed_sections": 0,
        "errors": []
    }

    try:
        if config.chapters:
            logger.info(f"Processing content with {len(config.chapters)} chapters")
            metadata["total_sections"] = len(config.chapters)
            # Process chapters concurrently with semaphore to limit concurrent tasks
            sem = asyncio.Semaphore(5)  # Increased from 3 to 5 for better throughput
            tasks = []
            
            async def process_chapter_with_semaphore(chapter: Dict[str, Any]) -> None:
                chapter_title = chapter.get('title', '')
                chapter_start = chapter.get('start', None)
                chapter_text = chapter.get('text', '')
                
                logger.info(f"Processing chapter '{chapter_title}' with {len(chapter_text)} chars of text")
                
                # Skip if we already have Q&A pairs for this chapter
                if any(qa.chapter_title == chapter_title for qa in existing_qa):
                    logger.info(f"Skipping chapter '{chapter_title}' as it already has Q&A pairs")
                    return
                
                try:
                    async with sem:
                        logger.info(f"Starting Q&A generation for chapter: {chapter_title}")
                        
                        # Skip if chapter text is empty
                        if not chapter_text:
                            logger.warning(f"Chapter '{chapter_title}' has empty text, skipping")
                            metadata["errors"].append(f"Empty text in chapter: {chapter_title}")
                            return
                            
                        chapter_questions = await asyncio.wait_for(
                            generate_qa_for_text(context, chapter_text, plugin, chapter_title, model_name=config.model),
                            timeout=180  # Increased timeout per chapter for complex content (from 120 to 180)
                        )
                        
                        logger.info(f"Generated {len(chapter_questions)} questions for chapter '{chapter_title}'")
                        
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
            logger.info(f"Creating {len(config.chapters)} tasks for chapter processing")
            tasks = [asyncio.create_task(process_chapter_with_semaphore(chapter)) for chapter in config.chapters]
            
            # Wait for all tasks with timeout
            logger.info(f"Waiting for {len(tasks)} chapter processing tasks to complete")
            done, pending = await asyncio.wait(
                tasks,
                timeout=max(300, 90 * len(config.chapters)),  # Generous timeout
                return_when=asyncio.ALL_COMPLETED
            )
            
            logger.info(f"Completed {len(done)} of {len(tasks)} chapter processing tasks")
            
            # Cancel any pending coroutines
            if pending:
                logger.warning(f"{len(pending)} chapter processing tasks timed out")
                for task in pending:
                    task.cancel()
                # Wait for cancellation to complete
                await asyncio.gather(*pending, return_exceptions=True)
        else:
            logger.info("No chapters provided, processing entire transcript")
            metadata["total_sections"] = 1
            # Process the entire transcript with timeout
            try:
                logger.info(f"Starting Q&A generation for full transcript ({len(config.transcript)} chars)")
                questions = await asyncio.wait_for(
                    generate_qa_for_text(context, config.transcript, plugin, model_name=config.model),
                    timeout=300  # Increased timeout for full transcript processing (from 180 to 300)
                )
                logger.info(f"Generated {len(questions) if questions else 0} questions for full transcript")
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
            logger.info(f"Returning {len(all_questions)} Q&A pairs across {metadata['processed_sections']} sections")
            metadata["success"] = True
            metadata["questions_generated"] = len(all_questions)
            return QAResult(qa_pairs=all_questions, metadata=metadata)
        else:
            logger.warning("No Q&A pairs were generated")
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

async def save_artifacts(context: PipelineContext, result: QAResult) -> None:
    """Save Q&A generation artifacts."""
    # Save Q&A pairs as JSON
    qa_data = {
        "qa_pairs": [qa.to_dict() for qa in result.qa_pairs]
    }
    await context.save_artifact(
        "qa_pairs.json",
        json.dumps(qa_data, indent=2),
        subdir="json"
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
        "\n".join(text_content),
        subdir="text"
    )

def update_context(result: QAResult) -> Dict[str, Any]:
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