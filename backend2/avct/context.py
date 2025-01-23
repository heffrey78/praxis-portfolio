from typing import Any, Dict, Optional
from pathlib import Path
from threading import Lock
from copy import deepcopy
from .utils.artifact_manager import ArtifactManager

class AVCTContext:
    def __init__(self, task_id: str, artifacts_dir: str):
        self.task_id = task_id
        self._artifacts_dir = artifacts_dir
        self._data: Dict[str, Any] = {}
        self._lock = Lock()
        self.artifact_manager = ArtifactManager(artifacts_dir)

    @property
    def artifacts_dir(self) -> str:
        return self._artifacts_dir

    def __getitem__(self, key: str) -> Any:
        with self._lock:
            return self._data[key]

    def __setitem__(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._data

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def update(self, other: Dict[str, Any]) -> None:
        with self._lock:
            self._data.update(other)

    def copy(self) -> 'AVCTContext':
        """Create a deep copy of the context."""
        with self._lock:
            new_context = AVCTContext(self.task_id, self._artifacts_dir)
            new_context._data = deepcopy(self._data)
            new_context.artifact_manager = self.artifact_manager  # Share artifact manager
            return new_context

    def save_artifact(self, filename: str, content: str | bytes, subdir: Optional[str] = None) -> Path:
        """Save an artifact for this task."""
        return self.artifact_manager.save_artifact(self.task_id, filename, content, subdir)

    def get_artifact_path(self, filename: str, subdir: Optional[str] = None) -> Path:
        """Get the path to an artifact for this task."""
        return self.artifact_manager.get_artifact_path(self.task_id, filename, subdir)

    def artifact_exists(self, filename: str, subdir: Optional[str] = None) -> bool:
        """Check if an artifact exists for this task."""
        return self.artifact_manager.artifact_exists(self.task_id, filename, subdir)

    def list_artifacts(self, subdir: Optional[str] = None) -> list[Path]:
        """List all artifacts for this task."""
        return self.artifact_manager.list_artifacts(self.task_id, subdir)
