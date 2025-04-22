from typing import Dict, Any, List, Protocol, Tuple
from dataclasses import dataclass, field
import json
import logging
import asyncio
import tiktoken
import re
import time
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class OverviewConfig:
    transcript: str
    output_dir: str
    temperature: float = 0.3
    chunk_size: int = 8000  # Tokens per chunk for map-reduce

@dataclass
class OverviewResult:
    overview: str
    key_points: List[str]
    key_questions: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ContentOverviewPluginConfig:
    temperature: float = 0.3
    mock_mode: bool = False
    chunk_size: int = 8000

class ContentOverviewPlugin(PluginBase):
    """Plugin for generating high-level content overviews using AI.
    
    Requirements:
        - transcript: Text content to analyze
        
    Outputs:
        - overview: Dictionary containing:
            - overview: High-level overview of the content
            - key_points: List of main points
            - key_questions: List of questions the content answers
            - metadata: Processing metadata
        
    Config Options:
        - temperature: Temperature for AI API calls (default: 0.3)
        - mock_mode: If True, returns mock overview instead of processing (default: False)
        - chunk_size: Size of chunks for map-reduce processing (default: 8000)
    """
    
    requirements = ["transcript"]
    outputs = ["overview"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"transcript"}  # Transcript to analyze
    OUTPUT_TYPES = {"overview", "key_points", "key_questions"}  # Produces content analysis
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "transcript": "Single text transcript to analyze",
        "overview": "High-level overview of the content",
        "key_points": "Main points and takeaways from the content",
        "key_questions": "Important questions raised in the content"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = ContentOverviewPluginConfig(
            temperature=config.get("temperature", 0.3),
            mock_mode=config.get("mock_mode", False),
            chunk_size=config.get("chunk_size", 8000)
        )

    async def run(self, context: PipelineContext) -> None:
        self.validate_requirements(context)

        config = OverviewConfig(
            transcript=context["transcript"],
            output_dir=context.artifacts_dir,
            temperature=self.cfg.temperature,
            chunk_size=self.cfg.chunk_size
        )

        try:
            logger.info("Starting content overview generation...")
            result = (
                await self.create_mock_overview(config) if self.cfg.mock_mode
                else await self._generate_overview(context, config)
            )

            # Update context with results
            context.update(update_context(result))

            # Save artifacts
            overview_data = {
                "overview": result.overview,
                "key_points": result.key_points,
                "key_questions": result.key_questions,
                "metadata": result.metadata
            }
            await context.save_artifact(
                "overview.json",
                json.dumps(overview_data, indent=2),
                subdir="json"
            )
            
            # Save readable text overview
            text_content = [
                "Overview:",
                result.overview,
                "",
                "Key Points:",
                *[f"- {point}" for point in result.key_points],
                "",
                "Key Questions:",
                *[f"- {q}" for q in result.key_questions]
            ]
            await context.save_artifact(
                "overview.txt",
                "\n".join(text_content),
                subdir="text"
            )
            
            logger.info("Content overview generation completed successfully")

        except Exception as e:
            logger.error(f"Content overview generation failed: {str(e)}")
            raise

    async def create_mock_overview(self, config: OverviewConfig) -> OverviewResult:
        """Create a mock overview for testing."""
        overview = {
            "title": "Mock Content Overview",
            "summary": "This is a mock overview summary for testing purposes.",
            "key_points": [
                "Mock key point 1",
                "Mock key point 2",
                "Mock key point 3"
            ],
            "topics": [
                {"name": "Topic 1", "relevance": 0.9},
                {"name": "Topic 2", "relevance": 0.8},
                {"name": "Topic 3", "relevance": 0.7}
            ],
            "metadata": {
                "source": "mock",
                "timestamp": time.time(),
                "word_count": 500
            }
        }

        return OverviewResult(overview)

    def _split_transcript(self, text: str, chunk_size: int = 8000) -> List[str]:
        """Split content into manageable chunks."""
        # Split into lines and filter empty ones
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        # Calculate rough chunk size based on characters
        total_chars = sum(len(line) for line in lines)
        chars_per_chunk = total_chars // max(1, (total_chars // chunk_size))
        
        chunks = []
        current_chunk = []
        current_size = 0
        
        for line in lines:
            current_size += len(line)
            current_chunk.append(line)
            
            if current_size >= chars_per_chunk:
                chunks.append('\n'.join(current_chunk))
                current_chunk = []
                current_size = 0
        
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
        
        return chunks

    async def _generate_overview(self, context: PipelineContext, config: OverviewConfig) -> OverviewResult:
        """Generate complete content overview using map-reduce with partial success handling."""
        try:
            # Split transcript into chunks
            chunks = self._split_transcript(config.transcript, config.chunk_size)
            logger.info(f"Split transcript into {len(chunks)} chunks")
            
            # Process chunks concurrently with semaphore to limit concurrent tasks
            sem = asyncio.Semaphore(3)  # Limit concurrent processing
            tasks = []
            chunk_results = []
            
            async def process_chunk_with_semaphore(i: int, chunk: str) -> None:
                try:
                    async with sem:
                        logger.info(f"Processing chunk {i+1}/{len(chunks)}")
                        result = await asyncio.wait_for(
                            asyncio.shield(self._process_chunk(context, chunk)),
                            timeout=60
                        )
                        if result:
                            chunk_results.append(result)
                            logger.info(f"Processed chunk {i+1}/{len(chunks)}")
                except asyncio.TimeoutError:
                    logger.warning(f"Chunk {i+1} processing timed out")
                except asyncio.CancelledError:
                    logger.warning(f"Chunk {i+1} processing cancelled")
                    raise
                except Exception as e:
                    logger.error(f"Error processing chunk {i+1}: {str(e)}")

            # Create tasks for each chunk
            for i, chunk in enumerate(chunks):
                task = asyncio.create_task(process_chunk_with_semaphore(i, chunk))
                tasks.append(task)

            # Wait for all tasks with timeout
            try:
                await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True),
                                     timeout=60 * len(chunks))
            except asyncio.TimeoutError:
                # Cancel remaining tasks if timeout occurs
                for task in tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                logger.error("Global chunk processing timeout")
            
            if not chunk_results:
                logger.warning("No chunks were successfully processed")
                return OverviewResult(
                    overview="Content processing incomplete",
                    key_points=["Processing timed out"],
                    key_questions=["Processing timed out"],
                    metadata={"error": "all_chunks_failed"}
                )
            
            # Combine available results with timeout protection
            try:
                result = await asyncio.wait_for(
                    asyncio.shield(self._combine_results(context, chunk_results)),
                    timeout=60
                )
                return result
            except asyncio.TimeoutError:
                logger.warning("Results combination timed out, returning partial results")
                # Create a basic overview from available chunks
                return OverviewResult(
                    overview="\n".join(r["summary"] for r in chunk_results if r["summary"]),
                    key_points=[p for r in chunk_results for p in r["points"][:3]],
                    key_questions=["Content analysis incomplete"],
                    metadata={
                        "partial_success": True,
                        "processed_chunks": len(chunk_results),
                        "total_chunks": len(chunks)
                    }
                )

        except Exception as e:
            logger.error(f"Overview generation failed: {str(e)}")
            raise

    async def _process_chunk(self, context: PipelineContext, chunk: str) -> Dict[str, Any]:
        """Process a single chunk using a faster model."""
        try:
            # Use asyncio.shield to prevent cancellation during API call
            response = await asyncio.shield(
                self.chat(
                    context,
                    messages=[
                        {"role": "system", "content": "Extract key information from this content chunk. Be concise."},
                        {"role": "user", "content": f"Please provide a brief summary and key points from this text:\n\n{chunk}"}
                    ],
                    temperature=0.2,
                    model="gpt-3.5-turbo-0125"  # Faster model for map step
                )
            )
            
            if not response or "content" not in response:
                return {"summary": "", "points": []}
                
            # Parse the free-form response into summary and points
            content = response["content"].split('\n')
            summary = content[0] if content else ""
            points = [p.strip('- ') for p in content[1:] if p.strip()]
            
            return {
                "summary": summary,
                "points": points
            }
        except asyncio.CancelledError:
            logger.warning("Chunk processing cancelled during API call")
            raise
        except Exception as e:
            logger.error(f"Failed to process chunk: {str(e)}")
            return {"summary": "", "points": []}

    async def _combine_results(self, context: PipelineContext, chunk_results: List[Dict[str, Any]]) -> OverviewResult:
        """Combine chunk results into final overview using a more capable model."""
        # Combine all summaries and points
        all_summaries = "\n\n".join(r["summary"] for r in chunk_results if r["summary"])
        all_points = [p for r in chunk_results for p in r["points"]]
        
        try:
            # Use asyncio.shield to prevent cancellation during API call
            response = await asyncio.shield(
                self.chat(
                    context,
                    messages=[
                        {"role": "system", "content": "You are a concise content analyzer. Return your response as a JSON object with three fields: 'summary' (a concise overview), 'key_points' (3-5 main points), and 'questions' (2-3 key questions the content answers)."},
                        {"role": "user", "content": f"Please analyze and combine this information into a final overview:\n\nSummaries:\n{all_summaries}\n\nKey Points:\n{', '.join(all_points)}"}
                    ],
                    temperature=0.2,
                    model="gpt-4-turbo",  # More capable model for reduce step
                    response_format={"type": "json_object"}
                )
            )
            
            if not response or "content" not in response:
                return OverviewResult(overview="", key_points=[], key_questions=[])
                
            result = json.loads(response["content"])
            return OverviewResult(
                overview=result["summary"],
                key_points=result["key_points"],
                key_questions=result["questions"]
            )
        except asyncio.CancelledError:
            logger.warning("Results combination cancelled during API call")
            raise
        except Exception as e:
            logger.error(f"Failed to combine results: {str(e)}")
            return OverviewResult(overview="", key_points=[], key_questions=[])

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