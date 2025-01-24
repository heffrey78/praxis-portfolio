from typing import Dict, Any, List, Protocol, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
from avct.core.openai_client import OpenAIClient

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

# Protocol for chapter detectors
class ChapterDetector(Protocol):
    async def detect_chapters(self, config: ChapterConfig) -> ChapterResult: ...

def format_timestamp(seconds: float) -> str:
    """Format timestamp in HH:MM:SS format."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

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

# Pure functions for chapter detection
async def detect_chapters_in_chunk(client: OpenAIClient, chunk: str, chunk_index: int, total_chunks: int) -> List[Dict[str, Any]]:
    """Detect chapters in a single transcript chunk."""
    prompt = f"""You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content.

Your task is to analyze this transcribed text segment and identify logical chapter breaks.
The text contains timestamps in the format [HH:MM:SS.NNNNNN] at the start of each line.

Focus on detecting major topic transitions and natural breaks in the content. Look for:
1. Changes in subject matter or topic
2. Transitions between different segments (e.g. "moving on to", "next", "let's talk about")
3. Natural breaks in the flow of discussion
4. Introduction of new topics or themes
5. Shifts in context (e.g. from technical analysis to personal stories)

You MUST return a JSON object with a "chapters" key containing an array of chapter objects.
Each chapter object MUST have:
1. "start": timestamp from the text (e.g. "[0:00:00.640000]")
2. "title": clear, concise chapter title (max 50 chars)
3. "summary": brief chapter summary (1-2 sentences)

Example format:
{{
    "chapters": [
        {{
            "start": "[0:00:00.640000]",
            "title": "Introduction and Overview",
            "summary": "Welcome and introduction to the video topics"
        }},
        {{
            "start": "[0:01:16.940]",
            "title": "Tesla Stock Analysis",
            "summary": "Analysis of Tesla stock performance and price targets"
        }}
    ]
}}

Important:
- Each chapter should be a meaningful segment (typically 1-5 minutes long)
- Chapter titles should be descriptive but concise
- Look for clear topic transitions in the speaker's words
- If unsure about a transition, don't create a chapter break

Here is the text to analyze{' (part ' + str(chunk_index+1) + '/' + str(total_chunks) + ')' if total_chunks > 1 else ''}:

