from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, model_validator, root_validator
import logging # Import logging

logger = logging.getLogger(__name__) # Initialize logger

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
    
    @model_validator(mode='before')
    @classmethod
    def consolidate_text_inputs(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data

        # If 'text' is explicitly provided and is a string, prioritize it.
        # Clear other potential text fields to avoid type conflicts from context fallback.
        if 'text' in data and isinstance(data.get('text'), str):
            logger.debug("MilvusVectorStoreInput: Prioritizing 'text' field from explicit input/connection.")
            final_text = data['text']
            # Remove other text fields to prevent them from being processed if they came from context
            # and might have wrong types.
            for key in ['transcript', 'text_content', 'content']:
                if key in data and key != 'text': # don't delete 'text' itself if it was one of these
                    logger.debug(f"MilvusVectorStoreInput: Removing conflicting text field '{key}' from input data due to 'text' field priority.")
                    del data[key]
            data['text'] = final_text # Ensure the primary 'text' field has the value
        
        # After potential consolidation, perform the original validation:
        # Ensure at least one of the primary text fields is provided and is a string.
        # Since we prioritize 'text', we mainly check that.
        current_text_value = data.get('text') # Check the potentially consolidated 'text' field
        
        if not current_text_value: # If 'text' is not present or is None/empty after consolidation
            # Fallback: check if any of the other original text fields were provided as strings
            # This path is less likely if 'text' was explicitly connected.
            found_fallback = False
            for field_name in ['transcript', 'text_content', 'content']: # Original fields to check
                if field_name in data and isinstance(data.get(field_name), str):
                    data['text'] = data[field_name] # Promote it to 'text'
                    # Optionally remove the original field_name if it's different from 'text'
                    if field_name != 'text': del data[field_name]
                    logger.debug(f"MilvusVectorStoreInput: Using '{field_name}' as text input, promoted to 'text' field.")
                    found_fallback = True
                    break
            if not found_fallback:
                 raise ValueError("MilvusVectorStoreInput: No valid string input found for 'text', 'transcript', 'text_content', or 'content'.")
        elif not isinstance(current_text_value, str):
            raise ValueError(f"MilvusVectorStoreInput: Field 'text' must be a string, received type {type(current_text_value)}.")
            
        return data
    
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