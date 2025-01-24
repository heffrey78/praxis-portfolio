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
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the summary."},
                {"role": "user", "content": f"Please provide a concise summary of this transcript:\n\n{config.transcript}"}
            ],
            temperature=config.temperature,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return ""
            
        return json.loads(response["content"])["summary"]
    except Exception as e:
        logging.error(f"Failed to generate summary: {e}")
        return ""

async def generate_key_points(client: OpenAIClient, config: SummarizeConfig) -> List[str]:
    """Extract key points from the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with a 'key_points' array containing the important points."},
                {"role": "user", "content": f"Please extract {config.max_points} key points from this transcript:\n\n{config.transcript}"}
            ],
            temperature=config.temperature,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []
            
        return json.loads(response["content"])["key_points"]
    except Exception as e:
        logging.error(f"Failed to extract key points: {e}")
        return []

async def generate_themes(client: OpenAIClient, config: SummarizeConfig) -> List[Theme]:
    """Identify main themes in the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a skilled content analyzer. Return your response as a JSON object with a 'themes' array, where each theme has 'title', 'description', and 'key_terms' fields."},
                {"role": "user", "content": f"Please identify {config.max_themes} main themes from this transcript:\n\n{config.transcript}"}
            ],
            temperature=config.temperature,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []
            
        themes_data = json.loads(response["content"])["themes"]
        return [Theme(
            title=t["title"],
            description=t["description"],
            key_terms=t.get("key_terms", [])
        ) for t in themes_data]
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
    """Plugin for generating content summaries using OpenAI.
    
    Requirements:
        - transcript: Text content to summarize
        
    Outputs:
        - summary: Dictionary containing:
            - summary: Concise summary of the content
            - key_points: List of important points
            - themes: List of main themes with titles and descriptions
            - metadata: Processing metadata
        
    Config Options:
        - temperature: Temperature for OpenAI API calls (default: 0.3)
        - max_points: Maximum number of key points to generate (default: 7)
        - max_themes: Maximum number of themes to identify (default: 5)
        - mock_mode: If True, returns mock summary instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["summary"]
    
    # Default configuration values
    DEFAULT_TEMPERATURE = 0.3
    DEFAULT_MAX_POINTS = 7
    DEFAULT_MAX_THEMES = 5
    
    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        temperature: float = DEFAULT_TEMPERATURE,
        max_points: int = DEFAULT_MAX_POINTS,
        max_themes: int = DEFAULT_MAX_THEMES,
        mock_mode: bool = False
    ):
        """Initialize the plugin.
        
        Args:
            openai_client: OpenAI client for API calls
            artifact_manager: Manager for saving/loading artifacts
            config: Configuration dictionary that overrides constructor parameters
            temperature: Temperature for OpenAI API calls (0.0-1.0)
            max_points: Maximum number of key points to generate
            max_themes: Maximum number of themes to identify
            mock_mode: Whether to use mock data for testing
        """
        super().__init__(openai_client, artifact_manager, config)
        
        # Set initial values from constructor parameters
        self._temperature = temperature
        self._max_points = max_points
        self._max_themes = max_themes
        self._mock_mode = mock_mode
    
    @property
    def temperature(self) -> float:
        """Get the temperature value, preferring config over constructor parameter."""
        return self.get_config("temperature", self._temperature)
    
    @property
    def max_points(self) -> int:
        """Get the max_points value, preferring config over constructor parameter."""
        return self.get_config("max_points", self._max_points)
    
    @property
    def max_themes(self) -> int:
        """Get the max_themes value, preferring config over constructor parameter."""
        return self.get_config("max_themes", self._max_themes)
    
    @property
    def mock_mode(self) -> bool:
        """Get the mock_mode value, preferring config over constructor parameter."""
        return self.get_config("mock_mode", self._mock_mode)
            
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
