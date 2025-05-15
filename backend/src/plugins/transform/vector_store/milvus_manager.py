"""Utilities for managing Milvus vector database operations."""

import os
import json
import logging
import asyncio
import numpy as np
import uuid
from typing import Dict, Any, List, Optional, Union, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    from pymilvus import MilvusClient, CollectionSchema, FieldSchema, DataType, Collection, connections
    from pymilvus.milvus_client.index import IndexParams
    MILVUS_AVAILABLE = True
except ImportError:
    logger.warning("pymilvus not installed. Install with: pip install pymilvus")
    MILVUS_AVAILABLE = False

try:
    import openai
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    logger.warning("openai not installed. Install with: pip install openai")
    OPENAI_AVAILABLE = False

# Define placeholder class first
class ChunkiePlaceholder:
    """Placeholder for when the real Chunkie is not available."""
    def chunk_text(self, *args, **kwargs):
        raise ImportError("chonkie is required for semantic chunking")

# Try importing chonkie
try:
    import chonkie
    # Check what attributes are available in the chonkie module
    logger.debug(f"Available attributes in chonkie: {dir(chonkie)}")
    
    # Use a dynamic approach that doesn't trigger linter warnings
    chunkie_attrs = dir(chonkie)
    
    # Try to find a suitable chunking class
    chunker_found = False
    for attr_name in chunkie_attrs:
        # Skip private attributes
        if attr_name.startswith('_'):
            continue
            
        attr = getattr(chonkie, attr_name)
        if isinstance(attr, type) and hasattr(attr, 'chunk_text'):
            Chunkie = attr
            logger.info(f"Using chonkie.{attr_name} as chunking class")
            chunker_found = True
            break
            
    if not chunker_found:
        raise ImportError("No suitable chunking class found in chonkie module")
    
    CHUNKIE_AVAILABLE = True
except ImportError as e:
    # Log as debug, as it's an optional dependency
    logger.debug(f"chonkie not installed or has incompatible API: {e}") 
    CHUNKIE_AVAILABLE = False
    # Use the placeholder
    Chunkie = ChunkiePlaceholder

