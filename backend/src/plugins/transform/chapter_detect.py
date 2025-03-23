from typing import Dict, Any, List, Protocol, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import time

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class ChapterConfig:
    transcript: str
    output_dir: str
    chunk_size: int = 4000
    min_chapter_duration: int = 60
    temperature: float = 0.3

@dataclass
class Chapter:
    start: float
    end: Optional[float]
    title: str
    summary: str
    text: str

@dataclass
class ChapterResult:
    chapters: List[Chapter]
    metadata: Dict[str, Any] = field(default_factory=dict)

def format_timestamp(seconds: Optional[float]) -> str:
    """Format seconds into HH:MM:SS."""
    if seconds is None:
        return "00:00:00"
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    seconds = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

def parse_timestamp(timestamp: str) -> float:
    """Parse timestamp string to seconds."""
    if not timestamp or '[' not in timestamp or ']' not in timestamp:
        return 0.0
    
    # Extract time part
    time_str = timestamp.strip('[]')
    if not time_str:
        return 0.0
    
    try:
        # Handle different timestamp formats
        if '.' in time_str:
            main_part, _ = time_str.split('.')
        else:
            main_part = time_str
            
        parts = main_part.split(':')
        if len(parts) == 3:
            hours, minutes, seconds = map(float, parts)
            return hours * 3600 + minutes * 60 + seconds
        elif len(parts) == 2:
            minutes, seconds = map(float, parts)
            return minutes * 60 + seconds
        else:
            return float(parts[0])
    except:
        return 0.0


async def create_mock_chapters(config: ChapterConfig) -> ChapterResult:
    """Create mock chapter data for testing."""
    chapters = [
        Chapter(
            start=0.0,
            end=300.0,
            title="Introduction",
            summary="This is a mock introduction chapter.",
            text="Mock introduction content"
        ),
        Chapter(
            start=300.0,
            end=900.0,
            title="Main Content",
            summary="This is a mock main content chapter.",
            text="Mock main content"
        ),
        Chapter(
            start=900.0,
            end=1200.0,
            title="Conclusion",
            summary="This is a mock conclusion chapter.",
            text="Mock conclusion content"
        )
    ]
    
    metadata = {
        "source": "mock",
        "timestamp": time.time(),
        "chapter_count": len(chapters),
        "total_duration": 1200.0
    }
    
    return ChapterResult(chapters=chapters, metadata=metadata)

def extract_chapter_text(transcript: str, start_time: float, end_time: Optional[float]) -> str:
    """Extract text content for a chapter from the transcript."""
    # Check if content has timestamps
    has_timestamps = any(line.strip().startswith('[') and ']' in line.split(' ')[0] for line in transcript.split('\n') if line.strip())
    
    if not has_timestamps:
        # For non-timestamped content, split into roughly equal chunks
        lines = [line.strip() for line in transcript.split('\n') if line.strip()]
        total_lines = len(lines)
        
        # Calculate chunk size based on total lines and number of chapters
        # For first chapter (start_time == 0), start from beginning
        if start_time == 0:
            start_idx = 0
        else:
            chunk_size = total_lines // 10  # Assume roughly 10 chapters max
            start_idx = int(start_time) * chunk_size
            
        # For last chapter (end_time is None), go to end
        if end_time is None:
            end_idx = total_lines
        else:
            chunk_size = total_lines // 10
            end_idx = int(end_time) * chunk_size
        
        return '\n'.join(lines[start_idx:end_idx])
    
    # For timestamped content
    chapter_text = []
    for line in transcript.split('\n'):
        timestamp_match = line.strip().split(' ')[0] if line.strip() else None
        if timestamp_match and ':' in timestamp_match:
            try:
                line_time = parse_timestamp(timestamp_match)
                if start_time <= line_time and (end_time is None or line_time < end_time):
                    chapter_text.append(' '.join(line.strip().split(' ')[1:]))
            except:
                # Include line if timestamp parsing fails
                if not chapter_text:
                    chapter_text.append(line.strip())
        elif chapter_text:
            chapter_text.append(line.strip())
    
    return '\n'.join(filter(None, chapter_text))

