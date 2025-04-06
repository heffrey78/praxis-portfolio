from typing import Dict, Any, List, Protocol, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import time
import sys  # For CLI debugging

logger = logging.getLogger(__name__)
# Set up more detailed logging for debugging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

# Domain types
@dataclass(frozen=True)
class ChapterConfig:
    transcript: str
    output_dir: str
    chunk_size: int = 4000
    min_chapter_duration: int = 60
    temperature: float = 0.3

    @staticmethod
    def get_adaptive_config(transcript: str, base_config: Dict[str, Any] = None) -> Dict[str, Any]:
        """Adaptively configure parameters based on content length."""
        base_config = base_config or {}
        content_length = len(transcript)
        num_lines = len(transcript.split('\n'))
        
        logger.info(f"Adapting config for content length: {content_length} chars, {num_lines} lines")
        
        # For very short content (like the Rick Astley lyrics ~2000 chars)
        if content_length < 3000:
            chunk_size = min(1000, content_length // 3)  # Aim for at least 3 chunks
            min_chapter_duration = 10  # Short duration for song-like content
            logger.info(f"Short content detected, using chunk_size={chunk_size}, min_chapter_duration={min_chapter_duration}")
        # For medium content (3000-10000 chars)
        elif content_length < 10000:
            chunk_size = min(2000, content_length // 4)
            min_chapter_duration = 30
            logger.info(f"Medium content detected, using chunk_size={chunk_size}, min_chapter_duration={min_chapter_duration}")
        else:
            # For longer content, use default or provided values
            chunk_size = base_config.get('chunk_size', 4000)
            min_chapter_duration = base_config.get('min_chapter_duration', 60)
            logger.info(f"Long content detected, using chunk_size={chunk_size}, min_chapter_duration={min_chapter_duration}")
        
        # Override with any provided config values
        config = {
            'chunk_size': chunk_size,
            'min_chapter_duration': min_chapter_duration,
            'temperature': base_config.get('temperature', 0.3)
        }
        
        return config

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
        logger.debug(f"Invalid timestamp format: {timestamp}")
        return 0.0
    
    # Extract time part
    time_str = timestamp.strip('[]')
    if not time_str:
        logger.debug(f"Empty timestamp after stripping brackets: {timestamp}")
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
            result = hours * 3600 + minutes * 60 + seconds
            logger.debug(f"Parsed timestamp {timestamp} to {result} seconds")
            return result
        elif len(parts) == 2:
            minutes, seconds = map(float, parts)
            result = minutes * 60 + seconds
            logger.debug(f"Parsed timestamp {timestamp} to {result} seconds")
            return result
        else:
            result = float(parts[0])
            logger.debug(f"Parsed timestamp {timestamp} to {result} seconds")
            return result
    except Exception as e:
        logger.warning(f"Error parsing timestamp {timestamp}: {e}")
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
        
    logger.info(f"Before merging: {len(chapters)} chapters - {chapters}")
    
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
        
        logger.info(f"Checking chapter gap: current({current_start}) - last({last_start}) = {current_start - last_start} seconds vs min {min_duration} seconds")
        
        if current_start - last_start >= min_duration:
            merged.append(chapter)
        else:
            logger.info(f"Skipping chapter '{chapter['title']}' as it's too close to previous chapter")
    
    logger.info(f"After merging: {len(merged)} chapters")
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
    
    logger.info(f"Transcript has {len(lines)} lines, has_timestamps: {has_timestamps}")
    logger.info(f"First few lines: {lines[:5]}")
    
    if not has_timestamps:
        # For non-timestamped content, split into roughly equal chunks
        total_chars = sum(len(line) for line in lines)
        chars_per_chunk = total_chars // max(1, (total_chars // chunk_size))
        
        logger.info(f"No timestamps, splitting {total_chars} chars into chunks of ~{chars_per_chunk} chars")
        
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
                    logger.debug(f"Parsed timestamp {timestamp_str} to {current_time} seconds")
                    
                    # Start new chunk if this is the first line
                    if chunk_start_time is None:
                        chunk_start_time = current_time
                        logger.debug(f"Starting new chunk at {current_time} seconds")
            except Exception as e:
                logger.warning(f"Error parsing timestamp {timestamp_str}: {e}")
                pass  # Skip timestamp parsing if format is invalid
        
        current_size += len(line)
        current_chunk.append(line)
        
        # Split chunk if it exceeds size limit or represents about 2-3 minutes of content
        if current_size >= chunk_size or (chunk_start_time is not None and 'current_time' in locals() and current_time - chunk_start_time >= 180):
            chunks.append('\n'.join(current_chunk))
            logger.debug(f"Creating chunk of size {current_size} chars, time span: {chunk_start_time} to {current_time if 'current_time' in locals() else 'unknown'}")
            current_chunk = []
            current_size = 0
            chunk_start_time = current_time if 'current_time' in locals() else None
    
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    logger.info(f"Split transcript into {len(chunks)} chunks")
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

        # Get adaptive config based on content length
        transcript = context["transcript"]
        adaptive_config = ChapterConfig.get_adaptive_config(transcript, self.cfg.__dict__)
        
        config = ChapterConfig(
            transcript=transcript,
            output_dir=context.artifacts_dir,
            chunk_size=adaptive_config["chunk_size"],
            min_chapter_duration=adaptive_config["min_chapter_duration"],
            temperature=adaptive_config["temperature"]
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
        logger.info(f"Processing {len(chapters)} timestamped chapters with min_duration {config.min_chapter_duration}")
        for ch in chapters:
            logger.info(f"  - Chapter: '{ch.get('title', '')}' at {ch.get('start_time', 0)} seconds")
            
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
            logger.info(f"Created chapter {i+1}: '{processed_chapter.title}' from {processed_chapter.start} to {processed_chapter.end or 'end'}")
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
            logger.info(f"Chunk {chunk_index+1} first 100 chars: {chunk[:100]}...")
            
            # Use asyncio.shield to prevent cancellation during API call
            response = await asyncio.shield(
                self.chat(
                    context,
                    messages=[
                        {"role": "system", "content": 'You are a precise assistant that detects logical chapters in content. Your output must be valid JSON with this exact format:\n{\n    "title": "Chapter title",\n    "start_time": start_time_in_seconds,\n    "end_time": end_time_in_seconds,\n    "summary": "Brief chapter summary"\n}\n\nThe start_time and end_time must be numbers (not strings). Title and summary must be strings.'},
                        {"role": "user", "content": f"Analyze this content and identify a logical chapter break. Return a single chapter object in JSON format. If there are timestamps like [HH:MM:SS], use them to determine the chapter start time in seconds. Important: Use exact timestamps from the content, don't make them up.\n\n{chunk}"}
                    ],
                    temperature=temperature,
                    response_format={"type": "json_object"}
                )
            )

            if response and "content" in response:
                chapter = json.loads(response["content"])
                if all(key in chapter for key in ["title", "start_time", "end_time", "summary"]):
                    logger.info(f"Detected chapter: {chapter['title']} at start_time {chapter['start_time']}")
                    return chapter
                else:
                    logger.warning(f"Invalid chapter format in response: {response['content']}")
            else:
                logger.warning(f"Empty or invalid response from AI for chunk {chunk_index+1}")
        except asyncio.CancelledError:
            logger.warning(f"Chunk {chunk_index+1} processing cancelled during API call")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse chapter JSON in chunk {chunk_index+1}: {e}, content: {response.get('content', '')}")
        except Exception as e:
            logger.error(f"Failed to process chunk {chunk_index+1}: {e}")
        
        return None

if __name__ == "__main__":
    # CLI debugging mode
    import argparse
    import os
    from src.core.plugin_executor import PluginExecutor
    
    # Setup argument parser
    parser = argparse.ArgumentParser(description="Debug Chapter Detection Plugin")
    parser.add_argument("--transcript", required=True, help="Path to transcript file")
    parser.add_argument("--artifacts-dir", default="./debug_artifacts", help="Output directory for artifacts")
    parser.add_argument("--chunk-size", type=int, default=4000, help="Chunk size for processing")
    parser.add_argument("--min-chapter-duration", type=int, default=60, help="Minimum duration between chapters")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="Logging level")
    
    args = parser.parse_args()
    
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    
    # Ensure output directory exists
    os.makedirs(args.artifacts_dir, exist_ok=True)
    
    # Load transcript
    logger.info(f"Loading transcript from {args.transcript}")
    with open(args.transcript, "r") as f:
        transcript_text = f.read()
    
    logger.info(f"Transcript loaded: {len(transcript_text)} chars, configuring plugin...")
    
    # Configure plugin
    plugin_config = {
        "chunk_size": args.chunk_size,
        "min_chapter_duration": args.min_chapter_duration
    }
    
    # Execute plugin
    async def run_plugin():
        logger.info("Initializing plugin executor...")
        executor = PluginExecutor()
        
        logger.info("Running chapter detection plugin...")
        result = await executor.execute_plugin(
            "chapter_detect",
            {"transcript": transcript_text},
            args.artifacts_dir,
            plugin_config
        )
        
        logger.info(f"Plugin execution complete. Result: {result}")
        return result
    
    # Run the async function
    if __name__ == "__main__":
        import asyncio
        loop = asyncio.get_event_loop()
        result = loop.run_until_complete(run_plugin())
        
        # Print chapter info
        if "chapters" in result:
            logger.info(f"Detected {len(result['chapters'])} chapters:")
            for i, chapter in enumerate(result["chapters"]):
                logger.info(f"Chapter {i+1}: {chapter['title']}")
                logger.info(f"  Start: {chapter['start']} seconds")
                logger.info(f"  End: {chapter['end']} seconds")
                logger.info(f"  Summary: {chapter['summary'][:100]}...")
        else:
            logger.error("No chapters detected")