class MilvusManager:
    """Manager for Milvus vector database operations."""
    
    def __init__(
        self,
        uri: str,
        collection_name: str,
        dimension: int = 1536,
        token: Optional[str] = None,
        **kwargs
    ):
        """Initialize the Milvus manager.
        
        Args:
            uri: URI for Milvus connection (local file or server address)
            collection_name: Name of the collection
            dimension: Dimension of embedding vectors
            token: Optional authentication token
            **kwargs: Additional connection parameters
        """
        if not MILVUS_AVAILABLE:
            raise ImportError("pymilvus is required. Install with: pip install pymilvus")
            
        self.uri = uri
        self.collection_name = collection_name
        self.dimension = dimension
        self.token = token
        self.kwargs = kwargs
        self.client = None
        
        # Determine if we're using Milvus Lite (local file)
        self.using_lite = not uri.startswith(("http://", "https://"))
        if self.using_lite:
            self.db_path = Path(uri).absolute()
        else:
            self.db_path = None
            
    async def connect(self) -> None:
        """Connect to Milvus server."""
        if self.client:
            return
            
        try:
            # Ensure parent directory exists for Milvus Lite
            if self.using_lite and self.db_path:
                parent_dir = self.db_path.parent
                parent_dir.mkdir(parents=True, exist_ok=True)
                logger.info(f"Ensured parent directory exists: {parent_dir}")
                
            # Connect to Milvus
            logger.info(f"Connecting to Milvus at {self.uri}")
            
            if self.using_lite:
                # Use local file path for Milvus Lite
                # For pymilvus 2.4.x, simply passing a local file path to the uri parameter
                # will automatically use Milvus Lite
                try:
                    self.client = MilvusClient(uri=str(self.db_path))
                    logger.info(f"Connected to Milvus Lite at {self.db_path}")
                except Exception as e:
                    logger.warning(f"Error connecting with file path: {e}")
                    # Try alternate approach with direct constructor
                    try:
                        self.client = MilvusClient(self.db_path)
                        logger.info(f"Connected to Milvus Lite with direct path: {self.db_path}")
                    except Exception as e2:
                        logger.error(f"Failed both connection methods: {e2}")
                        raise
            else:
                # Connect to Milvus server with authentication if provided
                auth_kwargs = {}
                if self.token:
                    if ":" in self.token:
                        username, password = self.token.split(":", 1)
                        auth_kwargs = {"user": username, "password": password}
                    else:
                        auth_kwargs = {"token": self.token}
                        
                self.client = MilvusClient(
                    uri=self.uri,
                    **auth_kwargs,
                    **self.kwargs
                )
                logger.info(f"Connected to Milvus server at {self.uri}")
                
            # Test connection by checking if collection exists
            logger.info("Testing Milvus connection...")
            
            # This will raise an exception if there's a connection issue
            if not self.client:
                raise ValueError("Failed to initialize Milvus client")
                
            try:
                collections = self.client.list_collections()
                logger.info(f"Connection successful. Available collections: {collections}")
            except Exception as e:
                logger.warning(f"Could not list collections: {e}, but connection might still be valid")
                
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {str(e)}")
            raise
            
    async def create_collection(self) -> None:
        """Create a collection if it doesn't exist with an explicit schema."""
        if not self.client:
            await self.connect()
            
        # Double-check client is initialized
        if not self.client:
            raise ValueError("Failed to initialize Milvus client")
            
        try:
            # Check if collection exists using the client's utility function
            if self.client.has_collection(self.collection_name):
                logger.info(f"Collection {self.collection_name} already exists, dropping it to recreate with proper schema")
                try:
                    # For MilvusClient, drop_collection is the method to delete a collection
                    self.client.drop_collection(self.collection_name)
                    logger.info(f"Dropped existing collection {self.collection_name}")
                except Exception as e:
                    logger.warning(f"Failed to drop collection via client API: {e}")
                    # Try using lower-level API
                    try:
                        if connections.has_connection('default'):
                            connections.disconnect('default')
                        if self.using_lite:
                            connections.connect(alias='default', uri=str(self.db_path))
                        else:
                            connections.connect(alias='default', uri=self.uri)
                        collection = Collection(name=self.collection_name, using='default')
                        collection.drop()
                        logger.info(f"Dropped existing collection {self.collection_name} using low-level API")
                    except Exception as e2:
                        logger.warning(f"Failed to drop collection via low-level API: {e2}")
                        # Continue anyway, creation might still work if schema matches
            
            # Define fields for the schema
            fields = [
                FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=False),
                FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=self.dimension),
                FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),  # Store text content
                FieldSchema(name="metadata", dtype=DataType.JSON)  # Store metadata
            ]
            
            # Create the schema
            schema = CollectionSchema(fields=fields, description=f"Collection for {self.collection_name}")
            
            # Create the collection using the defined schema via the client
            logger.info(f"Creating collection {self.collection_name} with dimension {self.dimension} and explicit schema")
            
            # Try the simple MilvusClient approach first
            try:
                # This is the simple approach using MilvusClient, which works when the underlying issue is fixed
                result = self.client.create_collection(
                    collection_name=self.collection_name,
                    dimension=self.dimension,
                    # schema=schema # Some versions might support this, but others might not
                )
                logger.info(f"Created collection using MilvusClient API: {self.collection_name}")
                
                # For the index, use the client's method too
                if hasattr(self.client, 'create_index'):
                    try:
                        # After examining the pymilvus source code, we need to use IndexParams class
                        # Not a simple dictionary
                        index_params = IndexParams()
                        index_params.add_index(
                            field_name="vector",
                            index_type="AUTOINDEX",
                            metric_type="IP"
                        )
                        self.client.create_index(
                            collection_name=self.collection_name,
                            index_params=index_params
                        )
                        logger.info(f"Created index using MilvusClient API for collection: {self.collection_name}")
                    except Exception as e:
                        # Log but don't fail - index is helpful for search speed but not critical for storage
                        logger.warning(f"Failed to create index: {e}")
                        logger.info(f"Continuing without index - this might affect search performance but not storage")
                else:
                    logger.info(f"Client doesn't have create_index method - skipping index creation")
                
                return
                
            except Exception as e:
                logger.warning(f"Failed to create collection using MilvusClient API, trying lower-level API: {e}")
                
                # If the simplified approach fails, try the lower-level Collection approach
                # First, ensure we have a connection using the 'connections' module
                if self.using_lite:
                    # For Milvus Lite, connect to the local sqlite database
                    logger.info(f"Setting up low-level connection to Milvus Lite at {self.db_path}")
                    # The alias must be set as 'default' for the Collection to find it
                    connections.connect(
                        alias='default',  # This is crucial - Collection looks for 'default'
                        uri=str(self.db_path),
                        timeout=30
                    )
                else:
                    # For server connections, use the appropriate parameters
                    logger.info(f"Setting up low-level connection to Milvus server at {self.uri}")
                    auth_kwargs = {}
                    if self.token:
                        if ":" in self.token:
                            username, password = self.token.split(":", 1)
                            auth_kwargs = {"user": username, "password": password}
                        else:
                            auth_kwargs = {"token": self.token}
                    
                    connections.connect(
                        alias='default',
                        uri=self.uri,
                        timeout=30,
                        **auth_kwargs,
                        **self.kwargs
                    )
                    
                logger.info(f"Successfully set up low-level connection with alias 'default'")
                
                # Now create using the Collection class
                collection = Collection(
                    name=self.collection_name, 
                    schema=schema,
                    using='default'  # This will now find the connection we just created
                )
                logger.info(f"Created collection object: {self.collection_name} with explicit schema")

                # Load the collection to ensure index creation works
                collection.load()
                
                # Create an index for the vector field for efficient search
                index_params = {
                    "metric_type": "IP", # Or "L2" depending on embedding type
                    "index_type": "AUTOINDEX", # Or specific index like "HNSW", "IVF_FLAT"
                    "params": {} # Add specific params if not using AUTOINDEX
                }
                
                logger.info(f"Creating index for vector field in collection {self.collection_name}")
                collection.create_index(
                    field_name="vector",
                    index_params=index_params
                )
                logger.info(f"Index created for collection: {self.collection_name}")
        
        except Exception as e:
            # Improved error logging
            logger.exception(f"Failed to create collection or index for {self.collection_name}: {str(e)}")
            raise
            
    async def insert_batch(
        self, 
        ids: List[str], 
        contents: List[str], 
        embeddings: List[List[float]], 
        metadatas: List[Dict[str, Any]]
    ) -> int:
        """Insert a batch of documents into the collection.
        
        Args:
            ids: List of document IDs
            contents: List of document contents
            embeddings: List of embedding vectors
            metadatas: List of metadata dictionaries
            
        Returns:
            Number of inserted documents
        """
        if not self.client:
            await self.connect()
            
        # Double-check client is initialized
        if not self.client:
            raise ValueError("Failed to initialize Milvus client")
            
        try:
            # Prepare data for insertion - convert string IDs to integers
            records = []
            
            for i in range(len(ids)):
                # Convert string ID to integer by hashing
                int_id = abs(hash(ids[i])) % (2**63)  # Ensure it fits in int64
                
                records.append({
                    "id": int_id,
                    "content": contents[i],
                    "metadata": metadatas[i],
                    "vector": embeddings[i]
                })
            
            # Insert data
            logger.info(f"Inserting {len(records)} records into collection {self.collection_name}")
            
            insert_result = self.client.insert(
                collection_name=self.collection_name,
                data=records
            )
            
            num_inserted = len(ids)
            logger.info(f"Inserted {num_inserted} documents into collection {self.collection_name}")
            
            # Flush to ensure data is persisted
            self.client.flush(collection_name=self.collection_name)
            logger.info(f"Flushed collection: {self.collection_name}")
            
            return num_inserted
                
        except Exception as e:
            logger.error(f"Failed to insert batch: {str(e)}")
            raise
            
    async def close(self) -> None:
        """Close the connection to Milvus."""
        if self.client:
            try:
                # MilvusClient doesn't have an explicit close method,
                # but we can set it to None to release any references
                self.client = None
                logger.info(f"Disconnected from Milvus {self.uri}")
            except Exception as e:
                logger.error(f"Error closing Milvus connection: {str(e)}")

    def get_connection_details(self) -> Dict[str, Any]:
        """Get connection details for the Milvus collection."""
        return {
            "uri": self.uri,
            "collection_name": self.collection_name,
            "dimension": self.dimension,
            "using_lite": self.using_lite,
            "db_path": str(self.db_path) if self.db_path else None
        }

    @staticmethod
    async def create_mock_store(collection_name: str, mock_db_path: Optional[str] = None) -> Dict[str, Any]:
        """Create a mock vector store for testing purposes.
        
        Args:
            collection_name: Name of the mock collection
            mock_db_path: Optional path for mock database file
            
        Returns:
            Mock vector store details
        """
        # Simulate processing time
        await asyncio.sleep(1.0)
        
        # Use provided db_path or create default
        if not mock_db_path:
            mock_db_path = f"./mock_milvus_{collection_name}.db"
        
        # Create an empty file to simulate the database
        try:
            Path(mock_db_path).parent.mkdir(parents=True, exist_ok=True)
            with open(mock_db_path, "w") as f:
                f.write(f"MOCK MILVUS DB FOR {collection_name}")
            logger.info(f"Created mock database file at {mock_db_path}")
        except Exception as e:
            logger.warning(f"Could not create mock DB file: {e}")
            
        chunk_count = 10
        
        return {
            "collection_name": collection_name,
            "chunk_count": chunk_count,
            "vector_count": chunk_count,
            "db_path": mock_db_path,
            "connection_details": {
                "uri": mock_db_path,
                "collection_name": collection_name,
                "dimension": 1536,
                "using_lite": True
            },
            "metadata": {
                "mock": True,
                "timestamp": str(asyncio.get_event_loop().time())
            }
        } 