def _has_timestamps(text: str) -> bool:
    """Check if content has timestamps in [HH:MM:SS] format."""
    return any(
        line.strip().startswith('[') and ']' in line.split(' ')[0]
        for line in text.split('\n') if line.strip()
    )

def _merge_close_chapters(chapters: List[Dict[str, Any]], min_duration: int) -> List[Dict[str, Any]]:
    """Merge chapters that are too close together based on min_duration."""
    if not chapters:
        return []
        
    # Sort chapters by start time
    chapters.sort(key=lambda x: x["start_time"])
    merged = []
    
    for chapter in chapters:
        if not merged:
            merged.append(chapter)
            continue
        
        last_chapter = merged[-1]
        current_start = chapter["start_time"]
        last_start = last_chapter["start_time"]
        
        if current_start - last_start >= min_duration:
            merged.append(chapter)
    
    return merged


def update_context(result: ChapterResult) -> Dict[str, Any]:
    """Update context with chapter detection results."""
    return {
        "chapters": [
            {
                "start": chapter.start,
                "end": chapter.end,
                "title": chapter.title,
                "summary": chapter.summary,
                "text": chapter.text
            }
            for chapter in result.chapters
        ]
    }

async def save_artifacts(context: PipelineContext, result: ChapterResult) -> None:
    """Save chapter detection artifacts."""
    # Save chapters as JSON
    chapters_json = [{
        "start_time": format_timestamp(chapter.start),
        "end_time": format_timestamp(chapter.end),
        "title": chapter.title,
        "summary": chapter.summary,
        "text": chapter.text
    } for chapter in result.chapters]
    
    await context.save_artifact(
        "chapters.json",
        json.dumps(chapters_json, indent=2)
    )
    
    # Generate readable chapter list
    chapter_text = []
    for chapter in result.chapters:
        start_time = format_timestamp(chapter.start)
        chapter_text.append(f"[{start_time}] {chapter.title}\n{chapter.summary}\n")
    
    await context.save_artifact(
        "chapters.txt",
        "\n".join(chapter_text)
    )
    logger.info(f"Generated {len(result.chapters)} chapters")

def split_transcript(transcript: str, chunk_size: int = 8000) -> List[str]:
    """Split transcript into chunks for processing."""
    # Split into lines and filter empty ones
    lines = [line.strip() for line in transcript.split('\n') if line.strip()]
    
    # Check if content has timestamps
    has_timestamps = any(line.startswith('[') and ']' in line.split(' ')[0] for line in lines)
    
    if not has_timestamps:
        # For non-timestamped content, split into roughly equal chunks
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
    
    # For timestamped content, split into chunks while preserving timestamp context
    chunks = []
    current_chunk = []
    current_size = 0
    chunk_start_time = None
    
    for line in lines:
        # Extract timestamp if present
        if line.startswith('[') and ']' in line:
            timestamp_str = line[1:line.index(']')]
            try:
                # Parse timestamp into seconds
                parts = timestamp_str.split(':')
                if len(parts) == 3:
                    hours, minutes, seconds = map(float, parts)
                    current_time = hours * 3600 + minutes * 60 + seconds
                    
                    # Start new chunk if this is the first line
                    if chunk_start_time is None:
                        chunk_start_time = current_time
            except:
                pass  # Skip timestamp parsing if format is invalid
        
        current_size += len(line)
        current_chunk.append(line)
        
        # Split chunk if it exceeds size limit or represents about 2-3 minutes of content
        if current_size >= chunk_size or (chunk_start_time is not None and current_time - chunk_start_time >= 180):
            chunks.append('\n'.join(current_chunk))
            current_chunk = []
            current_size = 0
            chunk_start_time = current_time if 'current_time' in locals() else None
    
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks

@dataclass
class ChapterDetectPluginConfig:
    chunk_size: int = 4000
    min_chapter_duration: int = 60
    temperature: float = 0.3
    mock_mode: bool = False

