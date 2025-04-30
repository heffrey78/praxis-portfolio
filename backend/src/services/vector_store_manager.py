"""Vector store management for chat completions."""

import logging
import time
import json
import os
from pathlib import Path
from typing import Dict, Optional, Any, Union, List
from functools import lru_cache

# Define logger early
logger = logging.getLogger(__name__)

# Import necessary Agno components
from agno.embedder.openai import OpenAIEmbedder
from agno.vectordb.base import VectorDb
from agno.knowledge.agent import AgentKnowledge
from agno.document.base import Document

try:
    from agno.vectordb.milvus.milvus import Milvus
    logger.debug("Successfully imported Milvus from agno.vectordb.milvus.milvus")
except ImportError:
    Milvus = None 
    logger.debug("Milvus specific class not found, will rely on VectorDb.create")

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
        
    async def get_vector_store(self, task_id: str) -> Optional[AgentKnowledge]:
        """Get vector store knowledge object for the specified task ID.
        
        Args:
            task_id: Task ID corresponding to the artifact directory
            
        Returns:
            AgentKnowledge instance wrapping the vector store, or None
        """
        # Check cache first
        now = time.time()
        if task_id in self.cache:
            cache_entry = self.cache[task_id]
            if now - cache_entry["timestamp"] < CACHE_TTL:
                logger.debug(f"Using cached AgentKnowledge for task {task_id}")
                return cache_entry["store"]
            else:
                logger.debug(f"Cache expired for task {task_id}")
                del self.cache[task_id]
        
        try:
            openai_key = os.environ.get("OPENAI_API_KEY")
            if not openai_key:
                logger.warning("OPENAI_API_KEY environment variable not set, vector search may not work")
            
            artifacts_base = str(self.artifact_manager.base_dir)
            logger.debug(f"Using artifacts directory: {artifacts_base}")
            task_dir = Path(artifacts_base) / task_id
            logger.debug(f"Looking for Milvus DB files in task directory: {task_dir}")
            
            if not task_dir.exists():
                logger.warning(f"Task directory not found for task_id: {task_id}")
                return None
                
            db_files = list(task_dir.glob("milvus_*.db"))
            db_files = [f for f in db_files if "mock" not in f.name]
            
            if not db_files:
                logger.warning(f"No Milvus database files found for task_id: {task_id}")
                return None
                
            db_path = db_files[0]
            filename = db_path.stem
            collection_name = filename.replace("milvus_", "")
            logger.info(f"Using collection name: {collection_name} from file: {db_path}")
            
            db_path_str = str(db_path)
            logger.debug(f"Creating vector store object with URI: {db_path_str}")
            
            embedder = OpenAIEmbedder(id="text-embedding-ada-002")
            
            milvus_db: Optional[VectorDb] = None
            try:
                if Milvus:
                     milvus_db = Milvus(
                        collection=collection_name,
                        uri=db_path_str,
                        dim=1536,
                        embedder=embedder
                    )
                     logger.info("Successfully created Milvus vector store object directly")
                else:
                    raise NameError("Milvus class not imported directly")
            except (NameError, TypeError, Exception) as e1:
                logger.warning(f"Direct Milvus instantiation failed ({e1}), trying VectorDb.create")
                try:
                    milvus_db = VectorDb.create(
                        "milvus",
                        collection=collection_name,
                        uri=db_path_str,
                        dim=1536,
                        embedder=embedder
                    )
                    logger.info("Successfully created Milvus vector store object via VectorDb.create")
                except Exception as e2:
                    logger.error(f"Failed to create Milvus vector store object via VectorDb.create: {e2}")
                    raise
            
            if not milvus_db:
                 raise ValueError("Failed to create Milvus vector store object")

            # Wrap the Milvus vector store using AgentKnowledge
            try:
                knowledge_source = AgentKnowledge(vector_db=milvus_db)
                logger.info(f"Successfully wrapped Milvus DB in AgentKnowledge for collection {collection_name}")
            except Exception as e:
                 logger.error(f"Failed to wrap Milvus DB in AgentKnowledge: {e}")
                 raise
            
            # Cache the AgentKnowledge object
            self.cache[task_id] = {
                "store": knowledge_source,
                "timestamp": now
            }
            
            logger.info(f"Successfully loaded and wrapped vector store from {db_path}")
            return knowledge_source
            
        except ImportError as e:
            logger.error(f"Required Agno components not available: {e}")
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