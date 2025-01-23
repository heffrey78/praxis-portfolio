from typing import Dict, Any, List, Protocol
from dataclasses import dataclass, field
import json
import logging
import asyncio
from ..plugin_base import PluginBase
from ..context import AVCTContext
from ..openai_client import OpenAIClient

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
async def generate_overview_summary(client: OpenAIClient, transcript: str) -> str:
    """Generate a high-level overview of the content."""
    prompt = f"""Create a high-level overview of this content that captures its essence in 2-3 paragraphs.
Focus on the main purpose, key themes, and overall significance.

Content:
{transcript}"""

    try:
        response = await client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that creates clear content overviews."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        
        if response and "content" in response:
            return response["content"].strip()
        return ""
        
    except Exception as e:
        logging.error(f"Failed to generate overview summary: {e}")
        return ""

async def generate_key_points(client: OpenAIClient, transcript: str) -> List[str]:
    """Extract key points from the content."""
    prompt = f"""Extract 5-7 key points that capture the most important aspects of this content.
Each point should be a clear, standalone statement.

Content:
{transcript}"""

    try:
        response = await client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that identifies key points in content."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        
        if response and "content" in response:
            # Split into lines and clean up
            points = [p.strip().lstrip('•-*').strip() for p in response["content"].split('\n')]
            # Filter out empty lines
            return [p for p in points if p]
        return []
        
    except Exception as e:
        logging.error(f"Failed to generate key points: {e}")
        return []

async def generate_key_questions(client: OpenAIClient, transcript: str) -> List[str]:
    """Generate key questions raised by the content."""
    prompt = f"""Generate 3-5 thought-provoking questions that this content raises or addresses.
Questions should:
- Encourage critical thinking
- Address core concepts
- Highlight important implications

Content:
{transcript}"""

    try:
        response = await client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that generates insightful questions about content."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        
        if response and "content" in response:
            # Split into lines and clean up
            questions = [q.strip().lstrip('•-*?').strip() + '?' for q in response["content"].split('\n')]
            # Filter out empty lines
            return [q for q in questions if q and len(q) > 1]
        return []
        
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
        generate_overview_summary(client, config.transcript),
        generate_key_points(client, config.transcript),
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