from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class ChunkingConfig:
    """Configuration for chunking text."""
    chunk_size: int = 5000  # Default maximum size of each chunk 
    similarity_threshold: float = 0.5  # Threshold for determining chunk boundaries
    overlap: int = 0  # Optional overlap between chunks

@dataclass
class MilvusConfig:
    """Configuration for Milvus connection."""
    uri: str  # URI for Milvus connection (local file or server address)
    collection: str  # Collection name
    token: Optional[str] = None  # Optional authentication token
    dimension: int = 1536  # Default OpenAI embedding dimension

@dataclass
class VectorStoreResult:
    """Result from vector store creation."""
    collection_name: str  # Name of the Milvus collection
    chunk_count: int  # Number of text chunks created
    vector_count: int  # Number of vectors stored
    db_path: Optional[str] = None  # Path to Milvus database file (for lite mode)
    connection_details: Dict[str, Any] = field(default_factory=dict)  # Connection details
    metadata: Dict[str, Any] = field(default_factory=dict)  # Additional metadata 