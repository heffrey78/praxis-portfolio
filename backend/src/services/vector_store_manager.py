"""Vector store management for chat completions."""

import logging
import time
import json
import os
from pathlib import Path
from typing import Dict, Optional, Any, Union
from functools import lru_cache

logger = logging.getLogger(__name__)

# Define time-to-live for cache entries in seconds (1 hour)
CACHE_TTL = 3600

class VectorStoreManager:
    """Manager for loading and caching vector stores."""
    
    def __init__(self, artifact_manager):
        """Initialize the vector store manager.
        
        Args:
            artifact_manager: Artifact manager for accessing task directories
        """
        self.artifact_manager = artifact_manager
        self.cache: Dict[str, Dict[str, Any]] = {}
        
    async def get_vector_store(self, task_id: str) -> Optional[Any]:
        """Get vector store for the specified task ID.
        
        Args:
            task_id: Task ID corresponding to the artifact directory
            
        Returns:
            Vector store instance or None if not found/loadable
        """
        # Check cache first
        now = time.time()
        if task_id in self.cache:
            cache_entry = self.cache[task_id]
            # If not expired, return cached instance
            if now - cache_entry["timestamp"] < CACHE_TTL:
                logger.debug(f"Using cached vector store for task {task_id}")
                return cache_entry["store"]
            else:
                # Remove expired entry
                logger.debug(f"Cache expired for task {task_id}")
                del self.cache[task_id]
        
        try:
            # Check if OpenAI API key is available for embedding
            openai_key = os.environ.get("OPENAI_API_KEY")
            if not openai_key:
                logger.warning("OPENAI_API_KEY environment variable not set, vector search may not work")
            
            # Import vectordb modules
            try:
                from agno.vectordb.milvus.milvus import Milvus
                logger.debug("Successfully imported Milvus from agno.vectordb.milvus.milvus")
            except ImportError:
                from agno.vectordb import VectorDb
                logger.debug("Successfully imported VectorDb from agno.vectordb")
            
            # Get task directory from artifact manager's base directory
            artifacts_base = str(self.artifact_manager.base_dir)
            logger.debug(f"Using artifacts directory: {artifacts_base}")
            task_dir = Path(artifacts_base) / task_id
            logger.debug(f"Looking for Milvus DB files in task directory: {task_dir}")
            
            if not task_dir.exists():
                logger.warning(f"Task directory not found for task_id: {task_id}")
                return None
                
            # Find Milvus DB files (non-mock ones)
            db_files = list(task_dir.glob("milvus_*.db"))
            db_files = [f for f in db_files if "mock" not in f.name]
            
            if not db_files:
                logger.warning(f"No Milvus database files found for task_id: {task_id}")
                return None
                
            # Use the first file found
            db_path = db_files[0]
            
            # Extract collection name from the DB file name
            # The format is typically milvus_collection_name.db
            filename = db_path.stem  # Gets filename without extension
            # Default collection name if parsing fails
            collection_name = filename.replace("milvus_", "")
            
            logger.info(f"Using collection name: {collection_name} from file: {db_path}")
            
            # Create the vector store with all required parameters
            db_path_str = str(db_path)
            logger.debug(f"Creating vector store with URI: {db_path_str}")
            
            # Create Milvus vector store directly
            try:
                vector_store = Milvus(
                    collection=collection_name,
                    uri=db_path_str,
                    dim=1536  # Default OpenAI embedding dimension
                )
                logger.info("Successfully created Milvus vector store")
            except NameError:
                # If Milvus is not directly available, use VectorDb factory
                vector_store = VectorDb.create(
                    "milvus",
                    collection=collection_name,
                    uri=db_path_str,
                    dim=1536
                )
                logger.info("Successfully created vector store via VectorDb.create")
            except Exception as e:
                logger.error(f"Failed to create vector store: {e}")
                raise
            
            # Cache the result
            self.cache[task_id] = {
                "store": vector_store,
                "timestamp": now
            }
            
            logger.info(f"Successfully loaded vector store from {db_path} for collection {collection_name}")
            return vector_store
            
        except ImportError as e:
            logger.error(f"Agno vectordb not available: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to load vector store for task {task_id}: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            return None
            
    def clear_cache(self) -> None:
        """Clear the entire cache."""
        self.cache.clear()
        logger.debug("Vector store cache cleared")
        
    def remove_from_cache(self, task_id: str) -> bool:
        """Remove a specific task's vector store from cache.
        
        Args:
            task_id: Task ID to remove from cache
            
        Returns:
            True if entry was in cache and removed, False otherwise
        """
        if task_id in self.cache:
            del self.cache[task_id]
            logger.debug(f"Removed task {task_id} from vector store cache")
            return True
        return False 