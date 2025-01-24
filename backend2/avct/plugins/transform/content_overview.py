from typing import Dict, Any, List, Protocol, Tuple
from dataclasses import dataclass, field
import json
import logging
import asyncio
import tiktoken
import re
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
from avct.core.openai_client import OpenAIClient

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

# Protocol for overview generators
class ContentOverviewer(Protocol):
    async def generate_overview(self, config: OverviewConfig) -> OverviewResult: 
        """Generate content overview."""
        ...

# Pure functions for overview generation
async def generate_summary(client: OpenAIClient, transcript: str) -> str:
    """Generate a concise overview summary of the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the overview."},
                {"role": "user", "content": f"Please provide a concise overview summary of this transcript:\n\n{transcript}"}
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

async def extract_key_points(client: OpenAIClient, transcript: str) -> List[str]:
    """Extract key points from the transcript."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with a 'key_points' array containing the important points."},
                {"role": "user", "content": f"Please extract 3-5 key points from this transcript:\n\n{transcript}"}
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

async def generate_key_questions(client: OpenAIClient, transcript: str) -> List[str]:
    """Generate key questions that the content answers."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a skilled content analyzer. Return your response as a JSON object with a 'questions' array containing the key questions."},
                {"role": "user", "content": f"Please generate 2-3 key questions that this content answers:\n\n{transcript}"}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return []
            
        return json.loads(response["content"])["questions"]
    except Exception as e:
        logging.error(f"Failed to generate key questions: {e}")
        return []

def create_mock_overview(config: OverviewConfig) -> OverviewResult:
    """Create mock overview data for testing."""
    return OverviewResult(
        overview="This is a mock overview of the content that spans multiple paragraphs to provide a high-level understanding.",
        key_points=[
            "First key point about the content",
            "Second important observation",
            "Third significant insight"
        ],
        key_questions=[
            "What are the main implications?",
            "How does this relate to other topics?",
            "What future developments might we expect?"
        ]
    )

def count_tokens(text: str, model: str = "gpt-3.5-turbo-0125") -> int:
    """Count the number of tokens in a text string."""
    try:
        encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except Exception as e:
        # Fallback to rough estimate if tiktoken fails
        logger.warning(f"Failed to count tokens with tiktoken: {e}. Using rough estimate.")
        return len(text) // 4

def detect_content_type(text: str) -> str:
    """Detect the type of content based on its structure."""
    # Check for timestamps [00:00:00] or [00:00]
    if re.search(r'\[\d{2}:\d{2}(?::\d{2})?\]', text):
        return "transcript"
    # Check for markdown headings
    elif re.search(r'^#{1,6}\s', text, re.MULTILINE):
        return "markdown"
    else:
        return "plain"

def split_by_timestamps(text: str, chunk_duration: int = 600) -> List[str]:
    """Split transcript by timestamp ranges (default 10 minutes)."""
    chunks = []
    current_chunk = []
    last_timestamp = 0
    
    for line in text.split('\n'):
        # Extract timestamp if present
        match = re.search(r'\[(\d{2}):(\d{2})(?::(\d{2}))?\]', line)
        if match:
            groups = match.groups()
            minutes = int(groups[0]) * 60 + int(groups[1])
            seconds = int(groups[2]) if groups[2] else 0
            current_time = minutes * 60 + seconds
            
            if current_time - last_timestamp >= chunk_duration and current_chunk:
                chunks.append('\n'.join(current_chunk))
                current_chunk = []
                last_timestamp = current_time
        
        current_chunk.append(line)
    
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks

def split_markdown(text: str, max_tokens: int, model: str) -> List[str]:
    """Split markdown content by headings, then paragraphs."""
    chunks = []
    current_chunk = []
    current_size = 0
    
    # Split on markdown headings
    sections = re.split(r'(^#{1,6}\s.*$)', text, flags=re.MULTILINE)
    
    for section in sections:
        section_size = count_tokens(section, model)
        
        if section.strip().startswith('#'):
            # This is a heading - start new chunk if current is too big
            if current_size > 0 and current_size + section_size > max_tokens:
                chunks.append('\n'.join(current_chunk))
                current_chunk = []
                current_size = 0
            current_chunk.append(section)
            current_size += section_size
        else:
            # Split content into paragraphs
            paragraphs = section.split('\n\n')
            for para in paragraphs:
                para_size = count_tokens(para, model)
                
                if para_size > max_tokens:
                    # Paragraph too big, split into sentences
                    sentences = re.split(r'(?<=[.!?])\s+', para)
                    sentence_chunk = []
                    sentence_size = 0
                    
                    for sentence in sentences:
                        sent_size = count_tokens(sentence, model)
                        if sentence_size + sent_size > max_tokens and sentence_chunk:
                            if current_chunk:
                                chunks.append('\n'.join(current_chunk))
                            chunks.append('\n'.join(sentence_chunk))
                            sentence_chunk = [sentence]
                            sentence_size = sent_size
                            current_chunk = []
                            current_size = 0
                        else:
                            sentence_chunk.append(sentence)
                            sentence_size += sent_size
                    
                    if sentence_chunk:
                        if current_chunk:
                            chunks.append('\n'.join(current_chunk))
                        chunks.append('\n'.join(sentence_chunk))
                        current_chunk = []
                        current_size = 0
                elif current_size + para_size > max_tokens and current_chunk:
                    chunks.append('\n'.join(current_chunk))
                    current_chunk = [para]
                    current_size = para_size
                else:
                    current_chunk.append(para)
                    current_size += para_size
    
    if current_chunk:
        chunks.append('\n'.join(current_chunk))
    
    return chunks

def split_transcript(transcript: str, chunk_size: int = 8000, model: str = "gpt-3.5-turbo-0125") -> List[str]:
    """Split content based on its type and structure."""
    # Reserve tokens for system message and response
    available_tokens = chunk_size - 1000
    
    content_type = detect_content_type(transcript)
    
    if content_type == "transcript":
        # Split by timestamp ranges first
        chunks = split_by_timestamps(transcript)
        # Further split any chunks that are too large
        final_chunks = []
        for chunk in chunks:
            if count_tokens(chunk, model) > available_tokens:
                final_chunks.extend(split_markdown(chunk, available_tokens, model))
            else:
                final_chunks.append(chunk)
        return final_chunks
    else:
        # For markdown or plain text, use markdown splitter
        return split_markdown(transcript, available_tokens, model)

async def process_chunk(client: OpenAIClient, chunk: str) -> Dict[str, Any]:
    """Process a single chunk using a faster model."""
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "Extract key information from this content chunk. Be concise."},
                {"role": "user", "content": f"Please provide a brief summary and key points from this text:\n\n{chunk}"}
            ],
            temperature=0.2,
            model="gpt-3.5-turbo-0125"  # Faster model for map step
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
    except Exception as e:
        logging.error(f"Failed to process chunk: {e}")
        return {"summary": "", "points": []}

async def combine_results(client: OpenAIClient, chunk_results: List[Dict[str, Any]]) -> OverviewResult:
    """Combine chunk results into final overview using a more capable model."""
    # Combine all summaries and points
    all_summaries = "\n\n".join(r["summary"] for r in chunk_results if r["summary"])
    all_points = [p for r in chunk_results for p in r["points"]]
    
    try:
        response = await client.chat(
            messages=[
                {"role": "system", "content": "You are a concise content analyzer. Return your response as a JSON object with three fields: 'summary' (a concise overview), 'key_points' (3-5 main points), and 'questions' (2-3 key questions the content answers)."},
                {"role": "user", "content": f"Please analyze and combine this information into a final overview:\n\nSummaries:\n{all_summaries}\n\nKey Points:\n{', '.join(all_points)}"}
            ],
            temperature=0.2,
            model="gpt-4o-mini",  # More capable model for reduce step
            response_format={"type": "json_object"}
        )
        
        if not response or "content" not in response:
            return OverviewResult(overview="", key_points=[], key_questions=[])
            
        result = json.loads(response["content"])
        return OverviewResult(
            overview=result["summary"],
            key_points=result["key_points"],
            key_questions=result["questions"]
        )
    except Exception as e:
        logging.error(f"Failed to combine results: {e}")
        return OverviewResult(overview="", key_points=[], key_questions=[])

async def generate_overview(client: OpenAIClient, config: OverviewConfig) -> OverviewResult:
    """Generate complete content overview using map-reduce for long transcripts."""
    # Split transcript into chunks
    chunks = split_transcript(config.transcript, config.chunk_size)
    
    # Process chunks in parallel (map step)
    chunk_results = await asyncio.gather(
        *[process_chunk(client, chunk) for chunk in chunks]
    )
    
    # Combine results (reduce step)
    return await combine_results(client, chunk_results)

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

class ContentOverviewPlugin(PluginBase):
    """Plugin for generating high-level content overviews using OpenAI.
    
    Requirements:
        - transcript: Text content to analyze
        
    Outputs:
        - overview: Dictionary containing:
            - overview: High-level overview of the content
            - key_points: List of main points
            - key_questions: List of questions the content answers
            - metadata: Processing metadata
        
    Config Options:
        - temperature: Temperature for OpenAI API calls (default: 0.3)
        - mock_mode: If True, returns mock overview instead of processing (default: False)
    """
    
    requirements = ["transcript"]
    outputs = ["overview"]

    def __init__(
        self,
        openai_client=None,
        artifact_manager=None,
        config=None,
        temperature: float = 0.3,
        mock_mode: bool = False
    ):
        super().__init__(openai_client, artifact_manager, config)
        self.temperature = temperature
        self.mock_mode = mock_mode
        
        if config:
            self.mock_mode = config.get("mock_mode", self.mock_mode)
            self.temperature = config.get("temperature", self.temperature)
            
    async def run(self, context: AVCTContext) -> None:
        """Run the content overview plugin."""
        if "transcript" not in context:
            raise ValueError("No transcript found in context")
            
        transcript = context["transcript"]
        if not transcript:
            logger.warning("Empty transcript provided")
            return

        config = OverviewConfig(
            transcript=transcript,
            output_dir=context.artifacts_dir,
            temperature=self.temperature
        )

        try:
            logger.info("Starting content overview generation")
            
            result = (
                create_mock_overview(config) if self.mock_mode
                else await generate_overview(self.openai_client, config)
            )
            
            if not result.overview:
                logger.warning("No overview content generated")
                return
                
            # Update context with results
            context.update(update_context(result))
            
            # Save overview data as JSON
            context.save_artifact(
                "overview.json",
                json.dumps(update_context(result)["overview"], indent=2)
            )
            
            # Save human-readable format
            text_content = [
                "Content Overview",
                "=" * 80,
                "\nOverview:",
                result.overview,
                "\nKey Points:",
                *[f"• {point}" for point in result.key_points],
                "\nKey Questions:",
                *[f"• {question}" for question in result.key_questions],
                "\n" + "=" * 80
            ]
            
            context.save_artifact(
                "overview.txt",
                "\n".join(text_content)
            )
            
            logger.info(
                f"Generated overview with {len(result.key_points)} key points and "
                f"{len(result.key_questions)} key questions"
            )
            
        except Exception as e:
            logger.error(f"Failed to generate overview: {str(e)}")
            raise 