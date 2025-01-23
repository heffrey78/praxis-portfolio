import os
import json
import logging
from typing import Dict, Any, Optional
from threading import Lock

logger = logging.getLogger(__name__)

class ArtifactManager:
    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self._locks: Dict[str, Lock] = {}
        self._locks_lock = Lock()
        logger.debug(f"Initialized ArtifactManager with base_dir: {base_dir}")
        
    def _get_task_lock(self, task_id: str) -> Lock:
        """Get or create a lock for a specific task."""
        logger.debug(f"Getting lock for task: {task_id}")
        with self._locks_lock:
            if task_id not in self._locks:
                logger.debug(f"Creating new lock for task: {task_id}")
                self._locks[task_id] = Lock()
            return self._locks[task_id]
    
    def _get_artifact_path(self, task_id: str, filename: str, subdir: Optional[str] = None) -> str:
        """Internal method to get the path to an artifact without locking."""
        task_dir = os.path.join(self.base_dir, task_id)
        if subdir:
            task_dir = os.path.join(task_dir, subdir)
        return os.path.join(task_dir, filename)
    
    def save_artifact(self, task_id: str, filename: str, content: Any, subdir: Optional[str] = None) -> str:
        """Save an artifact to disk and return its path."""
        logger.debug(f"Saving artifact: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            
            # Create task directory if it doesn't exist
            task_dir = os.path.join(self.base_dir, task_id)
            if subdir:
                task_dir = os.path.join(task_dir, subdir)
            os.makedirs(task_dir, exist_ok=True)
            
            # Save the artifact
            file_path = self._get_artifact_path(task_id, filename, subdir)
            if isinstance(content, (dict, list)):
                with open(file_path, 'w') as f:
                    json.dump(content, f)
            elif isinstance(content, str):
                with open(file_path, 'w') as f:
                    f.write(content)
            elif isinstance(content, bytes):
                with open(file_path, 'wb') as f:
                    f.write(content)
            else:
                raise ValueError(f"Unsupported content type: {type(content)}")
            
            logger.debug(f"Successfully saved artifact: {file_path}")
            return file_path
            
    def get_artifact_path(self, task_id: str, filename: str, subdir: Optional[str] = None) -> str:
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
            exists = os.path.exists(path)
            logger.debug(f"Artifact exists: {exists} at path: {path}")
            return exists
            
    def read_artifact(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Any:
        """Read an artifact from disk."""
        logger.debug(f"Reading artifact: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            path = self._get_artifact_path(task_id, filename, subdir)
            if not os.path.exists(path):
                logger.error(f"Artifact not found: {path}")
                raise FileNotFoundError(f"Artifact not found: {path}")
                
            if filename.endswith('.json'):
                with open(path, 'r') as f:
                    content = json.load(f)
            elif any(filename.endswith(ext) for ext in ['.txt', '.md']):
                with open(path, 'r') as f:
                    content = f.read()
            else:
                with open(path, 'rb') as f:
                    content = f.read()
                    
            logger.debug(f"Successfully read artifact: {path}")
            return content 