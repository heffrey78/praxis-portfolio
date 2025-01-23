from pathlib import Path
from typing import Dict, Optional
import os
import shutil
import logging
from threading import Lock

logger = logging.getLogger(__name__)

class ArtifactManager:
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._locks: Dict[str, Lock] = {}
        self._locks_lock = Lock()  # Lock for the locks dictionary itself

    def _get_task_lock(self, task_id: str) -> Lock:
        with self._locks_lock:
            if task_id not in self._locks:
                self._locks[task_id] = Lock()
            return self._locks[task_id]

    def create_artifact_dir(self, task_id: str) -> Path:
        """Create a directory for storing artifacts for a specific task."""
        artifact_dir = self.base_dir / task_id
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir

    def save_artifact(self, task_id: str, filename: str, content: str | bytes, subdir: Optional[str] = None) -> Path:
        """Save an artifact to the task's directory."""
        task_lock = self._get_task_lock(task_id)
        with task_lock:
            artifact_dir = self.base_dir / task_id
            if subdir:
                artifact_dir = artifact_dir / subdir
            artifact_dir.mkdir(parents=True, exist_ok=True)

            filepath = artifact_dir / filename
            mode = 'wb' if isinstance(content, bytes) else 'w'
            
            try:
                with open(filepath, mode) as f:
                    f.write(content)
                logger.debug(f"Saved artifact: {filepath}")
                return filepath
            except Exception as e:
                logger.error(f"Failed to save artifact {filename}: {str(e)}")
                raise

    def get_artifact_path(self, task_id: str, filename: str, subdir: Optional[str] = None) -> Path:
        """Get the path to an artifact."""
        task_lock = self._get_task_lock(task_id)
        with task_lock:
            artifact_dir = self.base_dir / task_id
            if subdir:
                artifact_dir = artifact_dir / subdir
            return artifact_dir / filename

    def artifact_exists(self, task_id: str, filename: str, subdir: Optional[str] = None) -> bool:
        """Check if an artifact exists."""
        task_lock = self._get_task_lock(task_id)
        with task_lock:
            filepath = self.get_artifact_path(task_id, filename, subdir)
            return filepath.exists()

    def list_artifacts(self, task_id: str, subdir: Optional[str] = None) -> list[Path]:
        """List all artifacts for a task."""
        artifact_dir = self.base_dir / task_id
        if subdir:
            artifact_dir = artifact_dir / subdir
        
        if not artifact_dir.exists():
            return []
            
        return list(artifact_dir.glob('**/*'))

    def read_artifact(self, task_id: str, filename: str, subdir: Optional[str] = None) -> str | bytes:
        """Read content from an artifact file."""
        task_lock = self._get_task_lock(task_id)
        with task_lock:
            filepath = self.get_artifact_path(task_id, filename, subdir)
            if not filepath.exists():
                raise FileNotFoundError(f"Artifact not found: {filepath}")
            mode = 'rb' if filepath.suffix in ['.mp3', '.mp4', '.wav'] else 'r'
            with open(filepath, mode) as f:
                return f.read() 