{chunk}"""

    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a precise and knowledgeable assistant specializing in detecting logical breaks and transitions in content. You MUST return ONLY valid JSON with NO additional text."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []

        # Parse the response
        chapters = json.loads(response["content"])
        
        # Handle both list and dictionary responses
        if isinstance(chapters, dict):
            if "chapters" in chapters:
                chapters = chapters["chapters"]
            else:
                # Try to find any array in the response
                for key, value in chapters.items():
                    if isinstance(value, list):
                        chapters = value
                        break
        
        return chapters if isinstance(chapters, list) else []
        
    except Exception as e:
        logging.error(f"Failed to detect chapters in chunk {chunk_index+1}: {e}")
        return []

def create_mock_chapters(config: ChapterConfig) -> ChapterResult:
    """Create mock chapters for testing."""
    return ChapterResult(chapters=[
        Chapter(
            start=0.0,
            end=120.0,
            title="Introduction",
            summary="Opening remarks and overview",
            text="This is the introduction section"
        ),
        Chapter(
            start=120.0,
            end=240.0,
            title="Main Topic",
            summary="Discussion of the main subject",
            text="This is the main topic section"
        ),
        Chapter(
            start=240.0,
            end=None,
            title="Conclusion",
            summary="Closing thoughts and summary",
            text="This is the conclusion section"
        )
    ])

def extract_chapter_text(transcript: str, start_time: float, end_time: Optional[float]) -> str:
    """Extract text content for a chapter from the transcript."""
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

async def detect_chapters(client: OpenAIClient, config: ChapterConfig) -> ChapterResult:
    """Detect chapters in the transcript."""
    # Split transcript into chunks
    chunks = [config.transcript[i:i + config.chunk_size] 
             for i in range(0, len(config.transcript), config.chunk_size)]

    # Process chunks in parallel
    tasks = [
        detect_chapters_in_chunk(client, chunk, i, len(chunks))
        for i, chunk in enumerate(chunks)
    ]
    
    chunk_results = await asyncio.gather(*tasks)
    all_chapters = [chapter for chapters in chunk_results for chapter in chapters]

    if not all_chapters:
        return ChapterResult(chapters=[])

    # Sort chapters by start time and merge close chapters
    all_chapters.sort(key=lambda x: parse_timestamp(x["start"]))
    merged_chapters = []

    for chapter in all_chapters:
        if not merged_chapters:
            merged_chapters.append(chapter)
            continue
        
        last_chapter = merged_chapters[-1]
        current_start = parse_timestamp(chapter["start"])
        last_start = parse_timestamp(last_chapter["start"])
        
        if current_start - last_start < config.min_chapter_duration:
            # Skip this chapter as it's too close to the previous one
            continue
        
        merged_chapters.append(chapter)

    # Process chapters to include text content
    processed_chapters = []
    for i, chapter in enumerate(merged_chapters):
        start_time = parse_timestamp(chapter["start"])
        
        # Calculate end time
        end_time = None
        if i < len(merged_chapters) - 1:
            end_time = parse_timestamp(merged_chapters[i + 1]["start"])

        # Create Chapter object
        processed_chapter = Chapter(
            start=start_time,
            end=end_time,
            title=chapter["title"],
            summary=chapter["summary"],
            text=extract_chapter_text(config.transcript, start_time, end_time)
        )
        processed_chapters.append(processed_chapter)

    return ChapterResult(chapters=processed_chapters)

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

def save_artifacts(context: AVCTContext, result: ChapterResult) -> None:
    """Save chapter artifacts to files."""
    # Save full chapter data
    context.save_artifact("chapters.json", json.dumps([{
        "start": chapter.start,
        "end": chapter.end,
        "title": chapter.title,
        "summary": chapter.summary,
        "text": chapter.text
    } for chapter in result.chapters], indent=2))
    
    # Save chapter summaries
    chapter_summaries = [{
        "title": chapter.title,
        "summary": chapter.summary,
        "start_time": chapter.start,
        "end_time": chapter.end
    } for chapter in result.chapters]
    context.save_artifact("chapter_summaries.json", json.dumps(chapter_summaries, indent=2))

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

    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        chunk_size: int = 4000,
        min_chapter_duration: int = 60,
        temperature: float = 0.3,
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.chunk_size = chunk_size
        self.min_chapter_duration = min_chapter_duration
        self.temperature = temperature
        self.mock_mode = mock_mode
        
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.chunk_size = config.get("chunk_size", self.chunk_size)
            self.min_chapter_duration = config.get("min_chapter_duration", self.min_chapter_duration)
            self.temperature = config.get("temperature", self.temperature)

    async def run(self, context: AVCTContext) -> None:
        """Run the chapter detection plugin."""
        if "transcript" not in context:
            raise ValueError("No transcript found in context")
            
        transcript = context["transcript"]
        if not transcript:
            logger.warning("Empty transcript provided")
            return

        config = ChapterConfig(
            transcript=transcript,
            output_dir=context.artifacts_dir,
            chunk_size=self.chunk_size,
            min_chapter_duration=self.min_chapter_duration,
            temperature=self.temperature
        )

        try:
            logger.info("Starting chapter detection")
            
            result = (
                create_mock_chapters(config) if self.mock_mode
                else await detect_chapters(self.openai_client, config)
            )
            
            if not result.chapters:
                logger.warning("No chapters detected")
                return
                
            # Update context with results
            context.update(update_context(result))
            
            # Save chapter data as JSON
            context.save_artifact(
                "chapters.json",
                json.dumps(update_context(result), indent=2)
            )
            
            # Save human-readable format
            text_content = []
            for i, chapter in enumerate(result.chapters, 1):
                start_time = format_timestamp(chapter.start)
                end_time = format_timestamp(chapter.end) if chapter.end else "END"
                
                text_content.extend([
                    f"\nChapter {i}: {chapter.title}",
                    f"Time: {start_time} - {end_time}",
                    f"Summary: {chapter.summary}",
                    f"\nContent:\n{chapter.text}\n",
                    "-" * 80
                ])
            
            context.save_artifact(
                "chapters.txt",
                "\n".join(text_content)
            )
            
            logger.info(f"Detected {len(result.chapters)} chapters")
            
        except Exception as e:
            logger.error(f"Failed to detect chapters: {str(e)}")
            raise 