from typing import Dict, Any, List, Protocol, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
import time
import sys  # For CLI debugging
import re # Added import

logger = logging.getLogger(__name__)
# Set up more detailed logging for debugging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

# Custom Exception
class ChunkProcessingError(Exception):
    """Custom exception for errors during chunk processing."""
    pass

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
    seconds_val = int(seconds % 60) # Renamed to avoid conflict with module
    return f"{hours:02d}:{minutes:02d}:{seconds_val:02d}"

def parse_timestamp(timestamp_str_from_line_prefix: str) -> float:
    """Parse timestamp string (e.g., '[00:12:34.567]' or '[12:34]') to seconds."""
    if not timestamp_str_from_line_prefix:
        return 0.0

    # Attempt to extract content only from the first pair of square brackets
    match = re.match(r"\s*\[(.*?)\]", timestamp_str_from_line_prefix)
    if not match:
        logger.debug(f"No bracket pattern found in: '{timestamp_str_from_line_prefix}'")
        return 0.0
    
    time_content = match.group(1).strip()

    if not time_content:
        logger.debug(f"Empty content inside brackets for: '{timestamp_str_from_line_prefix}'")
        return 0.0

    # Check if it remotely looks like a timestamp (contains digits)
    if not any(char.isdigit() for char in time_content):
        logger.debug(f"No digits in potential timestamp content '{time_content}' from '{timestamp_str_from_line_prefix}'")
        return 0.0
        
    try:
        main_part = time_content
        milliseconds_str = "0" # String for milliseconds

        # Handle potential milliseconds, split by the LAST dot.
        if '.' in time_content:
            parts_dot = time_content.rsplit('.', 1)
            # Check if the part after dot is all digits and there's something before the dot or the part before is empty (e.g. ".123")
            if len(parts_dot) == 2 and parts_dot[1].isdigit():
                # Check if the main part is empty (e.g. ".123") or contains digits/colons (e.g. "12:34.567" or "123.456")
                # This avoids treating "some.text.123" as time if "some.text" is not time-like.
                # A simple check: if main_part is empty, or contains a colon, or is all digits itself.
                potential_main_part = parts_dot[0]
                if potential_main_part == "" or ':' in potential_main_part or potential_main_part.replace(':','').isdigit():
                     main_part = potential_main_part
                     milliseconds_str = parts_dot[1]
                # Else, the dot is not for milliseconds, keep main_part as full time_content

        parts = main_part.split(':')
        total_seconds = 0.0

        if len(parts) == 3: # HH:MM:SS
            h_str, m_str, s_str = parts
            # Ensure parts are valid numbers before float conversion
            if not (h_str.replace('.','',1).isdigit() and m_str.replace('.','',1).isdigit() and s_str.replace('.','',1).isdigit()):
                raise ValueError("Non-numeric parts in HH:MM:SS")
            h, m, s = float(h_str), float(m_str), float(s_str)
            if not (0 <= m < 60 and 0 <= s < 60):
                raise ValueError("Minute or second out of range 0-59")
            total_seconds = h * 3600 + m * 60 + s
        elif len(parts) == 2: # MM:SS
            m_str, s_str = parts
            if not (m_str.replace('.','',1).isdigit() and s_str.replace('.','',1).isdigit()):
                raise ValueError("Non-numeric parts in MM:SS")
            m, s = float(m_str), float(s_str)
            if not (0 <= m < 60 and 0 <= s < 60):
                raise ValueError("Minute or second out of range 0-59")
            total_seconds = m * 60 + s
        elif len(parts) == 1: # SS or S (just seconds)
            s_str = parts[0]
            if not s_str.replace('.','',1).isdigit():
                 raise ValueError("Non-numeric part for seconds")
            total_seconds = float(s_str)
        else:
            logger.debug(f"Unexpected number of parts after splitting by ':' in '{main_part}' from '{timestamp_str_from_line_prefix}'")
            return 0.0

        # Add milliseconds if any
        if milliseconds_str != "0":
             total_seconds += float(f"0.{milliseconds_str}")

        logger.debug(f"Parsed timestamp '{timestamp_str_from_line_prefix}' to {total_seconds} seconds (from content '{time_content}')")
        return total_seconds

    except ValueError as ve: 
        logger.debug(f"ValueError parsing timestamp content '{time_content}' from '{timestamp_str_from_line_prefix}': {ve}")
        return 0.0
    except Exception as e: 
        logger.warning(f"Generic error parsing timestamp content '{time_content}' from '{timestamp_str_from_line_prefix}': {e}", exc_info=True)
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
        json.dumps(chapters_json, indent=2),
        subdir="json"
    )
    
    # Generate readable chapter list
    chapter_text_list = []
    for chapter in result.chapters:
        start_time = format_timestamp(chapter.start)
        chapter_text_list.append(f"[{start_time}] {chapter.title}\n{chapter.summary}\n")
    
    # Join the text content
    full_chapter_text = "\n".join(chapter_text_list)
    logger.debug(f"ChapterDetectPlugin: Prepared chapters.txt content with length {len(full_chapter_text)}.")

    # Save the text artifact
    save_path_str = None
    try:
        relative_save_path = await context.save_artifact(
            "chapters.txt",
            full_chapter_text,
            subdir="text"
        )
        save_path = context.artifacts_dir / relative_save_path

        logger.info(f"ChapterDetectPlugin: save_artifact for chapters.txt finished, path: {relative_save_path}")
        
        # ADDED: Verify file content immediately after save
        if save_path and save_path.exists():
            try:
                content_on_disk = save_path.read_text()
                logger.info(f"ChapterDetectPlugin: Verification - Read back chapters.txt, length: {len(content_on_disk)}")
                if len(content_on_disk) != len(full_chapter_text):
                     logger.error(f"ChapterDetectPlugin: !!! CONTENT LENGTH MISMATCH ON DISK !!! Expected {len(full_chapter_text)}, got {len(content_on_disk)}")
            except Exception as read_err:
                logger.error(f"ChapterDetectPlugin: Failed to read back chapters.txt for verification: {read_err}")
        else:
             logger.error(f"ChapterDetectPlugin: chapters.txt path not found after save ({save_path})")

    except Exception as save_err:
         logger.error(f"ChapterDetectPlugin: Error during save_artifact for chapters.txt: {save_err}", exc_info=True)
         # Re-raise or handle as appropriate
         raise

    logger.info(f"Generated {len(result.chapters)} chapters")

