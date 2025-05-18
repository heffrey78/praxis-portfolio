"""Milvus vector store plugin implementation."""

import logging
import asyncio
import json
import uuid
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, cast, Type, Set

from pydantic import BaseModel
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

from src.plugins.transform.vector_store.models import (
    MilvusVectorStoreInput,
    MilvusVectorStoreOutput,
    MilvusVectorStoreConfig
)
from src.plugins.transform.vector_store.types import (
    ChunkingConfig,
    MilvusConfig,
    VectorStoreResult
)
from src.plugins.transform.vector_store.milvus_manager import MilvusManager
from src.plugins.transform.vector_store.chunk_utils import (
    create_text_chunks,
    create_embeddings,
    generate_chunk_metadata
)

logger = logging.getLogger(__name__)

class MilvusVectorStorePlugin(PluginBase):
    """Plugin for creating Milvus vector stores from text content."""
    
    # Make requirements compatible with pipeline framework
    # We'll use "text" as our primary field but actually accept any of the input types
    requirements = ["text"]  
    
    # Add a class method to help the plugin system discover all our accepted inputs
    @classmethod
    def get_requirements(cls) -> List[str]:
        """Return all accepted input field names for this plugin.
        
        This helps the pipeline system discover all possible inputs.
        """
        return ["text", "transcript", "text_content", "content"]
    
    # All fields we accept as text input
    _accepted_inputs = ["text", "transcript", "text_content", "content"]
    
    # Regular outputs
    outputs = ["collection_name", "chunk_count", "vector_count", "artifact_path"]
    
    # Define input/output types for type compatibility
    INPUT_TYPES = {"text", "transcript", "text_content", "content"}
    OUTPUT_TYPES = {"collection_name", "chunk_count", "vector_count", "artifact_path", 
                  "milvus_collection", "metadata", "db_path", "connection_details"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "text": "Text content to vectorize",
        "transcript": "Transcript content to vectorize",
        "text_content": "Text content to vectorize",
        "content": "Content to vectorize",
        "collection_name": "Name of the created Milvus collection",
        "chunk_count": "Number of text chunks created",
        "vector_count": "Number of vectors stored in the collection", 
        "artifact_path": "Path to the saved artifact",
        "milvus_collection": "Milvus collection reference",
        "metadata": "Metadata associated with the vector store",
        "db_path": "Path to the Milvus database",
        "connection_details": "Details about the connection to the Milvus database"
    }
    
    # Use declarative models with proper type annotations
    InputModel: Type[BaseModel] = MilvusVectorStoreInput
    OutputModel: Type[BaseModel] = MilvusVectorStoreOutput
    ConfigModel: Type[BaseModel] = MilvusVectorStoreConfig
    
    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ) -> None:
        """Initialize the plugin."""
        super().__init__(artifact_manager, config, provider_manager)
        self._milvus_manager = None
        
        # Add dynamic requirements to support pipeline framework compatibility
        # If the user provides an alternative field like 'content', but our requirement
        # is 'text', we'll modify our behavior to adapt
        if self._config:
            # Look for accepted input fields in the user's config 
            param_keys = set(self._config.keys()).intersection(set(self._accepted_inputs))
            
            if param_keys and "text" not in param_keys:
                # If they're using an alternative field, set it as our requirement
                # This helps the framework recognize the parameter
                self.__class__.requirements = [list(param_keys)[0]]
                logger.info(f"Adapted requirements to: {self.__class__.requirements}")
        
    def validate_requirements(self, context: PipelineContext) -> None:
        """Custom validation that accepts any of the allowed input fields."""
        # Check if any of our accepted inputs are present
        available_inputs = [field for field in self._accepted_inputs if field in context]
        
        if not available_inputs:
            # If no matching fields, provide helpful error message
            raise ValueError(
                f"Missing required input: one of {self._accepted_inputs} is required. "
                f"Available fields: {list(context._data.keys())}"
            )
        
    def _extract_text_content(self, context: PipelineContext) -> str:
        """Extract text content from various input formats.
        
        This handles:
        - Direct text strings
        - Transcript objects with 'text' field
        - Dictionary objects with text content
        
        Returns:
            The extracted text content as a string
        """
        # Try each field in our accepted inputs list
        for field in self._accepted_inputs:
            if field in context:
                value = context[field]
                
                # Handle different data types
                if isinstance(value, str):
                    # Direct string - use as is
                    return value
                    
                elif isinstance(value, dict):
                    # Dictionary - look for text content in common fields
                    for text_field in ["text", "content", "transcript", "full_text"]:
                        if text_field in value and isinstance(value[text_field], str):
                            return value[text_field]
                            
                    # If no specific text field found, try using the whole dict as JSON
                    return json.dumps(value)
                    
                elif isinstance(value, Path):
                    # Path object - read the file
                    try:
                        with open(value, 'r', encoding='utf-8') as f:
                            return f.read()
                    except Exception as e:
                        logger.warning(f"Failed to read from path {value}: {e}")
                        
                else:
                    # Any other type - convert to string
                    return str(value)
                    
        # If no field found, raise error
        raise ValueError(f"No text content found in context. Available keys: {list(context._data.keys())}")
        
    async def run(self, inputs: MilvusVectorStoreInput, context: PipelineContext) -> MilvusVectorStoreOutput:
        """Run the vector store creation plugin.
        
        This method:
        1. Validates input requirements
        2. Chunks the text content
        3. Generates embeddings for each chunk
        4. Stores the chunks and embeddings in Milvus
        5. Saves the Milvus database as an artifact
        """
        self.validate_requirements(context)
        
        # Extract text content from inputs
        text_content = ""
        if inputs.text:
            text_content = inputs.text
        elif inputs.transcript:
            text_content = inputs.transcript
        elif inputs.text_content:
            text_content = inputs.text_content
        elif inputs.content:
            text_content = inputs.content
        
        logger.info(f"Successfully extracted text content ({len(text_content)} chars)")
        
        # Get collection name from input or generate a random one
        collection_name = inputs.collection_name or f"collection_{uuid.uuid4().hex[:8]}"
        
        # Get metadata from input
        metadata = inputs.metadata or {}
        
        # If we have a transcript object, extract any useful metadata
        for field in ["transcript", "text"]:
            if field in context and isinstance(context[field], dict):
                transcript_obj = context[field]
                if isinstance(transcript_obj.get("metadata"), dict):
                    metadata.update(transcript_obj["metadata"])
        
        # Get configuration values with fallbacks
        config_uri = getattr(self.cfg, "uri", None)
        
        # Always create DB files in the artifacts directory
        artifacts_dir = context.artifacts_dir
        db_filename = f"milvus_{collection_name}.db"
        uri = str(Path(artifacts_dir) / db_filename)
        
        # If URI is specified in config, only use it if it's not relative
        if config_uri and not config_uri.startswith('./'):
            uri = config_uri
            logger.info(f"Using configured URI: {uri}")
        else:
            logger.info(f"Using artifacts directory for DB: {uri}")
        
        token = getattr(self.cfg, "token", None)
        embedding_model = getattr(self.cfg, "embedding_model", "text-embedding-ada-002")
        embedding_dimension = getattr(self.cfg, "embedding_dimension", 1536)
        chunk_size = getattr(self.cfg, "chunk_size", 5000)
        similarity_threshold = getattr(self.cfg, "similarity_threshold", 0.5)
        batch_size = getattr(self.cfg, "batch_size", 32)
        mock_mode = getattr(self.cfg, "mock_mode", False)
        
        # Set up configurations
        chunking_config = ChunkingConfig(
            chunk_size=chunk_size,
            similarity_threshold=similarity_threshold
        )
        
        milvus_config = MilvusConfig(
            uri=uri,
            collection=collection_name,
            token=token,
            dimension=embedding_dimension
        )
        
        try:
            logger.info(f"Creating vector store for collection: {collection_name}")
            
            # Log progress updates
            logger.info("Vector store creation 0% - Starting process")
            
            if mock_mode:
                logger.info("Using mock mode - no actual vector storage will occur")
                # For mock mode, set the DB path in the artifacts directory
                mock_db_path = str(Path(context.artifacts_dir) / f"mock_milvus_{collection_name}.db")
                result = await self._create_mock_vector_store(collection_name, mock_db_path)
            else:
                # Update progress before starting the potentially long-running process
                logger.info("Vector store creation 10% - Processing text content")
                
                # Process text content
                result = await self._process_text_content(
                    text_content=text_content,
                    collection_name=collection_name,
                    chunking_config=chunking_config,
                    milvus_config=milvus_config,
                    embedding_model=embedding_model,
                    embedding_dimension=embedding_dimension,
                    batch_size=batch_size,
                    base_metadata=metadata,
                    context=context
                )
                
                # Update progress after processing completed
                logger.info("Vector store creation 90% - Processing completed, saving artifacts")
                
            # Save artifact metadata
            metadata_filename = f"{collection_name}_metadata.json"
            
            # Save metadata as artifact
            metadata_content = {
                "collection_name": result.collection_name,
                "chunk_count": result.chunk_count,
                "vector_count": result.vector_count,
                "db_path": result.db_path,
                "connection_details": result.connection_details,
                "embedding_model": embedding_model,
                "embedding_dimension": embedding_dimension,
                "timestamp": str(asyncio.get_event_loop().time())
            }
            
            artifact_command = await context.save_artifact(
                metadata_filename,
                json.dumps(metadata_content, indent=2),
                subdir="json"
            )
            
            # Update context with results
            context.update({
                "collection_name": result.collection_name,
                "chunk_count": result.chunk_count,
                "vector_count": result.vector_count,
                "db_path": result.db_path,
                "connection_details": result.connection_details,
                "artifact_path": metadata_filename,
                "metadata": metadata_content,
                "milvus_collection": {
                    "name": result.collection_name,
                    "uri": result.db_path or uri,
                    "dimension": embedding_dimension
                }
            })
            
            # Final progress update
            logger.info("Vector store creation 100% - Vector store creation complete")
            
            logger.info(f"Vector store creation completed successfully: {collection_name}")
            
            return MilvusVectorStoreOutput(
                collection_name=result.collection_name,
                chunk_count=result.chunk_count,
                vector_count=result.vector_count,
                artifact_path=metadata_filename
            )
            
        except Exception as e:
            logger.error(f"Failed to create vector store: {str(e)}")
            raise
            
    async def _create_mock_vector_store(self, collection_name: str, mock_db_path: str) -> VectorStoreResult:
        """Create a mock vector store for testing purposes."""
        logger.info("Creating mock vector store")
        
        # Use the MilvusManager's mock store creation
        mock_result = await MilvusManager.create_mock_store(
            collection_name=collection_name,
            mock_db_path=mock_db_path
        )
        
        return VectorStoreResult(
            collection_name=mock_result["collection_name"],
            chunk_count=mock_result["chunk_count"],
            vector_count=mock_result["vector_count"],
            db_path=mock_result["db_path"],
            connection_details=mock_result["connection_details"],
            metadata=mock_result["metadata"]
        )
            
    async def _process_text_content(
        self,
        text_content: str,
        collection_name: str,
        chunking_config: ChunkingConfig,
        milvus_config: MilvusConfig,
        embedding_model: str,
        embedding_dimension: int,
        batch_size: int,
        base_metadata: Dict[str, Any],
        context: PipelineContext
    ) -> VectorStoreResult:
        """Process text content into vector embeddings and store in Milvus."""
        # Create chunks from text content
        logger.info("Chunking text content")
        chunks = await create_text_chunks(
            text=text_content,
            chunk_size=chunking_config.chunk_size,
            similarity_threshold=chunking_config.similarity_threshold
        )
        
        chunk_count = len(chunks)
        logger.info(f"Created {chunk_count} text chunks")
        
        # Generate unique IDs for each chunk
        chunk_ids = [f"chunk_{i}_{uuid.uuid4().hex[:8]}" for i in range(chunk_count)]
        
        # Generate metadata for each chunk
        chunk_metadatas = [
            generate_chunk_metadata(i, chunk_count, chunk, base_metadata)
            for i, chunk in enumerate(chunks)
        ]
        
        # Create embeddings for chunks
        logger.info(f"Generating embeddings using model: {embedding_model}")
        embeddings = await create_embeddings(
            chunks=chunks,
            model=embedding_model,
            batch_size=batch_size
        )
        
        # Initialize Milvus manager
        logger.info(f"Initializing Milvus manager with collection: {collection_name}")
        milvus_manager = MilvusManager(
            uri=milvus_config.uri,
            collection_name=collection_name,
            dimension=embedding_dimension,
            token=milvus_config.token
        )
        
        # Connect to Milvus
        await milvus_manager.connect()
        
        # Create collection
        await milvus_manager.create_collection()
        
        # Insert data in batches
        logger.info("Inserting data into Milvus collection")
        total_inserted = 0
        
        for i in range(0, chunk_count, batch_size):
            end_idx = min(i + batch_size, chunk_count)
            batch_ids = chunk_ids[i:end_idx]
            batch_contents = chunks[i:end_idx]
            batch_embeddings = embeddings[i:end_idx]
            batch_metadatas = chunk_metadatas[i:end_idx]
            
            inserted = await milvus_manager.insert_batch(
                ids=batch_ids,
                contents=batch_contents,
                embeddings=batch_embeddings,
                metadatas=batch_metadatas
            )
            
            total_inserted += inserted
            logger.info(f"Inserted batch {i//batch_size + 1}/{(chunk_count-1)//batch_size + 1}: {inserted} vectors")
            
        # Close Milvus connection
        await milvus_manager.close()
        
        # Get connection details
        connection_details = milvus_manager.get_connection_details()
        
        return VectorStoreResult(
            collection_name=collection_name,
            chunk_count=chunk_count,
            vector_count=total_inserted,
            db_path=connection_details.get("db_path"),
            connection_details=connection_details,
            metadata={
                "text_length": len(text_content),
                "chunk_count": chunk_count,
                "embedding_model": embedding_model,
                "embedding_dimension": embedding_dimension,
                "chunking": {
                    "method": "semantic" if "chonkie" in str(chunks) else "fixed_size",
                    "chunk_size": chunking_config.chunk_size,
                    "similarity_threshold": chunking_config.similarity_threshold
                }
            }
        )
    
    async def _save_db_artifact(
        self,
        context: PipelineContext,
        db_path: str,
        collection_name: str
    ) -> str:
        """Save Milvus database file as an artifact."""
        logger.info(f"Saving Milvus database file as artifact: {db_path}")
        
        # Define artifact paths
        db_file_name = f"milvus_{collection_name}.db"
        metadata_file_name = f"{collection_name}_metadata.json"
        
        # Check if db_path exists
        source_path = Path(db_path)
        if not source_path.exists():
            logger.warning(f"Database file not found: {db_path}")
            # Save an error information file instead
            artifact_command = await context.save_artifact(
                metadata_file_name,
                json.dumps({
                    "error": "Database file not found",
                    "path": db_path
                }, indent=2)
            )
            return metadata_file_name
            
        # Copy database file to artifacts directory
        try:
            # Get artifact path
            artifacts_dir = context.artifacts_dir
            target_path = Path(artifacts_dir) / db_file_name
            
            # Copy file
            shutil.copy2(source_path, target_path)
            logger.info(f"Copied database file to {target_path}")
            
            # Save metadata as artifact
            metadata = {
                "collection_name": collection_name,
                "db_path": str(target_path),
                "original_path": db_path,
                "timestamp": str(asyncio.get_event_loop().time())
            }
            
            artifact_command = await context.save_artifact(
                metadata_file_name,
                json.dumps(metadata, indent=2)
            )
            
            logger.info(f"Saved Milvus database artifact: {target_path}")
            return str(target_path)
            
        except Exception as e:
            logger.error(f"Failed to save database artifact: {str(e)}")
            # Save error information
            artifact_command = await context.save_artifact(
                f"{collection_name}_error.json",
                json.dumps({
                    "error": str(e),
                    "db_path": db_path
                }, indent=2)
            )
            return f"{collection_name}_error.json"
    
    async def _save_connection_artifact(
        self,
        context: PipelineContext,
        connection_details: Dict[str, Any],
        collection_name: str
    ) -> str:
        """Save Milvus connection details as an artifact."""
        logger.info(f"Saving Milvus connection details as artifact")
        
        # Save connection details as JSON
        artifact_name = f"milvus_{collection_name}_connection.json"
        artifact_command = await context.save_artifact(
            artifact_name,
            json.dumps(connection_details, indent=2)
        )
        
        logger.info(f"Saved Milvus connection artifact: {artifact_name}")
        return artifact_name 