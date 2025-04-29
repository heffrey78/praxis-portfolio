import json
import logging
import time
import asyncio
from typing import Dict, Any, List, Coroutine, TypeVar, Generic

from src.core.context import PipelineContext
from src.plugins.transform.content_summarize.types import (
    SummarizeConfig,
    SummarizeResult
)
from src.plugins.transform.content_summarize.models import Theme as ThemeModel

logger = logging.getLogger(__name__)
T = TypeVar('T')

async def create_mock_summary(config: SummarizeConfig) -> SummarizeResult:
    """Create a mock summary for testing."""
    return SummarizeResult(
        summary="This is a mock overview summary for testing purposes.",
        key_points=[
            "First key point from the mock summary",
            "Second important observation",
            "Third significant takeaway"
        ],
        themes=[
            ThemeModel(name="Main Theme", description="Primary focus of the content", relevance=0.9),
            ThemeModel(name="Secondary Theme", description="Supporting theme of the content", relevance=0.6)
        ],
        metadata={
            "source": "mock",
            "timestamp": time.time(),
            "word_count": 250,
            "original_length": 1000,
            "compression_ratio": 0.25
        }
    )

async def _run_with_timeout(coro: Coroutine[Any, Any, T], timeout: int, task_name: str) -> T:
    """Run a coroutine with timeout and guaranteed cleanup."""
    task = asyncio.create_task(coro)
    
    try:
        return await asyncio.wait_for(task, timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning(f"{task_name} timed out after {timeout}s")
        raise
    except Exception as e:
        logger.error(f"Error in {task_name}: {str(e)}")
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

async def _generate_summary(context: PipelineContext, text: str, plugin) -> str:
    """Generate a concise summary of the text."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the summary."},
                {"role": "user", "content": f"Please provide a concise summary of this text:\n\n{text}"}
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

async def _generate_key_points(context: PipelineContext, text: str, plugin) -> List[str]:
    """Extract key points from the text."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with a 'key_points' array containing the important points."},
                {"role": "user", "content": f"Please extract key points from this text:\n\n{text}"}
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

async def _generate_themes(context: PipelineContext, text: str, plugin, max_themes: int = 5) -> List[ThemeModel]:
    """Identify main themes in the text using direct JSON response."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                # Updated prompt for direct JSON response
                {"role": "system", "content": f"You are a skilled content analyzer. Return your response ONLY as a JSON object with a single key 'themes'. The value should be an array (maximum {max_themes} themes) where each element is an object with 'name' (string), 'description' (string), and 'relevance' (float between 0.0 and 1.0) fields."},
                {"role": "user", "content": f"Please identify up to {max_themes} themes from this text:\n\n{text}"}
            ],
            # Use response_format for direct JSON output
            response_format={"type": "json_object"},
            temperature=0.2, 
            max_tokens=1024 
        )
        
        # Check if response content is valid
        if not response or "content" not in response or not response["content"]:
            logger.error("LLM did not return valid content for themes.")
            return []
            
        # Parse the JSON content directly
        try:
            themes_data = json.loads(response["content"])["themes"]
        except (json.JSONDecodeError, KeyError, TypeError) as parse_error:
            logger.error(f"Failed to parse themes JSON from LLM response: {parse_error}")
            logger.debug(f"Raw response content: {response['content']}")
            return []

        # Process themes with robust relevance handling (reintroduced from previous fix)
        processed_themes = []
        for t in themes_data:
            if not isinstance(t, dict):
                logger.warning(f"Skipping invalid theme item (not a dict): {t}")
                continue
                
            relevance_value = t.get("relevance", 0.0)
            try:
                # Attempt conversion, default to 0.0 on failure
                relevance_float = float(relevance_value)
            except (ValueError, TypeError):
                logger.warning(f"Could not convert theme relevance '{relevance_value}' to float for theme '{t.get('name', 'N/A')}'. Using 0.0.")
                relevance_float = 0.0
                
            processed_themes.append(ThemeModel(
                name=t.get("name", "Unknown Theme"), 
                description=t.get("description", ""),
                relevance=relevance_float
            ))
            
        # Limit themes if necessary
        return processed_themes[:max_themes]

    except Exception as e:
        logger.error(f"Failed to generate themes using direct JSON response: {e}", exc_info=True)
        return []

async def process_content(context: PipelineContext, config: SummarizeConfig, plugin) -> SummarizeResult:
    """Generate complete content summary with partial success handling."""
    summary = ""
    key_points = []
    themes: List[ThemeModel] = []
    completion_status = {}

    # Create tasks
    tasks = [
        ("summary", _run_with_timeout(_generate_summary(context, config.text, plugin), 60, "summary")),
        ("key_points", _run_with_timeout(_generate_key_points(context, config.text, plugin), 60, "key_points")),
        ("themes", _run_with_timeout(_generate_themes(context, config.text, plugin, config.max_themes), 60, "themes"))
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

async def save_artifacts(context: PipelineContext, result: SummarizeResult) -> None:
    """Save summarization artifacts."""
    # Save as JSON
    await context.save_artifact(
        "summary.json",
        json.dumps({
            "summary": result.summary,
            "key_points": result.key_points,
            "themes": [
                {
                    "name": theme.name,
                    "description": theme.description,
                    "relevance": theme.relevance
                } for theme in result.themes
            ],
            "metadata": result.metadata
        }, indent=2),
        subdir="json"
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
        "\n".join(text_content),
        subdir="text"
    )

def update_context(result: SummarizeResult) -> Dict[str, Any]:
    """Update context with summary results."""
    return {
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