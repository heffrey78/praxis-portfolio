from typing import Dict, Any, List, Protocol, Tuple, Optional
from dataclasses import dataclass, field
import json
import logging
import asyncio
import tiktoken
import re
import time
from src.plugins.plugin_base import PluginBase
from src.core.context import PraxisContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Domain types
@dataclass(frozen=True)
class OverviewConfig:
    text: str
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

    @classmethod
    def from_dict(cls, config: Optional[Dict[str, Any]] = None) -> 'ContentOverviewPluginConfig':
        config_dict = config or {}
        return cls(
            temperature=config_dict.get("temperature", 0.3),
            mock_mode=config_dict.get("mock_mode", False),
            chunk_size=config_dict.get("chunk_size", 8000)
        )

class ContentOverviewPlugin(PluginBase):
    """Plugin for generating high-level content overviews using AI.
    
    Requirements:
        - text: Text content to analyze
        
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
    
    requirements = ["text"]
    outputs = ["overview"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"text"}  # text to analyze
    OUTPUT_TYPES = {"overview", "key_points", "key_questions"}  # Produces content analysis
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "text": "Single text text to analyze",
        "overview": "High-level overview of the content",
        "key_points": "Main points and takeaways from the content",
        "key_questions": "Important questions raised in the content"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = ContentOverviewPluginConfig.from_dict(config)

    async def run(self, context: PraxisContext) -> None:
        self.validate_requirements(context)

        config = OverviewConfig(
            text=context["text"],
            output_dir=context.artifacts_dir,
            temperature=self.cfg.temperature,
            chunk_size=self.cfg.chunk_size
        )

        try:
            logger.info("Starting content overview generation...")
            result = (
                await create_mock_overview(config) if self.cfg.mock_mode
                else await generate_overview(self, context, config)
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
                json.dumps(overview_data, indent=2)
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
                "\n".join(text_content)
            )
            
            logger.info("Content overview generation completed successfully")

        except Exception as e:
            logger.error(f"Content overview generation failed: {str(e)}")
            raise

    def _chunk_text(self, text: str, chunk_size: int = 2000) -> List[str]:
        """Split text into chunks of roughly equal size."""
        current_chunk: List[str] = []
        current_size = 0
        chunks = []
        
        for line in text.split('\n'):
            if current_size + len(line) > chunk_size and current_chunk:
                chunks.append('\n'.join(current_chunk))
                current_chunk = []
                current_size = 0
            current_chunk.append(line)
            current_size += len(line)
            
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
            
        return chunks

    def _chunk_sentences(self, text: str, chunk_size: int = 10) -> List[List[str]]:
        """Split text into chunks of sentences."""
        sentence_chunk: List[str] = []
        chunks: List[List[str]] = []
        
        sentences = re.split(r'(?<=[.!?])\s+', text)
        
        for sentence in sentences:
            sentence_chunk.append(sentence)
            if len(sentence_chunk) >= chunk_size:
                chunks.append(sentence_chunk)
                sentence_chunk = []
                
        if sentence_chunk:
            chunks.append(sentence_chunk)
            
        return chunks

    async def process_chunk(self, context: PraxisContext, chunk: str) -> Dict[str, Any]:
        """Process a single chunk of text."""
        try:
            response = await self.chat(
                context,
                messages=[
                    {"role": "system", "content": "Extract key information from this content chunk. Be concise."},
                    {"role": "user", "content": f"Please provide a brief summary and key points from this text:\n\n{chunk}"}
                ],
                temperature=0.2,
                model="gpt-4o-mini"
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

    async def combine_results(self, context: PraxisContext, chunk_results: List[Dict[str, Any]]) -> OverviewResult:
        """Combine results from multiple chunks."""
        # Combine all summaries and points
        all_summaries = "\n\n".join(r["summary"] for r in chunk_results if r["summary"])
        all_points = [p for r in chunk_results for p in r["points"]]
        
        try:
            response = await self.chat(
                context,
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
                
            try:
                result_dict = json.loads(response["content"])
                if not isinstance(result_dict, dict):
                    logger.error("Response is not a dictionary")
                    return OverviewResult(overview="", key_points=[], key_questions=[])
                    
                overview = result_dict.get("summary", "")
                key_points = result_dict.get("key_points", [])
                key_questions = result_dict.get("questions", [])
                metadata = result_dict.get("metadata", {})
                
                if not isinstance(key_points, list):
                    key_points = []
                if not isinstance(key_questions, list):
                    key_questions = []
                if not isinstance(metadata, dict):
                    metadata = {}
                    
                return OverviewResult(
                    overview=overview,
                    key_points=key_points,
                    key_questions=key_questions,
                    metadata=metadata
                )
            except json.JSONDecodeError:
                logger.error("Failed to parse response JSON")
                return OverviewResult(overview="", key_points=[], key_questions=[])
        except Exception as e:
            logging.error(f"Failed to combine results: {e}")
            return OverviewResult(overview="", key_points=[], key_questions=[])

# Pure functions for overview generation
async def generate_summary(plugin: PluginBase, context: PraxisContext, text: str) -> str:
    """Generate a concise overview summary of the text."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a concise and accurate summarizer. Return your response as a JSON object with a 'summary' field containing the overview."},
                {"role": "user", "content": f"Please provide a concise overview summary of this text:\n\n{text}"}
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

