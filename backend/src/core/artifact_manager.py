"""Manages artifact storage and retrieval using a command pattern."""

import os
import json
import logging
from typing import Dict, Any, Optional, Union, List, TYPE_CHECKING
from threading import Lock
from pathlib import Path
from datetime import datetime
from .artifacts import (
    ArtifactCommand,
    ArtifactOperation,
    CommandStatus,
    ArtifactCommandHandler
)

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer

logger = logging.getLogger(__name__)

class ArtifactManager:
    """Manages artifact storage and retrieval using a command pattern.
    
    This class provides a high-level interface for storing and retrieving
    artifacts, using the command pattern to track all operations.
    """

    def __init__(self, base_dir: str, container: Optional['DependencyContainer'] = None):
        """Initialize the ArtifactManager.
        
        Args:
            base_dir: Base directory for storing artifacts
        """
        self.base_dir = Path(base_dir)
        self._container = container
        self.command_handler = ArtifactCommandHandler(self.base_dir)
        self.command_handler.setup_default_handlers()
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
    
    def _get_content_type(self, content: Any) -> str:
        """Determine content type."""
        if isinstance(content, (dict, list)):
            return "json"
        elif isinstance(content, str):
            return "text"
        elif isinstance(content, bytes):
            return "binary"
        else:
            return "unknown"
            
    async def save_artifact(
        self,
        task_id: str,
        filename: str,
        content: Union[str, bytes, dict, list],
        subdir: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> ArtifactCommand:
        """Save an artifact using the command pattern.
        
        Args:
            task_id: ID of the task this artifact belongs to
            filename: Name of the artifact file
            content: Content to save
            subdir: Optional subdirectory within task directory
            metadata: Optional metadata to store with artifact
            
        Returns:
            Command object with execution result
            
        Raises:
            RuntimeError: If saving fails
        """
        content_type = self._get_content_type(content)
        command = ArtifactCommand(
            operation=ArtifactOperation.SAVE,
            task_id=task_id,
            filename=filename,
            content=content,
            content_type=content_type,
            subdir=subdir,
            metadata=metadata or {}
        )
        
        logger.debug(f"ArtifactManager.save_artifact: Created ArtifactCommand: id={command.id}, task_id={task_id}, op={command.operation}, file={filename}, subdir={subdir}, type={content_type}")

        result = await self.command_handler.execute(command)
        if not result:
            raise RuntimeError("Failed to save artifact: Command execution terminated")
        if result.status == CommandStatus.FAILED:
            raise RuntimeError(f"Failed to save artifact: {result.error}")
        return result

    def get_task_artifacts(self, task_id: str) -> List[ArtifactCommand]:
        """Get all artifacts for a task.
        
        Args:
            task_id: ID of task to get artifacts for
            
        Returns:
            List of artifact commands for the task
        """
        return self.command_handler.get_task_artifacts(task_id)

    def get_artifact_path(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Path:
        """Get the path to an artifact."""
        path = self.base_dir / task_id
        if subdir:
            path = path / subdir
        return path / filename
            
    def artifact_exists(self, task_id: str, filename: str, subdir: Optional[str] = None) -> bool:
        """Check if an artifact exists."""
        path = self.get_artifact_path(task_id, filename, subdir)
        return path.exists()
            
    def _get_artifact_path(self, command: ArtifactCommand) -> Path:
        """Get the full path for an artifact.
        
        Args:
            command: Command containing artifact details
            
        Returns:
            Path to the artifact file
        """
        path = self.base_dir / command.task_id
        if command.subdir:
            path = path / command.subdir
        return path / command.filename

    def read_artifact(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Any:
        """Read an artifact from disk."""
        logger.debug(f"Reading artifact: {filename} for task: {task_id}")
        with self._get_task_lock(task_id):
            logger.debug(f"Acquired lock for task: {task_id}")
            path = self.get_artifact_path(task_id, filename, subdir)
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

    def list_artifacts(self, task_id: str) -> List[ArtifactCommand]:
        """List all artifacts for a given task.
        
        Args:
            task_id: ID of the task to list artifacts for
            
        Returns:
            List of ArtifactCommand objects representing the artifacts
        """
        task_dir = self.get_task_dir(task_id)
        if not task_dir.exists():
            return []
            
        artifacts = []
        for file_path in task_dir.glob("*"):
            if file_path.is_file():
                with open(file_path, "rb") as f:
                    content = f.read()
                artifacts.append(ArtifactCommand(
                    operation=ArtifactOperation.SAVE,
                    task_id=task_id,
                    filename=file_path.name,
                    content=content,
                    content_type=self._get_content_type(content),
                    subdir=None,
                    metadata={}
                ))
        return artifacts 