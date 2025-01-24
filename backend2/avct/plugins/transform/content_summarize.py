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

@dataclass
class ContentSummarizePluginConfig:
    temperature: float = 0.3
    max_points: int = 7
    max_themes: int = 5
    mock_mode: bool = False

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
    
    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config: Dict[str, Any] = None
    ):
        super().__init__(openai_client, artifact_manager, config)
        config = config or {}
        self.cfg = ContentSummarizePluginConfig(
            temperature=config.get("temperature", 0.3),
            max_points=config.get("max_points", 7),
            max_themes=config.get("max_themes", 5),
            mock_mode=config.get("mock_mode", False)
        )

    async def run(self, context: AVCTContext) -> None:
        if "transcript" not in context:
            raise ValueError("No transcript provided")

        config = SummarizeConfig(
            transcript=context["transcript"],
            output_dir=context.artifacts_dir,
            temperature=self.cfg.temperature,
            max_points=self.cfg.max_points,
            max_themes=self.cfg.max_themes
        )

        try:
            logger.info("Starting content summarization...")
            result = (
                create_mock_summary(config) if self.cfg.mock_mode
                else await summarize_content(self.openai_client, config)
            )

            # Update context with results
            context.update(update_context(result))

            # Save artifacts
            save_artifacts(context, result)
            
            logger.info("Content summarization completed successfully")

        except Exception as e:
            logger.error(f"Content summarization failed: {str(e)}")
            raise
