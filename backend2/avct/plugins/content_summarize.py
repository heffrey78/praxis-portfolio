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
class SummarizeConfig:
    transcript: str
    output_dir: str
    temperature: float = 0.3
    max_points: int = 7
    max_themes: int = 5

@dataclass
class Theme:
    title: str
    description: str
    key_terms: List[str]

@dataclass
class SummarizeResult:
    summary: str
    key_points: List[str]
    themes: List[Theme]
    metadata: Dict[str, Any] = field(default_factory=dict)

# Protocol for summarizers
class ContentSummarizer(Protocol):
    async def summarize(self, config: SummarizeConfig) -> SummarizeResult: 
        """Generate content summary."""
        ...

# Pure functions for summarization
async def generate_summary(client: OpenAIClient, config: SummarizeConfig) -> str:
    """Generate a concise summary of the transcript."""
    prompt = f"""Analyze this transcript and provide a clear, concise summary that captures the main points and key takeaways.
Focus on the most important information and maintain a neutral, informative tone.

Transcript:
{config.transcript}"""

    try:
        response = await client.achat(
            messages=[
                {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in content summarization."},
                {"role": "user", "content": prompt}
            ],
            temperature=config.temperature
        )
        
        if response and "content" in response:
            return response["content"].strip()
        return ""
        
    except Exception as e:
        logging.error(f"Failed to generate summary: {e}")
        return ""

async def generate_key_points(client: OpenAIClient, config: SummarizeConfig) -> List[str]:
    """Extract key points from the transcript."""
    prompt = f"""Analyze this transcript and extract the most important key points.
Each key point should be a clear, standalone statement that captures a significant idea or fact.
Limit to {config.max_points} key points.

Transcript:
{config.transcript}"""

    try:
        response = await client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that extracts key points from content."},
                {"role": "user", "content": prompt}
            ],
            temperature=config.temperature
        )
        
        if response and "content" in response:
            # Split into lines and clean up
            points = [p.strip().lstrip('•-*').strip() for p in response["content"].split('\n')]
            # Filter out empty lines and limit to max_points
            return [p for p in points if p][:config.max_points]
        return []
        
    except Exception as e:
        logging.error(f"Failed to generate key points: {e}")
        return []

