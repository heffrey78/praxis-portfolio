from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, model_validator, root_validator

class MilvusVectorStoreInput(BaseModel):
    """Input for Milvus vector store creation."""
    text: Optional[str] = Field(
        None,
        description="Text content to vectorize",
        examples=["This is some text content to be transformed into vector embeddings."]
    )
    transcript: Optional[str] = Field(
        None,
        description="Transcript content to vectorize",
        examples=["This is a transcript to be transformed into vector embeddings."]
    )
    text_content: Optional[str] = Field(
        None,
        description="Text content to vectorize",
        examples=["This is some text content to be transformed into vector embeddings."]
    )
    content: Optional[str] = Field(
        None,
        description="Content to vectorize",
        examples=["This is some content to be transformed into vector embeddings."]
    )
    collection_name: Optional[str] = Field(
        None,
        description="Optional name for the Milvus collection (generated if not provided)",
        examples=["my_collection"]
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata to store with the vector embeddings"
    )
    
    @model_validator(mode='after')
    def check_text_fields(self) -> 'MilvusVectorStoreInput':
        """Validate that at least one text field is provided."""
        if not any([self.text, self.transcript, self.text_content, self.content]):
            raise ValueError("At least one of 'text', 'transcript', 'text_content', or 'content' must be provided")
        return self
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "text_content",
            "compatible_with": ["text", "content", "transcript"]
        }
    )

class MilvusVectorStoreOutput(BaseModel):
    """Output from Milvus vector store creation."""
    collection_name: str = Field(
        ...,
        description="Name of the created Milvus collection",
        examples=["my_collection"]
    )
    chunk_count: int = Field(
        ...,
        description="Number of text chunks created",
        examples=[42]
    )
    vector_count: int = Field(
        ...,
        description="Number of vectors stored in the collection",
        examples=[42]
    )
    db_path: Optional[str] = Field(
        None,
        description="Path to Milvus database file (for lite mode)"
    )
    connection_details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Connection details for the Milvus collection"
    )
    artifact_path: str = Field(
        ...,
        description="Path to the saved artifact"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "vector_store",
            "compatible_with": ["milvus_collection"]
        }
    )

class MilvusVectorStoreConfig(BaseModel):
    """Configuration for the Milvus vector store plugin."""
    # Milvus connection settings
    uri: str = Field(
        "./milvus.db",
        description="URI for Milvus connection (local file or server address)",
        examples=["./milvus.db", "http://localhost:19530"]
    )
    token: Optional[str] = Field(
        None,
        description="Optional authentication token (username:password or API key)",
        examples=["user:pass", "api_key"]
    )
    
    # Embedding settings
    embedding_model: str = Field(
        "text-embedding-ada-002",
        description="Embedding model to use",
        examples=["text-embedding-ada-002", "text-embedding-3-small"]
    )
    embedding_dimension: int = Field(
        1536,
        description="Dimension of the embedding vectors",
        examples=[1536, 1024, 768]
    )
    
    # Chunking settings
    chunk_size: int = Field(
        5000,
        description="Maximum size of each text chunk",
        examples=[1000, 2000, 5000]
    )
    similarity_threshold: float = Field(
        0.5,
        description="Similarity threshold for determining chunk boundaries",
        examples=[0.3, 0.5, 0.7]
    )
    
    # Operational settings
    batch_size: int = Field(
        32,
        description="Batch size for processing chunks",
        examples=[16, 32, 64]
    )
    mock_mode: bool = Field(
        False,
        description="Use mock data instead of real vector embeddings"
    ) 