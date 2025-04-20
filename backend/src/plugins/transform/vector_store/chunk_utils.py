"""Utilities for chunking text content."""

import logging
import asyncio
from typing import List, Dict, Any, Optional, Tuple
import uuid
import re

logger = logging.getLogger(__name__)

try:
    import numpy as np
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    logger.warning("openai not installed. Install with: pip install openai")
    OPENAI_AVAILABLE = False

# Define placeholder class
class _ChunkiePlaceholder:
    """Placeholder for when the real Chunkie is not available."""
    def chunk_text(self, *args, **kwargs):
        raise ImportError("chonkie is required for semantic chunking")

# Attempt to import the real Chunkie
_RealChunkie = None
CHUNKIE_AVAILABLE = False
try:
    from chonkie import Chunkie as ImportedChunkie
    _RealChunkie = ImportedChunkie
    CHUNKIE_AVAILABLE = True
    logger.info("Chonkie package found, semantic chunking available.")
except ImportError:
    logger.debug("chonkie optional dependency not installed. Using basic chunking.")

# Assign either the real class or the placeholder to the name 'Chunkie' used later
Chunkie = _RealChunkie if CHUNKIE_AVAILABLE else _ChunkiePlaceholder

async def create_embeddings(
    chunks: List[str],
    model: str = "text-embedding-ada-002",
    batch_size: int = 32
) -> List[List[float]]:
    """Create embeddings for chunks using OpenAI API.
    
    Args:
        chunks: List of text chunks
        model: OpenAI embedding model name
        batch_size: Batch size for API calls
        
    Returns:
        List of embedding vectors
    """
    if not OPENAI_AVAILABLE:
        raise ImportError("openai is required. Install with: pip install openai")
        
    client = OpenAI()
    all_embeddings = []
    
    # Process in batches
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i+batch_size]
        try:
            logger.info(f"Creating embeddings for batch {i//batch_size + 1}/{(len(chunks)-1)//batch_size + 1}")
            
            # Use asyncio.to_thread to avoid blocking the event loop during API call
            response = await asyncio.to_thread(
                client.embeddings.create,
                input=batch,
                model=model
            )
            
            # Extract embeddings from response
            batch_embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(batch_embeddings)
            
            logger.info(f"Created {len(batch_embeddings)} embeddings")
            
            # Avoid rate limiting
            if i + batch_size < len(chunks):
                await asyncio.sleep(0.1)
                
        except Exception as e:
            logger.error(f"Failed to create embeddings for batch {i//batch_size + 1}: {str(e)}")
            raise
            
    return all_embeddings


async def create_text_chunks(
    text: str,
    chunk_size: int = 5000,
    similarity_threshold: float = 0.5
) -> List[str]:
    """Chunk text content using semantic chunking if available, falling back to fixed size.
    
    Args:
        text: Text content to chunk
        chunk_size: Maximum size of each chunk
        similarity_threshold: Similarity threshold for determining chunk boundaries
        
    Returns:
        List of text chunks
    """
    # Try semantic chunking if available
    try:
        if CHUNKIE_AVAILABLE:
            return await semantic_chunking(text, chunk_size, similarity_threshold)
        else:
            logger.info("chonkie package not available, using fixed-size chunking")
            return fixed_size_chunking(text, chunk_size)
    except Exception as e:
        logger.warning(f"Error in semantic chunking: {str(e)}. Falling back to fixed-size chunking.")
        return fixed_size_chunking(text, chunk_size)


async def semantic_chunking(
    text: str,
    chunk_size: int = 5000,
    similarity_threshold: float = 0.5
) -> List[str]:
    """Chunk text using semantic chunking.
    
    Args:
        text: Text content to chunk
        chunk_size: Maximum size of each chunk
        similarity_threshold: Similarity threshold for determining chunk boundaries
        
    Returns:
        List of text chunks
    """
    if not CHUNKIE_AVAILABLE:
        raise ImportError("chonkie is required for semantic chunking. Install with: pip install chonkie")
        
    logger.info(f"Performing semantic chunking with similarity threshold {similarity_threshold}")
    
    # Use asyncio.to_thread to run blocking operation in a thread
    chunks = await asyncio.to_thread(
        Chunkie.chunk_text,
        text=text,
        max_chunk_size=chunk_size, 
        similarity_threshold=similarity_threshold
    )
    
    logger.info(f"Created {len(chunks)} semantic chunks")
    return chunks


def fixed_size_chunking(text: str, chunk_size: int = 5000) -> List[str]:
    """Chunk text using fixed-size chunking.
    
    Args:
        text: Text content to chunk
        chunk_size: Maximum size of each chunk
        
    Returns:
        List of text chunks
    """
    logger.info(f"Performing fixed-size chunking with chunk size {chunk_size}")
    
    # Split by paragraphs
    paragraphs = re.split(r'\n\s*\n', text)
    
    chunks = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        # Skip empty paragraphs
        if not paragraph.strip():
            continue
            
        # If adding this paragraph would exceed chunk size, save current chunk and start a new one
        if len(current_chunk) + len(paragraph) > chunk_size and current_chunk:
            chunks.append(current_chunk.strip())
            current_chunk = paragraph
        else:
            # Otherwise add to current chunk
            if current_chunk:
                current_chunk += "\n\n" + paragraph
            else:
                current_chunk = paragraph
    
    # Add the last chunk if not empty
    if current_chunk:
        chunks.append(current_chunk.strip())
        
    logger.info(f"Created {len(chunks)} fixed-size chunks")
    return chunks


def generate_chunk_metadata(
    chunk_index: int, 
    total_chunks: int, 
    chunk_text: str,
    base_metadata: Dict[str, Any] = None
) -> Dict[str, Any]:
    """Generate metadata for a chunk.
    
    Args:
        chunk_index: Index of this chunk
        total_chunks: Total number of chunks
        chunk_text: Text content of the chunk
        base_metadata: Base metadata to include
        
    Returns:
        Metadata dictionary
    """
    metadata = {
        "chunk_index": chunk_index,
        "total_chunks": total_chunks,
        "chunk_id": str(uuid.uuid4()),
        "char_count": len(chunk_text),
        "word_count": len(chunk_text.split())
    }
    
    # Add base metadata if provided
    if base_metadata:
        metadata.update(base_metadata)
        
    return metadata 