def split_transcript(transcript: str, chunk_size: int = 8000) -> List[str]:
    """Split transcript into chunks for processing."""
    logger.debug(f"split_transcript: Received transcript type: {type(transcript)}, length: {len(transcript)}")
    logger.debug(f"split_transcript: Received transcript start: {transcript[:100]}...")
    logger.debug(f"split_transcript: Received transcript end: ...{transcript[-100:]}")
    
    # Split into lines and filter empty ones
    try:
        lines = [line.strip() for line in transcript.split('\n') if line.strip()]
        logger.debug(f"split_transcript: Split into {len(lines)} non-empty lines.")
    except Exception as e:
        logger.error(f"split_transcript: Failed during initial split/strip: {e}", exc_info=True)
        return [] # Return empty if split fails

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
    OUTPUT_TYPES = {"chapters", "transcript"}  # Produces chapter segments AND passes through transcript
    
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
        # transcript = context["transcript"] # OLD LINE
        # logger.debug(f"ChapterDetectPlugin: Received transcript of length {len(transcript)}.")
        # logger.debug(f"ChapterDetectPlugin: Received transcript start: {transcript[:100]}...")
        # logger.debug(f"ChapterDetectPlugin: Received transcript end: ...{transcript[-100:]}")

        # --- NEW LOGIC: Prioritize timestamped_transcript ---
        if "timestamped_transcript" in context:
            logger.info("Using 'timestamped_transcript' from context for chapter detection.")
            text_to_process = context["timestamped_transcript"]
        elif "transcript" in context:
            logger.warning("Using 'transcript' (plain text) from context for chapter detection. Timestamps may be inaccurate.")
            text_to_process = context["transcript"]
        else:
             # This case should be caught by validate_requirements if requirements includes 'transcript'
             raise ValueError("Missing required input: Neither 'timestamped_transcript' nor 'transcript' found in context.")

        logger.debug(f"ChapterDetectPlugin: Text to process length {len(text_to_process)}.")
        logger.debug(f"ChapterDetectPlugin: Text to process start: {text_to_process[:100]}...")
        logger.debug(f"ChapterDetectPlugin: Text to process end: ...{text_to_process[-100:]}")
        # --- END NEW LOGIC ---

        # Pass the *correct* text to get_adaptive_config and the main ChapterConfig
        adaptive_config = ChapterConfig.get_adaptive_config(text_to_process, self.cfg.__dict__)
        
        config = ChapterConfig(
            # transcript=context["transcript"], # OLD - Pass the text we decided to use
            transcript=text_to_process,      # NEW - Use the prioritized text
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

            logger.debug(f"Raw result from _detect_chapters has {len(result.chapters)} chapters.")

            # Update context with results
            context.update(update_context(result))
            logger.debug(f"Context chapters length after update_context: {len(context.get('chapters', []))}")

            # Save artifacts
            logger.debug(f"Calling save_artifacts with result containing {len(result.chapters)} chapters.")
            await asyncio.sleep(0.1) # Add small delay before saving
            await save_artifacts(context, result)
            
            logger.info("Chapter detection completed successfully")

        except Exception as e:
            logger.error(f"Chapter detection failed: {str(e)}")
            raise

    async def _detect_chapters(self, context: PipelineContext, config: ChapterConfig) -> ChapterResult:
        """Detect chapters sequentially in the transcript using OpenAI."""
        metadata = {
            "total_chunks": 0,
            "processed_chunks": 0,
            "errors": [],
            "has_timestamps": False
        }
        chapters_data_from_llm = [] # Renamed to avoid confusion with List[Chapter]
        processing_errors = [] # List to track chunk errors

        try:
            has_timestamps = _has_timestamps(config.transcript)
            metadata["has_timestamps"] = has_timestamps
            
            chunks = split_transcript(config.transcript, config.chunk_size)
            metadata["total_chunks"] = len(chunks)
            logger.info(f"Split transcript into {len(chunks)} chunks. Processing sequentially...")

            # --- Sequential Processing Loop --- 
            for i, chunk_text in enumerate(chunks):
                try:
                    logger.info(f"Processing chunk {i+1}/{len(chunks)} sequentially.")
                    chapter_dict = await self._process_chunk(
                        context, chunk_text, i, len(chunks), config.temperature
                    )
                    
                    if chapter_dict: # Should have data if no exception
                        chapter_dict['_original_chunk_text'] = chunk_text # Store the chunk text
                        chapters_data_from_llm.append(chapter_dict)
                        metadata["processed_chunks"] += 1
                        logger.debug(f"Successfully processed and appended chapter for chunk {i+1}")
                    else:
                         logger.error(f"_process_chunk for chunk {i+1} returned None unexpectedly (sequential).")
                         processing_errors.append({ "chunk": i+1, "error": "Internal error: _process_chunk returned None" })
                         metadata["errors"].append(f"Internal error in chunk {i+1}: _process_chunk returned None")
                
                except ChunkProcessingError as chunk_err:
                    logger.warning(f"Chunk {i+1} processing failed: {chunk_err}")
                    metadata["errors"].append(f"ChunkProcessingError in chunk {i+1}: {str(chunk_err)[:100]}...")
                    processing_errors.append({ "chunk": i+1, "error": str(chunk_err) })
                except Exception as e:
                    logger.error(f"Unexpected error processing chunk {i+1} sequentially: {e}", exc_info=True)
                    metadata["errors"].append(f"Unexpected error in chunk {i+1}: {str(e)}")
                    processing_errors.append({ "chunk": i+1, "error": f"Unexpected error: {e}" })
            # --- End Sequential Loop --- 

            logger.info(f"Finished processing all chunks sequentially. Success: {len(chapters_data_from_llm)}, Errors: {len(processing_errors)}")

            if processing_errors:
                 logger.warning(f"{len(processing_errors)} chunks failed processing out of {len(chunks)}.")
                 for err_info in processing_errors[:3]:
                      logger.warning(f"  - Chunk {err_info['chunk']} failed: {str(err_info['error'])[:150]}...")

            if not chapters_data_from_llm:
                logger.warning("No chapters were successfully detected after processing chunks.")
                metadata["chunk_processing_errors"] = processing_errors
                return ChapterResult(
                    chapters=[],
                    metadata={
                        **metadata,
                        "error": "No chapters could be detected due to processing errors or timeouts.",
                        "success": False
                    }
                )

            try:
                processed_final_chapters = await asyncio.wait_for(
                    self._process_timestamped_chapters(chapters_data_from_llm, config) if has_timestamps 
                    else self._process_untimed_chapters(chapters_data_from_llm, config),
                    timeout=30  # Timeout for final processing
                )
                
                return ChapterResult(
                    chapters=processed_final_chapters,
                    metadata={
                        **metadata,
                        "success": True,
                        "chapters_detected": len(processed_final_chapters)
                    }
                )
            except asyncio.TimeoutError:
                 logger.warning("Chapter post-processing timed out, returning raw chapters data from LLM")
                 metadata["errors"].append("Chapter post-processing timeout")
                 # Fallback: create Chapter objects from the raw LLM dicts, using their original chunk text
                 fallback_chapters = []
                 for i, llm_chapter_data in enumerate(chapters_data_from_llm):
                     fallback_chapters.append(Chapter(
                         start=llm_chapter_data.get("start_time", float(i)),
                         end=llm_chapter_data.get("end_time", float(i+1) if i < len(chapters_data_from_llm) -1 else None),
                         title=llm_chapter_data.get("title", f"Chapter {i+1} (Raw/Timeout)"),
                         summary=llm_chapter_data.get("summary", "Post-processing incomplete due to timeout"),
                         text=llm_chapter_data.get("_original_chunk_text", "") # Use stored chunk text
                     ))
                 return ChapterResult(
                     chapters=fallback_chapters,
                     metadata={
                         **metadata,
                         "success": "partial",
                         "error": "Chapter post-processing timed out",
                         "chapters_detected": len(fallback_chapters)
                     }
                 )

        except Exception as e:
            logger.error(f"Chapter detection failed: {str(e)}", exc_info=True)
            raise

    async def _process_timestamped_chapters(self, chapters_data_from_llm: List[Dict[str, Any]], config: ChapterConfig) -> List[Chapter]:
        """Process chapters with timestamps, including merging and text extraction."""
        logger.info(f"Processing {len(chapters_data_from_llm)} timestamped chapters with min_duration {config.min_chapter_duration}")
        for ch_data in chapters_data_from_llm:
            logger.info(f"  - LLM Chapter: '{ch_data.get('title', '')}' at {ch_data.get('start_time', 0)} seconds")
            # Add original chunk text if not already there (should be by _detect_chapters)
            if '_original_chunk_text' not in ch_data: # Should not happen if _detect_chapters is correct
                logger.warning("Missing '_original_chunk_text' in chapter_data for timestamped processing. Text extraction might be limited.")

        merged_llm_data = _merge_close_chapters(chapters_data_from_llm, config.min_chapter_duration)
        processed = []
        
        for i, chapter_llm_item in enumerate(merged_llm_data):
            end_time = merged_llm_data[i + 1]["start_time"] if i < len(merged_llm_data) - 1 else None
            actual_text = extract_chapter_text(config.transcript, chapter_llm_item["start_time"], end_time)
            
            processed_chapter = Chapter(
                start=chapter_llm_item["start_time"],
                end=end_time,
                title=chapter_llm_item["title"],
                summary=chapter_llm_item["summary"],
                text=actual_text if actual_text else chapter_llm_item.get("_original_chunk_text", "") # Fallback to chunk text
            )
            logger.info(f"Created chapter {i+1}: '{processed_chapter.title}' from {processed_chapter.start} to {processed_chapter.end or 'end'} with text length {len(processed_chapter.text)}")
            processed.append(processed_chapter)
        
        return processed

    async def _process_untimed_chapters(self, chapters_data_from_llm: List[Dict[str, Any]], config: ChapterConfig) -> List[Chapter]:
        """Process chapters without timestamps, using sequential indices and original chunk text."""
        processed = []
        for i, chapter_llm_item in enumerate(chapters_data_from_llm):
            # For untimed chapters from chunked text, the text is the original chunk
            chapter_text = chapter_llm_item.get("_original_chunk_text", "")
            processed_chapter = Chapter(
                start=float(i),  # Use sequential float for consistency as a general ordering
                end=float(i + 1), # This end time is conceptual for ordering
                title=chapter_llm_item["title"],
                summary=chapter_llm_item["summary"],
                text=chapter_text 
            )
            logger.info(f"Created untimed chapter {i+1}: '{processed_chapter.title}' with text length {len(processed_chapter.text)}")
            processed.append(processed_chapter)
        
        return processed

    async def _process_chunk(self, context: PipelineContext, chunk: str, chunk_index: int, total_chunks: int, temperature: float) -> Optional[Dict[str, Any]]:
        """Process a single chunk and return a chapter if valid."""
        response_content = None  # Define outside try block
        try:
            logger.debug(f"Chunk {chunk_index+1}: Processing chunk of {len(chunk)} characters.")
            prompt_messages=[
                {"role": "system", "content": 'You are a precise assistant that detects logical chapters in content. Your output must be valid JSON with this exact format:\n{\n    "title": "Chapter title",\n    "start_time": start_time_in_seconds,\n    "end_time": end_time_in_seconds,\n    "summary": "Brief chapter summary"\n}\n\nThe start_time and end_time must be numbers (not strings). Title and summary must be strings.'},
                {"role": "user", "content": f"Analyze this content and identify a logical chapter break. Return a single chapter object in JSON format. If there are timestamps like [HH:MM:SS], use them to determine the chapter start time in seconds. Important: Use exact timestamps from the content, don't make them up.\n\n{chunk}"}
            ]
            logger.debug(f"Chunk {chunk_index+1}: Sending request to LLM.")
            # Use asyncio.shield to prevent cancellation during API call
            response = await asyncio.shield(
                self.chat(
                    context,
                    messages=prompt_messages,
                    temperature=temperature,
                    response_format={"type": "json_object"}
                )
            )
            logger.debug(f"Chunk {chunk_index+1}: Received LLM response: {response}")

            if not response or "content" not in response:
                logger.warning(f"Chunk {chunk_index+1}: LLM response was empty or invalid.")
                raise ChunkProcessingError(f"Empty or invalid LLM response for chunk {chunk_index+1}")

            response_content = response["content"]
            logger.debug(f"Chunk {chunk_index+1}: Parsing JSON content: {response_content[:200]}...") # Log start of content
            chapter = json.loads(response_content)
            logger.debug(f"Chunk {chunk_index+1}: Parsed chapter data: {chapter}")

            required_keys = ["title", "start_time", "end_time", "summary"]
            if not all(key in chapter for key in required_keys):
                missing_keys = [key for key in required_keys if key not in chapter]
                logger.warning(f"Chunk {chunk_index+1}: Invalid chapter format - missing keys: {missing_keys}. Response: {response_content}")
                raise ChunkProcessingError(f"Missing required keys ({missing_keys}) in chapter JSON for chunk {chunk_index+1}")

            # Basic type validation (can be enhanced)
            type_errors = []
            if not isinstance(chapter.get("start_time"), (int, float)): type_errors.append("start_time")
            if not isinstance(chapter.get("end_time"), (int, float)): type_errors.append("end_time")
            if not isinstance(chapter.get("title"), str): type_errors.append("title")
            if not isinstance(chapter.get("summary"), str): type_errors.append("summary")

            if type_errors:
                logger.warning(f"Chunk {chunk_index+1}: Invalid data types for keys {type_errors} in chapter format: {chapter}")
                raise ChunkProcessingError(f"Invalid data types ({type_errors}) in chapter JSON for chunk {chunk_index+1}")

            logger.info(f"Chunk {chunk_index+1}: Successfully detected chapter: {chapter['title']} at start_time {chapter['start_time']}")
            return chapter # Return the valid chapter dict

        except asyncio.CancelledError:
            logger.warning(f"Chunk {chunk_index+1} processing cancelled during API call")
            raise # Re-raise CancelledError to be handled by gather
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse chapter JSON in chunk {chunk_index+1}: {e}, content: {response_content}")
            raise ChunkProcessingError(f"JSONDecodeError for chunk {chunk_index+1}: {e}") from e
        except ChunkProcessingError: # Re-raise specific processing errors
            raise
        except Exception as e:
            # Catch any other unexpected error during processing
            logger.error(f"Unexpected error processing chunk {chunk_index+1}: {e}", exc_info=True)
            raise ChunkProcessingError(f"Unexpected error for chunk {chunk_index+1}: {e}") from e

        # This part should not be reachable if errors are raised
        # return None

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