class ChapterDetectPlugin(PluginBase):
    """Plugin for detecting logical chapters and segments in content using OpenAI.
    
    Requirements:
        - transcript: Text content with timestamps to analyze
        
    Outputs:
        - chapters: List of detected chapters, each containing:
            - start: Start time in seconds
            - end: End time in seconds (or None for last chapter)
            - title: Chapter title
            - summary: Brief chapter summary
            - text: Chapter content
        
    Config Options:
        - chunk_size: Size of text chunks for processing (default: 4000)
        - min_chapter_duration: Minimum duration between chapters in seconds (default: 60)
        - temperature: Temperature for OpenAI API calls (default: 0.3)
        - mock_mode: If True, returns mock chapters instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["chapters"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"transcript"}  # Transcript to analyze
    OUTPUT_TYPES = {"chapters"}  # Produces chapter segments
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "transcript": "Single text transcript to analyze",
        "chapters": "Detected chapter segments with titles and timestamps"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = ChapterDetectPluginConfig(
            chunk_size=config.get("chunk_size", 4000),
            min_chapter_duration=config.get("min_chapter_duration", 60),
            temperature=config.get("temperature", 0.3),
            mock_mode=config.get("mock_mode", False)
        )

    async def run(self, context: PipelineContext) -> None:
        self.validate_requirements(context)

        config = ChapterConfig(
            transcript=context["transcript"],
            output_dir=context.artifacts_dir,
            chunk_size=self.cfg.chunk_size,
            min_chapter_duration=self.cfg.min_chapter_duration,
            temperature=self.cfg.temperature
        )

        try:
            logger.info("Starting chapter detection...")
            result = (
                await create_mock_chapters(config) if self.cfg.mock_mode
                else await self._detect_chapters(context, config)
            )

            # Update context with results
            context.update(update_context(result))

            # Save artifacts
            await save_artifacts(context, result)
            
            logger.info("Chapter detection completed successfully")

        except Exception as e:
            logger.error(f"Chapter detection failed: {str(e)}")
            raise

    async def _detect_chapters(self, context: PipelineContext, config: ChapterConfig) -> ChapterResult:
        """Detect chapters in the transcript using OpenAI with partial success handling."""
        metadata = {
            "total_chunks": 0,
            "processed_chunks": 0,
            "errors": [],
            "has_timestamps": False
        }

        try:
            has_timestamps = _has_timestamps(config.transcript)
            metadata["has_timestamps"] = has_timestamps
            
            chunks = split_transcript(config.transcript, config.chunk_size)
            metadata["total_chunks"] = len(chunks)
            logger.info(f"Split transcript into {len(chunks)} chunks")

            # Process chunks concurrently with semaphore to limit concurrent tasks
            sem = asyncio.Semaphore(3)  # Limit concurrent processing
            tasks = []
            chapters = []

            async def process_chunk_with_semaphore(i: int, chunk: str) -> None:
                try:
                    async with sem:
                        logger.info(f"Processing chunk {i+1}/{len(chunks)}")
                        chapter = await asyncio.wait_for(
                            self._process_chunk(context, chunk, i, len(chunks), config.temperature),
                            timeout=60
                        )
                        if chapter:
                            chapters.append(chapter)
                            metadata["processed_chunks"] += 1
                except asyncio.TimeoutError:
                    logger.warning(f"Chunk {i+1} processing timed out")
                    metadata["errors"].append(f"Timeout: chunk {i+1}")
                except asyncio.CancelledError:
                    logger.warning(f"Chunk {i+1} processing cancelled")
                    raise
                except Exception as e:
                    logger.error(f"Error processing chunk {i+1}: {str(e)}")
                    metadata["errors"].append(f"Error in chunk {i+1}: {str(e)}")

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

            if not chapters:
                logger.warning("No chapters were detected")
                return ChapterResult(
                    chapters=[],
                    metadata={
                        **metadata,
                        "error": "No chapters could be detected",
                        "success": False
                    }
                )

            try:
                # Process chapters based on whether they have timestamps
                processed_chapters = await asyncio.wait_for(
                    self._process_timestamped_chapters(chapters, config) if has_timestamps 
                    else self._process_untimed_chapters(chapters, config),
                    timeout=30  # Timeout for final processing
                )
                
                return ChapterResult(
                    chapters=processed_chapters,
                    metadata={
                        **metadata,
                        "success": True,
                        "chapters_detected": len(processed_chapters)
                    }
                )
            except asyncio.TimeoutError:
                logger.warning("Chapter processing timed out, returning raw chapters")
                # Return unprocessed chapters as fallback
                return ChapterResult(
                    chapters=[Chapter(
                        start=0.0,
                        end=None,
                        title=c["title"],
                        summary=c.get("summary", "Processing incomplete"),
                        text=c.get("text", "")
                    ) for c in chapters],
                    metadata={
                        **metadata,
                        "success": "partial",
                        "error": "Processing timed out",
                        "chapters_detected": len(chapters)
                    }
                )

        except Exception as e:
            logger.error(f"Chapter detection failed: {str(e)}")
            raise

    async def _process_timestamped_chapters(self, chapters: List[Dict[str, Any]], config: ChapterConfig) -> List[Chapter]:
        """Process chapters with timestamps, including merging and text extraction."""
        merged = _merge_close_chapters(chapters, config.min_chapter_duration)
        processed = []
        
        for i, chapter in enumerate(merged):
            # Get end time from next chapter if available
            end_time = merged[i + 1]["start_time"] if i < len(merged) - 1 else None
            
            # Create Chapter object
            processed_chapter = Chapter(
                start=chapter["start_time"],
                end=end_time,
                title=chapter["title"],
                summary=chapter["summary"],
                text=extract_chapter_text(config.transcript, chapter["start_time"], end_time)
            )
            processed.append(processed_chapter)
        
        return processed

    async def _process_untimed_chapters(self, chapters: List[Dict[str, Any]], config: ChapterConfig) -> List[Chapter]:
        """Process chapters without timestamps, using sequential indices."""
        processed = []
        for i, chapter in enumerate(chapters):
            processed_chapter = Chapter(
                start=float(i),  # Use sequential float for consistency
                end=float(i + 1),
                title=chapter["title"],
                summary=chapter["summary"],
                text=extract_chapter_text(config.transcript, float(i), float(i + 1))
            )
            processed.append(processed_chapter)
        
        return processed

    async def _process_chunk(self, context: PipelineContext, chunk: str, chunk_index: int, total_chunks: int, temperature: float) -> Optional[Dict[str, Any]]:
        """Process a single chunk and return a chapter if valid."""
        try:
            # Use asyncio.shield to prevent cancellation during API call
            response = await asyncio.shield(
                self.chat(
                    context,
                    messages=[
                        {"role": "system", "content": 'You are a precise assistant that detects logical chapters in content. Your output must be valid JSON with this exact format:\n{\n    "title": "Chapter title",\n    "start_time": start_time_in_seconds,\n    "end_time": end_time_in_seconds,\n    "summary": "Brief chapter summary"\n}\n\nThe start_time and end_time must be numbers (not strings). Title and summary must be strings.'},
                        {"role": "user", "content": f"Analyze this content and identify a logical chapter break. Return a single chapter object in JSON format:\n\n{chunk}"}
                    ],
                    temperature=temperature,
                    response_format={"type": "json_object"}
                )
            )

            if response and "content" in response:
                chapter = json.loads(response["content"])
                if all(key in chapter for key in ["title", "start_time", "end_time", "summary"]):
                    logger.info(f"Detected chapter: {chapter['title']}")
                    return chapter
                else:
                    logger.warning("Invalid chapter format in response")
        except asyncio.CancelledError:
            logger.warning(f"Chunk {chunk_index+1} processing cancelled during API call")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse chapter JSON in chunk {chunk_index+1}: {e}")
        except Exception as e:
            logger.error(f"Failed to process chunk {chunk_index+1}: {e}")
        
        return None