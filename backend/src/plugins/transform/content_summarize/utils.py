import asyncio
import contextlib
import json
import logging
import time
from typing import (
    TYPE_CHECKING,
    Any,
    Coroutine,
    Dict,
    List,
    Optional,
    Protocol,
    TypeVar,
    cast,
)

from src.core.context import PipelineContext
from src.plugins.transform.content_summarize.models import Theme as ThemeModel
from src.plugins.transform.content_summarize.types import (
    SummarizeConfig,
    SummarizeResult,
)

if TYPE_CHECKING:
    from src.plugins.plugin_base import PluginBase as ChatPlugin
else:

    class ChatPlugin(Protocol):
        """Protocol for plugins that have a chat method."""

        async def chat(
            self,
            context: PipelineContext,
            messages: List[Dict[str, str]],
            temperature: float,
            response_format: Dict[str, str],
            model_name: Optional[str] = None,
        ) -> Dict[str, Any]:
            """Chat method signature."""
            ...


logger = logging.getLogger(__name__)
T = TypeVar("T")


def _process_key_points(points_data: List[Any]) -> List[str]:
    """Normalize key point items to simple strings."""
    # Type annotation already ensures points_data is a list

    processed: List[str] = []
    for item in points_data:
        if isinstance(item, str):
            processed.append(item)
        elif isinstance(item, dict):
            if len(item) == 1:
                processed.append(next(iter(item.values())))
            else:
                processed.append("; ".join(f"{k}: {v}" for k, v in item.items()))
        else:
            processed.append(str(item))
    return processed


async def create_mock_summary(_config: SummarizeConfig) -> SummarizeResult:
    """Create a mock summary for testing."""
    return SummarizeResult(
        summary="This is a mock overview summary for testing purposes.",
        key_points=[
            "First key point from the mock summary",
            "Second important observation",
            "Third significant takeaway",
        ],
        themes=[
            ThemeModel(
                name="Main Theme",
                description="Primary focus of the content",
                relevance=0.9,
            ),
            ThemeModel(
                name="Secondary Theme",
                description="Supporting theme of the content",
                relevance=0.6,
            ),
        ],
        metadata={
            "source": "mock",
            "timestamp": time.time(),
            "word_count": 250,
            "original_length": 1000,
            "compression_ratio": 0.25,
        },
    )


async def _run_with_timeout(
    coro: Coroutine[Any, Any, T], timeout: int, task_name: str
) -> T:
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
            # Shield the cleanup to prevent cancellation errors, but suppress
            # any exceptions that may still bubble up from the task.
            with contextlib.suppress(
                asyncio.CancelledError, asyncio.TimeoutError, Exception
            ):
                await asyncio.shield(asyncio.wait_for(task, timeout=1.0))


async def _generate_summary(
    context: PipelineContext,
    text: str,
    plugin: ChatPlugin,
    model_name: Optional[str] = None,
) -> str:
    """Generate a concise summary of the text."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {
                    "role": "system",
                    "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the summary.",
                },
                {
                    "role": "user",
                    "content": f"Please provide a concise summary of this text:\n\n{text}",
                },
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
            model_name=model_name,
        )

        if not response or "content" not in response:
            return ""

        return json.loads(response["content"])["summary"]
    except Exception as e:
        logging.error(f"Failed to generate summary: {e}")
        return ""


async def _generate_key_points(
    context: PipelineContext,
    text: str,
    plugin: ChatPlugin,
    model_name: Optional[str] = None,
) -> List[str]:
    """Extract key points from the text."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a precise content analyzer. Return your response as a JSON "
                        "object with a 'key_points' array containing short string items."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Please extract key points from this text:\n\n{text}",
                },
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
            model_name=model_name,
        )

        if not response or "content" not in response:
            return []

        raw_points = json.loads(response["content"]).get("key_points", [])
        return _process_key_points(raw_points)
    except Exception as e:
        logging.error(f"Failed to extract key points: {e}")
        return []


