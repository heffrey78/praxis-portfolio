from typing import Dict, Any, List, Protocol, Literal, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
from avct.core.openai_client import OpenAIClient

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

@dataclass
class MultipleChoiceQuestion:
    type: Literal["MULTIPLE_CHOICE"]
    question: str
    chapter_title: Optional[str] = None
    chapter_start: Optional[float] = None
    options: List[Option] = field(default_factory=list)

@dataclass
class FreeResponseQuestion:
    type: Literal["FREE_RESPONSE"]
    question: str
    chapter_title: Optional[str] = None
    chapter_start: Optional[float] = None
    expected_answer: str = ""

Question = MultipleChoiceQuestion | FreeResponseQuestion

@dataclass
class QAResult:
    qa_pairs: List[Question]
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for QA generators
class ContentQAGenerator(Protocol):
    async def generate_qa(self, config: QAConfig) -> QAResult: ...

# Pure functions for QA generation
async def generate_qa_for_text(client: OpenAIClient, text: str, title: Optional[str] = None) -> List[Question]:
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
        response = await client.chat(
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

def create_mock_qa(config: QAConfig) -> QAResult:
    """Create mock Q&A pairs for testing."""
    questions = []
    
    if config.chapters:
        # Create mock questions for each chapter
        for chapter in config.chapters:
            questions.extend([
                MultipleChoiceQuestion(
                    type='MULTIPLE_CHOICE',
                    question=f"Mock multiple choice question for {chapter['title']}?",
                    chapter_title=chapter['title'],
                    chapter_start=chapter.get('start', 0),
                    options=[
                        Option(
                            answer="Correct answer",
                            is_correct=True,
                            explanation="This is the right answer"
                        ),
                        Option(
                            answer="Wrong answer 1",
                            is_correct=False,
                            explanation="This is incorrect"
                        ),
                        Option(
                            answer="Wrong answer 2",
                            is_correct=False,
                            explanation="This is also incorrect"
                        ),
                        Option(
                            answer="Wrong answer 3",
                            is_correct=False,
                            explanation="This is wrong too"
                        )
                    ]
                ),
                FreeResponseQuestion(
                    type='FREE_RESPONSE',
                    question=f"Mock free response question for {chapter['title']}?",
                    chapter_title=chapter['title'],
                    chapter_start=chapter.get('start', 0),
                    expected_answer="This is what we expect as an answer"
                )
            ])
    else:
        # Create mock questions for the whole text
        questions.extend([
            MultipleChoiceQuestion(
                type='MULTIPLE_CHOICE',
                question="Mock multiple choice question?",
                options=[
                    Option(
                        answer="Correct answer",
                        is_correct=True,
                        explanation="This is the right answer"
                    ),
                    Option(
                        answer="Wrong answer 1",
                        is_correct=False,
                        explanation="This is incorrect"
                    ),
                    Option(
                        answer="Wrong answer 2",
                        is_correct=False,
                        explanation="This is also incorrect"
                    ),
                    Option(
                        answer="Wrong answer 3",
                        is_correct=False,
                        explanation="This is wrong too"
                    )
                ]
            ),
            FreeResponseQuestion(
                type='FREE_RESPONSE',
                question="Mock free response question?",
                expected_answer="This is what we expect as an answer"
            )
        ])
    
    return QAResult(qa_pairs=questions)

async def process_content(client: OpenAIClient, config: QAConfig, existing_qa: List[Question]) -> List[Question]:
    """Process content to generate Q&A pairs."""
    if config.chapters:
        # Process each chapter in parallel
        tasks = []
        for chapter in config.chapters:
            # Skip if we already have Q&A pairs for this chapter
            chapter_title = chapter.get('title', '')
            if any(qa.chapter_title == chapter_title for qa in existing_qa):
                continue
            
            tasks.append(generate_qa_for_text(client, chapter['text'], chapter_title))
        
        if not tasks:
            return []
            
        # Run all tasks concurrently
        results = await asyncio.gather(*tasks)
        # Flatten results list and filter out empty results
        return [qa for chapter_qas in results for qa in chapter_qas if qa]
    else:
        # Process the entire transcript as one unit
        return await generate_qa_for_text(client, config.transcript)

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

def save_artifacts(context: AVCTContext, result: QAResult) -> None:
    """Save QA artifacts to files."""
    # Save JSON format
    qa_data = update_context(result)["qa_pairs"]
    context.save_artifact("qa_pairs.json", json.dumps(qa_data, indent=2))
    
    # Save text format for easier reading
    text_content = []
    for i, qa in enumerate(result.qa_pairs, 1):
        text_content.append(f"\nQ{i}. {qa.question}")
        if isinstance(qa, MultipleChoiceQuestion):
            for j, opt in enumerate(['A', 'B', 'C', 'D']):
                text_content.append(f"{opt}. {qa.options[j].answer}")
                if qa.options[j].is_correct:
                    text_content.append(f"   ✓ Correct: {qa.options[j].explanation}")
                else:
                    text_content.append(f"   ✗ {qa.options[j].explanation}")
        else:
            text_content.append(f"Expected Answer: {qa.expected_answer}")
    
    context.save_artifact("qa_pairs.txt", "\n".join(text_content))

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

    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        temperature: float = 0.3,
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.temperature = temperature
        self.mock_mode = mock_mode
        
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.temperature = config.get("temperature", self.temperature)
            
    async def run(self, context: AVCTContext) -> None:
        """Run the content QA plugin."""
        if "transcript" not in context:
            raise ValueError("No transcript found in context")
            
        transcript = context["transcript"]
        if not transcript:
            logger.warning("Empty transcript provided")
            return

        config = QAConfig(
            transcript=transcript,
            chapters=context.get("chapters"),
            output_dir=context.artifacts_dir,
            temperature=self.temperature
        )

        try:
            logger.info("Starting Q&A generation")
            
            # Get existing QA pairs from context if any
            existing_qa = context.get("qa_pairs", [])
            
            result = QAResult(qa_pairs=[])
            if self.mock_mode:
                result = create_mock_qa(config)
            else:
                if not self.openai_client:
                    raise ValueError("OpenAI client not provided")
                    
                # Process content
                new_qa = await process_content(
                    self.openai_client,
                    config,
                    existing_qa
                )
                result = QAResult(qa_pairs=existing_qa + new_qa)
            
            # Update context with results
            context.update(update_context(result))
            
            # Save artifacts
            save_artifacts(context, result)
            
            logger.info(f"Generated {len(result.qa_pairs)} Q&A pairs")
            
        except Exception as e:
            logger.error(f"Failed to generate Q&A: {str(e)}")
            raise

async def generate_qa_pairs(client: OpenAIClient, transcript: str) -> List[Dict[str, str]]:
    """Generate Q&A pairs from the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a skilled content analyzer. Generate insightful Q&A pairs from the content."},
                {"role": "user", "content": f"Please generate 3-5 Q&A pairs from this transcript. Return them in a JSON array format:\n\n{transcript}"}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []
            
        return json.loads(response["content"])["qa_pairs"]
    except Exception as e:
        logging.error(f"Failed to generate Q&A pairs: {e}")
        return []
