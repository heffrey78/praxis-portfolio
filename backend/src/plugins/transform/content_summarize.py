from typing import Dict, Any, List, Optional, Union, Collection, Protocol, Awaitable, Coroutine
from dataclasses import dataclass, field
import json
import logging
import asyncio
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
import time

logger = logging.getLogger(__name__)

# Domain types
@dataclass
class Theme:
    name: str
    description: str
    relevance: float = 0.0

@dataclass
class SummarizeConfig:
    text: str
    output_dir: str
    temperature: float = 0.3
    max_themes: int = 5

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
        raise NotImplementedError

@dataclass
class ContentSummarizePluginConfig:
    temperature: float = 0.3
    max_themes: int = 5
    mock_mode: bool = False

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'ContentSummarizePluginConfig':
        if config is None:
            config = {}
        return cls(
            temperature=config.get("temperature", 0.3),
            max_themes=config.get("max_themes", 5),
            mock_mode=config.get("mock_mode", False)
        )

class ContentSummarizePlugin(PluginBase):
    """Plugin for generating content summaries using AI.
    
    Requirements:
        - text: Text content to summarize
        
    Outputs:
        - summary: High-level summary of the content
        - key_points: List of key points
        - themes: List of identified themes
        - metadata: Additional metadata about the summarization
        
    Config Options:
        - temperature: Temperature for AI API calls (default: 0.3)
        - max_themes: Maximum number of themes to identify (default: 5)
        - mock_mode: If True, returns mock summary instead of processing (default: False)
    """
    
    requirements = ["text"]
    outputs = ["summary", "key_points", "themes", "metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"text"}  # Text to analyze
    OUTPUT_TYPES = {"summary", "key_points", "themes", "metadata"}  # Produces summary and analysis
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "text": "Text content to summarize",
        "summary": "High-level summary of the content",
        "key_points": "List of key points from the content",
        "themes": "List of identified themes",
        "metadata": "Additional metadata about the summarization"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = ContentSummarizePluginConfig.from_dict(config)

    async def _generate_summary(self, context: PipelineContext) -> str:
        """Generate a concise summary of the text."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the summary."},
                    {"role": "user", "content": f"Please provide a concise summary of this text:\n\n{context['text']}"}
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

    async def _generate_key_points(self, context: PipelineContext) -> List[str]:
        """Extract key points from the text."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with a 'key_points' array containing the important points."},
                    {"role": "user", "content": f"Please extract key points from this text:\n\n{context['text']}"}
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

    async def _generate_themes(self, context: PipelineContext) -> List[Theme]:
        """Identify main themes in the text."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a skilled content analyzer. Return your response as a JSON object with a 'themes' array, where each theme has 'name', 'description', and 'relevance' fields."},
                    {"role": "user", "content": f"Please identify themes from this text:\n\n{context['text']}"}
                ],
                temperature=self.cfg.temperature,
                response_format={"type": "json_object"}
            )
            
            if not response or "content" not in response:
                return []
                
            themes_data = json.loads(response["content"])["themes"]
            return [Theme(
                name=t["name"],
                description=t["description"],
                relevance=float(t.get("relevance", 0.0))
            ) for t in themes_data]
        except Exception as e:
            logging.error(f"Failed to generate themes: {e}")
            return []

    async def _run_with_timeout(self, coro: Coroutine[Any, Any, Any], timeout: int, task_name: str) -> Any:
        """Run a coroutine with timeout and guaranteed cleanup."""
        task: asyncio.Task[Any] = asyncio.create_task(coro)
        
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

    async def _summarize_content(self, context: PipelineContext) -> SummarizeResult:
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

    async def run(self, context: PipelineContext) -> None:
        """Run the content summarization plugin."""
        self.validate_requirements(context)
        
        try:
            logger.info("Starting content summarization...")
            
            config = SummarizeConfig(
                text=context["text"],
                output_dir=context.artifacts_dir,
                temperature=self.cfg.temperature,
                max_themes=self.cfg.max_themes
            )
            
            # Process content
            if self.cfg.mock_mode:
                result = await self.create_mock_summary(config)
            else:
                result = await self._summarize_content(context)
            
            # Update context with results
            context["summary"] = result.summary
            context["key_points"] = result.key_points
            context["themes"] = result.themes
            context["metadata"] = result.metadata
            
            # Save artifacts
            await context.save_artifact(
                "summary.json",
                json.dumps({
                    "summary": result.summary,
                    "key_points": result.key_points,
                    "themes": [theme.__dict__ for theme in result.themes],
                    "metadata": result.metadata
                }, indent=2)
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
                *[f"- {theme.name}: {theme.description} (relevance: {theme.relevance:.2f})" 
                  for theme in result.themes]
            ]
            await context.save_artifact(
                "summary.txt",
                "\n".join(text_content)
            )
            
            logger.info("Content summarization completed successfully")
            
        except Exception as e:
            logger.error(f"Content summarization failed: {str(e)}")
            raise

    async def create_mock_summary(self, config: SummarizeConfig) -> SummarizeResult:
        """Create a mock summary for testing."""
        return SummarizeResult(
            summary="This is a mock overview summary for testing purposes.",
            key_points=[
                "First key point from the mock summary",
                "Second important observation",
                "Third significant takeaway"
            ],
            themes=[],
            metadata={
                "source": "mock",
                "timestamp": time.time(),
                "word_count": 250,
                "original_length": 1000,
                "compression_ratio": 0.25
            }
        )

    async def process_content(self, context: PipelineContext, config: SummarizeConfig) -> SummarizeResult:
        """Process content to generate summary and analysis."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with 'summary', 'key_points', and 'themes' fields."},
                    {"role": "user", "content": f"Please analyze this text:\n\n{config.text}"}
                ],
                temperature=config.temperature,
                response_format={"type": "json_object"}
            )
            
            if not response or "content" not in response:
                return SummarizeResult(
                    summary="",
                    key_points=[],
                    themes=[],
                    metadata={"error": "No response from AI provider"}
                )
                
            result = json.loads(response["content"])
            
            # Parse themes from response
            themes = []
            for theme_data in result.get("themes", []):
                if isinstance(theme_data, dict):
                    themes.append(Theme(
                        name=theme_data.get("name", ""),
                        description=theme_data.get("description", ""),
                        relevance=float(theme_data.get("relevance", 0.0))
                    ))
            
            return SummarizeResult(
                summary=result.get("summary", ""),
                key_points=result.get("key_points", []),
                themes=themes,
                metadata={
                    "source": "AI",
                    "theme_count": len(themes),
                    "processing_time": 0.0  # TODO: Add actual timing
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to process content: {e}")
            return SummarizeResult(
                summary="",
                key_points=[],
                themes=[],
                metadata={"error": str(e)}
            )

async def create_mock_summary(config: SummarizeConfig) -> SummarizeResult:
    """Create a mock summary for testing."""
    return SummarizeResult(
        summary="This is a mock overview summary for testing purposes.",
        key_points=[
            "First key point from the mock summary",
            "Second important observation",
            "Third significant takeaway"
        ],
        themes=[],
        metadata={
            "source": "mock",
            "timestamp": time.time(),
            "word_count": 250,
            "original_length": 1000,
            "compression_ratio": 0.25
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
                    "name": t.name,
                    "description": t.description,
                    "relevance": t.relevance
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
        return "\n".join(f"• {item.name}: {item.description} (relevance: {item.relevance:.2f})" for item in items)
    else:
        return "\n".join(f"• {item}" for item in items)