async def _generate_themes(
    context: PipelineContext,
    text: str,
    plugin: ChatPlugin,
    max_themes: int = 5,
    model_name: Optional[str] = None,
) -> List[ThemeModel]:
    """Identify main themes in the text using direct JSON response."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                # Updated prompt for direct JSON response
                {
                    "role": "system",
                    "content": f"You are a skilled content analyzer. Return your response ONLY as a JSON object with a single key 'themes'. The value should be an array (maximum {max_themes} themes) where each element is an object with 'name' (string), 'description' (string), and 'relevance' (float between 0.0 and 1.0) fields.",
                },
                {
                    "role": "user",
                    "content": f"Please identify up to {max_themes} themes from this text:\n\n{text}",
                },
            ],
            # Use response_format for direct JSON output
            response_format={"type": "json_object"},
            temperature=0.2,
            model_name=model_name,
        )

        # Check if response content is valid
        if not response or "content" not in response or not response["content"]:
            logger.error("LLM did not return valid content for themes.")
            return []

        # Parse the JSON content directly
        try:
            themes_data = json.loads(response["content"])["themes"]
        except (json.JSONDecodeError, KeyError, TypeError) as parse_error:
            logger.error(
                f"Failed to parse themes JSON from LLM response: {parse_error}"
            )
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
                logger.warning(
                    f"Could not convert theme relevance '{relevance_value}' to float for theme '{t.get('name', 'N/A')}'. Using 0.0."
                )
                relevance_float = 0.0

            processed_themes.append(
                ThemeModel(
                    name=t.get("name", "Unknown Theme"),
                    description=t.get("description", ""),
                    relevance=relevance_float,
                )
            )

        # Limit themes if necessary
        return processed_themes[:max_themes]

    except Exception as e:
        logger.error(
            f"Failed to generate themes using direct JSON response: {e}", exc_info=True
        )
        return []


async def _process_single_content(
    context: PipelineContext, config: SummarizeConfig, plugin: ChatPlugin
) -> SummarizeResult:
    """Generate summary, key points and themes for a single text chunk."""
    summary = ""
    key_points: List[str] = []
    themes: List[ThemeModel] = []
    completion_status: Dict[str, str] = {}

    tasks = [
        (
            "summary",
            _run_with_timeout(
                _generate_summary(
                    context, config.text, plugin, model_name=config.model
                ),
                60,
                "summary",
            ),
        ),
        (
            "key_points",
            _run_with_timeout(
                _generate_key_points(
                    context, config.text, plugin, model_name=config.model
                ),
                60,
                "key_points",
            ),
        ),
        (
            "themes",
            _run_with_timeout(
                _generate_themes(
                    context,
                    config.text,
                    plugin,
                    config.max_themes,
                    model_name=config.model,
                ),
                60,
                "themes",
            ),
        ),
    ]

    for name, task_coro in tasks:
        try:
            result = await task_coro
            if name == "summary":
                summary = cast(str, result)
            elif name == "key_points":
                key_points = cast(List[str], result)
            elif name == "themes":
                themes = cast(List[ThemeModel], result)
            completion_status[name] = "completed"
        except asyncio.TimeoutError:
            logger.warning(f"{name} generation timed out")
            completion_status[name] = "timeout"
        except Exception as e:
            logger.error(f"Error generating {name}: {str(e)}")
            completion_status[name] = "error"

    return SummarizeResult(
        summary=summary or "Summary generation incomplete",
        key_points=key_points or ["Key points generation incomplete"],
        themes=themes or [],
        metadata={
            "completion_status": completion_status,
            "partial_success": any(
                status == "completed" for status in completion_status.values()
            ),
        },
    )


def _split_text_into_chunks(text: str, max_tokens: int) -> List[str]:
    """Split text into approximate token-sized chunks."""
    max_chars = max_tokens * 4
    return [text[i : i + max_chars] for i in range(0, len(text), max_chars)]


def _combine_results(
    results: List[SummarizeResult], original_length: int, max_themes: int
) -> SummarizeResult:
    summary = " ".join(r.summary for r in results)

    key_points: List[str] = []
    for r in results:
        for p in r.key_points:
            if p not in key_points:
                key_points.append(p)

    theme_map: Dict[str, ThemeModel] = {}
    for r in results:
        for t in r.themes:
            existing = theme_map.get(t.name)
            if not existing or t.relevance > existing.relevance:
                theme_map[t.name] = t

    themes = sorted(theme_map.values(), key=lambda t: t.relevance, reverse=True)[
        :max_themes
    ]

    return SummarizeResult(
        summary=summary,
        key_points=key_points,
        themes=themes,
        metadata={"chunks_processed": len(results), "original_length": original_length},
    )


async def process_content(
    context: PipelineContext, config: SummarizeConfig, plugin: ChatPlugin
) -> SummarizeResult:
    """Generate complete content summary with basic chunking for large texts."""
    max_tokens = (
        8000  # Reduced from 12000 to leave more buffer for prompts and response
    )
    estimated_input_tokens = len(config.text) / 4  # Rough estimation: 1 token ~ 4 chars

    if estimated_input_tokens > max_tokens:
        logger.info(
            f"Input text estimated at {estimated_input_tokens:.0f} tokens, exceeding max_tokens {max_tokens}. Splitting into chunks."
        )
        chunks = _split_text_into_chunks(config.text, max_tokens)
        logger.info(f"Split text into {len(chunks)} chunks.")
        results = []
        for i, chunk in enumerate(chunks):
            logger.info(f"Processing chunk {i+1}/{len(chunks)}...")
            chunk_cfg = SummarizeConfig(
                text=chunk,
                output_dir=config.output_dir,
                temperature=config.temperature,
                max_themes=config.max_themes,
            )
            results.append(await _process_single_content(context, chunk_cfg, plugin))

        logger.info("Combining results from all chunks.")
        return _combine_results(results, len(config.text), config.max_themes)
    logger.info(
        f"Input text estimated at {estimated_input_tokens:.0f} tokens, within max_tokens {max_tokens}. Processing as a single unit."
    )
    return await _process_single_content(context, config, plugin)


async def save_artifacts(context: PipelineContext, result: SummarizeResult) -> None:
    """Save summarization artifacts."""
    # Save as JSON
    await context.save_artifact(
        "summary.json",
        json.dumps(
            {
                "summary": result.summary,
                "key_points": result.key_points,
                "themes": [
                    {
                        "name": theme.name,
                        "description": theme.description,
                        "relevance": theme.relevance,
                    }
                    for theme in result.themes
                ],
                "metadata": result.metadata,
            },
            indent=2,
        ),
        subdir="json",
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
        *[
            f"- {theme.name}: {theme.description} (relevance: {theme.relevance:.2f})"
            for theme in result.themes
        ],
    ]
    await context.save_artifact("summary.txt", "\n".join(text_content), subdir="text")


def update_context(result: SummarizeResult) -> Dict[str, Any]:
    """Update context with summary results."""
    return {
        "summary": result.summary,
        "key_points": result.key_points,
        "themes": [
            {"name": t.name, "description": t.description, "relevance": t.relevance}
            for t in result.themes
        ],
        "metadata": result.metadata,
    }
