from typing import Dict, Any, List, Protocol
from dataclasses import dataclass, field
import json
import logging
import asyncio
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
import time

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
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "description": self.description,
            "key_terms": self.key_terms
        }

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

@dataclass
class ContentSummarizePluginConfig:
    temperature: float = 0.3
    max_points: int = 7
    max_themes: int = 5
    mock_mode: bool = False

class ContentSummarizePlugin(PluginBase):
    """Plugin for generating content summaries using AI.
    
    Requirements:
        - transcript: Text content to summarize
        
    Outputs:
        - summary: Dictionary containing:
            - summary: Concise summary of the content
            - key_points: List of important points
            - themes: List of main themes with titles and descriptions
            - metadata: Processing metadata
        
    Config Options:
        - temperature: Temperature for AI API calls (default: 0.3)
        - max_points: Maximum number of key points to generate (default: 7)
        - max_themes: Maximum number of themes to identify (default: 5)
        - mock_mode: If True, returns mock summary instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["summary"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"transcript"}  # Transcript to summarize
    OUTPUT_TYPES = {"summary", "key_points", "themes"}  # Produces content summary
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "transcript": "Single text transcript to summarize",
        "summary": "Concise summary of the content",
        "key_points": "Main points and takeaways from the content",
        "themes": "Major themes and topics discussed"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = ContentSummarizePluginConfig(
            temperature=config.get("temperature", 0.3),
            max_points=config.get("max_points", 7),
            max_themes=config.get("max_themes", 5),
            mock_mode=config.get("mock_mode", False)
        )

    async def _generate_summary(self, context: PraxisContext) -> str:
        """Generate a concise summary of the transcript."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the summary."},
                    {"role": "user", "content": f"Please provide a concise summary of this transcript:\n\n{context['transcript']}"}
                ],
                temperature=self.cfg.temperature,
                response_format={"type": "json_object"}
            )
            
            if not response or "content" not in response:
                return ""
                
            return json.loads(response["content"])["summary"]
        except Exception as e:
            logging.error(f"Failed to generate summary: {e}")
            return ""

    async def _generate_key_points(self, context: PraxisContext) -> List[str]:
        """Extract key points from the transcript."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with a 'key_points' array containing the important points."},
                    {"role": "user", "content": f"Please extract {self.cfg.max_points} key points from this transcript:\n\n{context['transcript']}"}
                ],
                temperature=self.cfg.temperature,
                response_format={"type": "json_object"}
            )
            
            if not response or "content" not in response:
                return []
                
            return json.loads(response["content"])["key_points"]
        except Exception as e:
            logging.error(f"Failed to extract key points: {e}")
            return []

    async def _generate_themes(self, context: PraxisContext) -> List[Theme]:
        """Identify main themes in the transcript."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a skilled content analyzer. Return your response as a JSON object with a 'themes' array, where each theme has 'title', 'description', and 'key_terms' fields."},
                    {"role": "user", "content": f"Please identify {self.cfg.max_themes} main themes from this transcript:\n\n{context['transcript']}"}
                ],
                temperature=self.cfg.temperature,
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

    async def _run_with_timeout(self, coro, timeout: int, task_name: str):
        """Run a coroutine with timeout and guaranteed cleanup."""
        task = asyncio.create_task(coro)
        
        try:
            return await asyncio.wait_for(task, timeout=timeout)
        except* (asyncio.TimeoutError, Exception) as eg:
            exc = eg.exceptions[0]
            error_type = "timeout" if isinstance(exc, asyncio.TimeoutError) else "error"
            logger.warning(f"{task_name} {error_type} after {timeout}s: {str(exc)}")
            raise
        finally:
            # Ensure task is properly cleaned up even if wait_for raises
            if not task.done():
                task.cancel()
                try:
                    # Shield the cleanup to prevent it from being cancelled
                    await asyncio.shield(asyncio.wait_for(task, timeout=1.0))
                except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                    pass

    async def _summarize_content(self, context: PraxisContext) -> SummarizeResult:
        """Generate complete content summary with partial success handling."""
        summary = ""
        key_points = []
        themes = []
        completion_status = {}

        # Create tasks
        tasks = [
            ("summary", self._run_with_timeout(self._generate_summary(context), 60, "summary")),
            ("key_points", self._run_with_timeout(self._generate_key_points(context), 60, "key_points")),
            ("themes", self._run_with_timeout(self._generate_themes(context), 60, "themes"))
        ]

        try:
            # Run tasks concurrently with individual error handling
            for name, task_coro in tasks:
                try:
                    result = await task_coro
                    if name == "summary":
                        summary = result
                    elif name == "key_points":
                        key_points = result
                    elif name == "themes":
                        themes = result
                    completion_status[name] = "completed"
                except asyncio.TimeoutError:
                    logger.warning(f"{name} generation timed out")
                    completion_status[name] = "timeout"
                except Exception as e:
                    logger.error(f"Error generating {name}: {str(e)}")
                    completion_status[name] = "error"

            # Return partial results if any component succeeded
            return SummarizeResult(
                summary=summary or "Summary generation incomplete",
                key_points=key_points or ["Key points generation incomplete"],
                themes=themes or [],
                metadata={
                    "completion_status": completion_status,
                    "partial_success": any(status == "completed" for status in completion_status.values())
                }
            )
        except Exception as e:
            logger.error(f"Error during content summarization: {str(e)}")
            raise

    async def run(self, context: PraxisContext) -> None:
        self.validate_requirements(context)

        try:
            logger.info("Starting content summarization...")
            
            # Set up configuration
            config = SummarizeConfig(
                transcript=context["transcript"],
                output_dir=context.artifacts_dir,
                temperature=self.cfg.temperature,
                max_points=self.cfg.max_points,
                max_themes=self.cfg.max_themes
            )
            
            # Run summarization with proper task cleanup
            result = await create_mock_summary(config) if self.cfg.mock_mode else await self._summarize_content(context)
            
            # Check if we got any useful results
            if not result.summary and not result.key_points and not result.themes:
                raise Exception("No content could be generated")
            
            # Update context with results
            context.update(update_context(result))
            
            # Save artifacts
            summary_data = {
                "summary": result.summary,
                "key_points": result.key_points,
                "themes": [theme.to_dict() for theme in result.themes],
                "metadata": result.metadata
            }
            await context.save_artifact(
                "summary.json",
                json.dumps(summary_data, indent=2)
            )
            
            # Save readable text summary
            text_content = [
                "Summary:",
                result.summary,
                "",
                "Key Points:",
                *[f"- {point}" for point in result.key_points],
                "",
                "Themes:",
                *[f"- {theme.title}: {theme.description}" for theme in result.themes]
            ]
            await context.save_artifact(
                "summary.txt",
                "\n".join(text_content)
            )
            
            logger.info("Content summarization completed successfully")
            
        except Exception as e:
            logger.error(f"Content summarization failed: {str(e)}")
            raise

async def create_mock_summary(config: SummarizeConfig) -> SummarizeResult:
    """Create a mock summary for testing."""
    summary = {
        "summary": "This is a mock summary of the content. It provides a concise overview for testing purposes.",
        "key_points": [
            "First key point from the mock summary",
            "Second important observation",
            "Third significant takeaway"
        ],
        "metadata": {
            "source": "mock",
            "timestamp": time.time(),
            "word_count": 250,
            "original_length": 1000,
            "compression_ratio": 0.25
        }
    }
    return SummarizeResult(**summary)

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

def format_bullet_points(items: List[Any]) -> str:
    """Format a list of items as bullet points."""
    if not items:
        return ""
    
    if isinstance(items[0], Theme):
        return "\n".join(f"• {item.title}: {item.description}" for item in items)
    else:
        return "\n".join(f"• {item}" for item in items)