async def generate_themes(client: OpenAIClient, config: SummarizeConfig) -> List[Theme]:
    """Identify main themes in the transcript."""
    prompt = f"""Analyze this transcript and identify the main themes or topics discussed.
For each theme, provide:
1. A short title (2-3 words)
2. A brief description (1-2 sentences)
3. Key terms or concepts associated with this theme

Limit to {config.max_themes} main themes.
Format as JSON array.

Transcript:
{config.transcript}"""

    try:
        response = await client.achat(
            messages=[
                {"role": "system", "content": "You are a precise assistant that identifies themes in content. Return only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=config.temperature,
            response_format={"type": "json_object"}
        )
        
        if response and "content" in response:
            try:
                themes_data = json.loads(response["content"])
                if isinstance(themes_data, dict) and "themes" in themes_data:
                    themes_data = themes_data["themes"]
                elif not isinstance(themes_data, list):
                    return []
                
                # Limit to max_themes
                themes_data = themes_data[:config.max_themes]
                
                return [
                    Theme(
                        title=t["title"],
                        description=t["description"],
                        key_terms=t.get("key_terms", [])
                    )
                    for t in themes_data
                ]
            except json.JSONDecodeError:
                return []
        return []
        
    except Exception as e:
        logging.error(f"Failed to generate themes: {e}")
        return []

def create_mock_summary(config: SummarizeConfig) -> SummarizeResult:
    """Create mock summary data for testing."""
    return SummarizeResult(
        summary="This is a mock summary of the content.",
        key_points=[
            "First key point about the content",
            "Second important point to note",
            "Third significant observation"
        ],
        themes=[
            Theme(
                title="Main Topic",
                description="Description of the main topic",
                key_terms=["term1", "term2"]
            ),
            Theme(
                title="Secondary Theme",
                description="Description of the secondary theme",
                key_terms=["term3", "term4"]
            )
        ]
    )

async def summarize_content(client: OpenAIClient, config: SummarizeConfig) -> SummarizeResult:
    """Generate complete content summary."""
    summary, key_points, themes = await asyncio.gather(
        generate_summary(client, config),
        generate_key_points(client, config),
        generate_themes(client, config)
    )
    
    return SummarizeResult(
        summary=summary,
        key_points=key_points,
        themes=themes,
        metadata={
            "temperature": config.temperature,
            "max_points": config.max_points,
            "max_themes": config.max_themes
        }
    )

def update_context(result: SummarizeResult) -> Dict[str, Any]:
    """Update context with summary results."""
    return {
        "summary": {
            "summary": result.summary,
            "key_points": result.key_points,
            "themes": [
                {
                    "title": t.title,
                    "description": t.description,
                    "key_terms": t.key_terms
                }
                for t in result.themes
            ],
            "metadata": result.metadata
        }
    }

def save_artifacts(context: AVCTContext, result: SummarizeResult) -> None:
    """Save summary artifacts to files."""
    # Save JSON format
    summary_data = {
        "summary": result.summary,
        "key_points": result.key_points,
        "themes": [
            {
                "title": t.title,
                "description": t.description,
                "key_terms": t.key_terms
            }
            for t in result.themes
        ]
    }
    context.save_artifact("summary.json", json.dumps(summary_data, indent=2))
    
    # Save text format
    text_content = f"""Summary:
{result.summary}

Key Points:
{"".join(f"• {point}\n" for point in result.key_points)}

Main Themes:
{"".join(f"• {theme.title}: {theme.description}\n" for theme in result.themes)}"""
    context.save_artifact("summary.txt", text_content)

class ContentSummarizePlugin(PluginBase):
    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        temperature: float = 0.3,
        max_points: int = 7,
        max_themes: int = 5,
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.temperature = temperature
        self.max_points = max_points
        self.max_themes = max_themes
        self.mock_mode = mock_mode
        
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.temperature = config.get("temperature", self.temperature)
            self.max_points = config.get("max_points", self.max_points)
            self.max_themes = config.get("max_themes", self.max_themes)
            
    async def run(self, context: AVCTContext) -> None:
        """Run the content summarization plugin."""
        if "transcript" not in context:
            raise ValueError("No transcript found in context")
            
        transcript = context["transcript"]
        if not transcript:
            logger.warning("Empty transcript provided")
            return

        config = SummarizeConfig(
            transcript=transcript,
            output_dir=context.artifacts_dir,
            temperature=self.temperature,
            max_points=self.max_points,
            max_themes=self.max_themes
        )

        try:
            logger.info("Starting content summarization")
            
            result = (
                create_mock_summary(config) if self.mock_mode
                else await summarize_content(self.openai_client, config)
            )
            
            if not result.summary:
                logger.warning("No summary content generated")
                return
                
            # Update context with results
            context.update(update_context(result))
            
            # Save summary data as JSON
            context.save_artifact(
                "summary.json",
                json.dumps(update_context(result)["summary"], indent=2)
            )
            
            # Save human-readable format
            text_content = [
                "Content Summary",
                "=" * 80,
                "\nSummary:",
                result.summary,
                "\nKey Points:",
                *[f"• {point}" for point in result.key_points],
                "\nMain Themes:",
                *[
                    f"\n{i+1}. {theme.title}\n"
                    f"   Description: {theme.description}\n"
                    f"   Key Terms: {', '.join(theme.key_terms)}"
                    for i, theme in enumerate(result.themes)
                ],
                "\n" + "=" * 80
            ]
            
            context.save_artifact(
                "summary.txt",
                "\n".join(text_content)
            )
            
            logger.info(
                f"Generated summary with {len(result.key_points)} key points and "
                f"{len(result.themes)} themes"
            )
            
        except Exception as e:
            logger.error(f"Failed to summarize content: {str(e)}")
            raise
