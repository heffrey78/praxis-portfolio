from typing import Dict, Any, List, Protocol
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
class OverviewConfig:
    transcript: str
    output_dir: str
    temperature: float = 0.3

@dataclass
class OverviewResult:
    overview: str
    key_points: List[str]
    key_questions: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for overview generators
class ContentOverviewer(Protocol):
    async def generate_overview(self, config: OverviewConfig) -> OverviewResult: 
        """Generate content overview."""
        ...

# Pure functions for overview generation
async def generate_summary(client: OpenAIClient, transcript: str) -> str:
    """Generate a concise overview summary of the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a concise and accurate summarizer. Provide a clear, high-level overview of the content."},
                {"role": "user", "content": f"Please provide a concise overview summary of this transcript:\n\n{transcript}"}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return ""
            
        return json.loads(response["content"])["summary"]
    except Exception as e:
        logging.error(f"Failed to generate summary: {e}")
        return ""

async def extract_key_points(client: OpenAIClient, transcript: str) -> List[str]:
    """Extract key points from the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a precise content analyzer. Extract the most important points from the content."},
                {"role": "user", "content": f"Please extract 3-5 key points from this transcript. Return them in a JSON array format:\n\n{transcript}"}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []
            
        return json.loads(response["content"])["key_points"]
    except Exception as e:
        logging.error(f"Failed to extract key points: {e}")
        return []

async def generate_key_questions(client: OpenAIClient, transcript: str) -> List[str]:
    """Generate key questions that the content answers."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a skilled content analyzer. Generate key questions that this content answers."},
                {"role": "user", "content": f"Please generate 2-3 key questions that this content answers. Return them in a JSON array format:\n\n{transcript}"}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []
            
        return json.loads(response["content"])["questions"]
    except Exception as e:
        logging.error(f"Failed to generate key questions: {e}")
        return []

def create_mock_overview(config: OverviewConfig) -> OverviewResult:
    """Create mock overview data for testing."""
    return OverviewResult(
        overview="This is a mock overview of the content that spans multiple paragraphs to provide a high-level understanding.",
        key_points=[
            "First key point about the content",
            "Second important observation",
            "Third significant insight"
        ],
        key_questions=[
            "What are the main implications?",
            "How does this relate to other topics?",
            "What future developments might we expect?"
        ]
    )

async def generate_overview(client: OpenAIClient, config: OverviewConfig) -> OverviewResult:
    """Generate complete content overview."""
    overview_summary, key_points, key_questions = await asyncio.gather(
        generate_summary(client, config.transcript),
        extract_key_points(client, config.transcript),
        generate_key_questions(client, config.transcript)
    )
    
    return OverviewResult(
        overview=overview_summary,
        key_points=key_points,
        key_questions=key_questions
    )

def update_context(result: OverviewResult) -> Dict[str, Any]:
    """Update context with overview results."""
    return {
        "overview": {
            "overview": result.overview,
            "key_points": result.key_points,
            "key_questions": result.key_questions,
            "metadata": result.metadata
        }
    }

class ContentOverviewPlugin(PluginBase):
    """Plugin for generating high-level content overviews using OpenAI.
    
    Requirements:
        - transcript: Text content to analyze
        
    Outputs:
        - overview: Dictionary containing:
            - overview: High-level overview of the content
            - key_points: List of main points
            - key_questions: List of questions the content answers
            - metadata: Processing metadata
        
    Config Options:
        - temperature: Temperature for OpenAI API calls (default: 0.3)
        - mock_mode: If True, returns mock overview instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["overview"]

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
        """Run the content overview plugin."""
        if "transcript" not in context:
            raise ValueError("No transcript found in context")
            
        transcript = context["transcript"]
        if not transcript:
            logger.warning("Empty transcript provided")
            return

        config = OverviewConfig(
            transcript=transcript,
            output_dir=context.artifacts_dir,
            temperature=self.temperature
        )

        try:
            logger.info("Starting content overview generation")
            
            result = (
                create_mock_overview(config) if self.mock_mode
                else await generate_overview(self.openai_client, config)
            )
            
            if not result.overview:
                logger.warning("No overview content generated")
                return
                
            # Update context with results
            context.update(update_context(result))
            
            # Save overview data as JSON
            context.save_artifact(
                "overview.json",
                json.dumps(update_context(result)["overview"], indent=2)
            )
            
            # Save human-readable format
            text_content = [
                "Content Overview",
                "=" * 80,
                "\nOverview:",
                result.overview,
                "\nKey Points:",
                *[f"• {point}" for point in result.key_points],
                "\nKey Questions:",
                *[f"• {question}" for question in result.key_questions],
                "\n" + "=" * 80
            ]
            
            context.save_artifact(
                "overview.txt",
                "\n".join(text_content)
            )
            
            logger.info(
                f"Generated overview with {len(result.key_points)} key points and "
                f"{len(result.key_questions)} key questions"
            )
            
        except Exception as e:
            logger.error(f"Failed to generate overview: {str(e)}")
            raise 