async def extract_key_points(plugin: PluginBase, context: PraxisContext, text: str) -> List[str]:
    """Extract key points from the text."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a precise content analyzer. Return your response as a JSON object with a 'key_points' array containing the important points."},
                {"role": "user", "content": f"Please extract 3-5 key points from this text:\n\n{text}"}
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

async def generate_key_questions(plugin: PluginBase, context: PraxisContext, text: str) -> List[str]:
    """Generate key questions that the content answers."""
    try:
        response = await plugin.chat(
            context,
            messages=[
                {"role": "system", "content": "You are a skilled content analyzer. Return your response as a JSON object with a 'questions' array containing the key questions."},
                {"role": "user", "content": f"Please generate 2-3 key questions that this content answers:\n\n{text}"}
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

async def create_mock_overview(config: OverviewConfig) -> OverviewResult:
    """Create a mock overview for testing."""
    return OverviewResult(
        overview="This is a mock overview for testing purposes.",
        key_points=[
            "First key point",
            "Second key point",
            "Third key point"
        ],
        key_questions=[
            "What is the main topic?",
            "What are the key findings?"
        ],
        metadata={
            "source": "mock",
            "timestamp": time.time(),
            "word_count": 500
        }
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
        return "text"
    # Check for markdown headings
    elif re.search(r'^#{1,6}\s', text, re.MULTILINE):
        return "markdown"
    else:
        return "plain"

def split_by_timestamps(text: str, chunk_duration: int = 600) -> List[str]:
    """Split text by timestamp markers."""
    current_chunk: List[str] = []
    chunks: List[str] = []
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
    """Split markdown text into chunks while preserving structure."""
    current_chunk: List[str] = []
    chunks: List[str] = []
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
                    sentence_chunk: List[str] = []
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

def split_text(text: str, chunk_size: int = 8000, model: str = "gpt-4o-mini") -> List[str]:
    """Split content based on its type and structure."""
    # Reserve tokens for system message and response
    available_tokens = chunk_size - 1000
    
    content_type = detect_content_type(text)
    
    if content_type == "text":
        # Split by timestamp ranges first
        chunks = split_by_timestamps(text)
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
        return split_markdown(text, available_tokens, model)

async def generate_overview(plugin: ContentOverviewPlugin, context: PraxisContext, config: OverviewConfig) -> OverviewResult:
    """Generate complete content overview using map-reduce with partial success handling."""
    try:
        # Split text into chunks
        chunks = split_text(config.text, config.chunk_size)
        logger.info(f"Split text into {len(chunks)} chunks")
        
        # Process chunks with individual error handling
        chunk_results = []
        for i, chunk in enumerate(chunks):
            try:
                result = await plugin.process_chunk(context, chunk)
                if isinstance(result, dict):
                    chunk_results.append(result)
                    logger.info(f"Processed chunk {i+1}/{len(chunks)}")
            except asyncio.TimeoutError:
                logger.warning(f"Chunk {i+1} processing timed out")
            except Exception as e:
                logger.error(f"Error processing chunk {i+1}: {str(e)}")
        
        if not chunk_results:
            logger.warning("No chunks were successfully processed")
            return OverviewResult(
                overview="Content processing incomplete",
                key_points=["Processing timed out"],
                key_questions=["Processing timed out"],
                metadata={"error": "all_chunks_failed"}
            )
        
        # Combine available results
        try:
            combined_result = await plugin.combine_results(context, chunk_results)
            return combined_result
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
