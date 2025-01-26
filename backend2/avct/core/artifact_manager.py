import os
import json
import logging
from typing import Dict, Any, Optional, Union
from threading import Lock
from pathlib import Path

logger = logging.getLogger(__name__)

class ArtifactManager:
    def __init__(self, base_dir: Union[str, Path]):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._locks: Dict[str, Lock] = {}
        self._locks_lock = Lock()
        logger.debug(f"Initialized ArtifactManager with base_dir: {self.base_dir}")
        
    def get_task_dir(self, task_id: str) -> Path:
        """Get the directory for a specific task."""
        task_dir = self.base_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        return task_dir
        
    def _get_task_lock(self, task_id: str) -> Lock:
        """Get or create a lock for a specific task."""
        logger.debug(f"Getting lock for task: {task_id}")
        with self._locks_lock:
            if task_id not in self._locks:
                logger.debug(f"Creating new lock for task: {task_id}")
                self._locks[task_id] = Lock()
            return self._locks[task_id]
    
    def _get_artifact_path(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Path:
        """Internal method to get the path to an artifact without locking."""
        task_dir = self.base_dir / task_id
        if subdir:
            task_dir = task_dir / subdir
        return task_dir / filename
    
    async def save_artifact(self, task_id: str, filename: str, content: Any, subdir: Optional[str] = None) -> Path:
        """Save an artifact to disk and return its path."""
        logger.debug(f"Saving artifact: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            
            # Create task directory if it doesn't exist
            task_dir = self.base_dir / task_id
            if subdir:
                task_dir = task_dir / subdir
            task_dir.mkdir(parents=True, exist_ok=True)
            logger.debug(f"Created task directory: {task_dir}")
            
            # Save the artifact
            file_path = self._get_artifact_path(task_id, filename, subdir)
            logger.debug(f"Saving to file path: {file_path}")
            try:
                if isinstance(content, (dict, list)):
                    logger.debug("Saving JSON content")
                    with open(file_path, 'w', encoding='utf-8') as f:
                        json.dump(content, f)
                elif isinstance(content, str):
                    logger.debug("Saving text content")
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(content)
                elif isinstance(content, bytes):
                    logger.debug("Saving binary content")
                    with open(file_path, 'wb') as f:
                        f.write(content)
                else:
                    raise ValueError(f"Unsupported content type: {type(content)}")
                
                logger.debug(f"Successfully saved artifact: {file_path}")
                logger.debug(f"File exists after save: {file_path.exists()}")
                return file_path
            except Exception as e:
                logger.error(f"Failed to save artifact: {e}")
                raise
            
    def get_artifact_path(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Path:
        """Get the path to an artifact."""
        logger.debug(f"Getting artifact path: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            path = self._get_artifact_path(task_id, filename, subdir)
            logger.debug(f"Returning artifact path: {path}")
            return path
            
    def artifact_exists(self, task_id: str, filename: str, subdir: Optional[str] = None) -> bool:
        """Check if an artifact exists."""
        logger.debug(f"Checking if artifact exists: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            path = self._get_artifact_path(task_id, filename, subdir)
            exists = path.exists()
            logger.debug(f"Artifact exists: {exists} at path: {path}")
            return exists
            
    def read_artifact(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Any:
        """Read an artifact from disk."""
        logger.debug(f"Reading artifact: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            path = self._get_artifact_path(task_id, filename, subdir)
            if not path.exists():
                logger.error(f"Artifact not found: {path}")
                raise FileNotFoundError(f"Artifact not found: {path}")
                
            if filename.endswith('.json'):
                with open(path, 'r', encoding='utf-8') as f:
                    content = json.load(f)
            elif any(filename.endswith(ext) for ext in ['.txt', '.md']):
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
            else:
                with open(path, 'rb') as f:
                    content = f.read()
                    
            logger.debug(f"Successfully read artifact: {path}")
            return content 