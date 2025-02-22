from typing import Any, Dict, Optional, TYPE_CHECKING
from pathlib import Path
from threading import Lock
from copy import deepcopy
from src.core.artifact_manager import ArtifactManager

if TYPE_CHECKING:
    from src.core.providers import ChatProvider

class PraxisContext:
    def __init__(self, task_id: str, artifact_manager: ArtifactManager):
        self.task_id = task_id
        self._data: Dict[str, Any] = {}
        self._lock = Lock()
        self.artifact_manager = artifact_manager
        self._provider: Optional['ChatProvider'] = None
        self._model: Optional[str] = None

    @property
    def artifacts_dir(self) -> str:
        """Get the task-specific artifacts directory."""
        return str(self.artifact_manager.get_task_dir(self.task_id))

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

    def copy(self) -> 'PraxisContext':
        """Create a deep copy of the context."""
        with self._lock:
            new_context = PraxisContext(self.task_id, self.artifact_manager)
            new_context._data = deepcopy(self._data)
            new_context._provider = self._provider
            new_context._model = self._model
            return new_context
            
    def set_provider(self, provider: 'ChatProvider', model: Optional[str] = None) -> None:
        """Set the AI provider and optional model for this context.
        
        Args:
            provider: ChatProvider instance to use
            model: Optional model identifier. If not provided, uses provider's default
        """
        with self._lock:
            self._provider = provider
            self._model = model
            
    def get_provider(self) -> Optional['ChatProvider']:
        """Get the current AI provider."""
        return self._provider
        
    def get_model(self) -> Optional[str]:
        """Get the current model identifier."""
        return self._model
        
    @property
    def has_provider(self) -> bool:
        """Check if a provider is configured."""
        return self._provider is not None

    async def save_artifact(self, filename: str, content: Any, content_type: Optional[str] = None) -> Path:
        """Save an artifact for this task.
        
        Args:
            filename: Name of the file to save
            content: Content to save (str, bytes, or JSON-serializable)
            content_type: Optional content type. If not provided, will be inferred from extension
            
        Returns:
            Path to the saved artifact
        """
        # Infer content type from extension if not provided
        if content_type is None:
            ext = Path(filename).suffix.lower()
            if ext == '.json':
                content_type = 'json'
            elif ext in ['.txt', '.md']:
                content_type = 'text'
            elif ext in ['.mp3', '.wav', '.m4a']:
                content_type = 'audio'
            elif ext in ['.mp4', '.mov', '.avi']:
                content_type = 'video'
            elif ext in ['.jpg', '.jpeg', '.png', '.gif']:
                content_type = 'image'
            else:
                content_type = 'other'
                
        return await self.artifact_manager.save_artifact(
            self.task_id,
            filename,
            content,
            subdir=content_type
        )

    def get_artifact_path(self, filename: str, subdir: Optional[str] = None) -> Path:
        """Get the path to an artifact for this task."""
        return self.artifact_manager.get_artifact_path(self.task_id, filename, subdir)

    def artifact_exists(self, filename: str, subdir: Optional[str] = None) -> bool:
        """Check if an artifact exists for this task."""
        return self.artifact_manager.artifact_exists(self.task_id, filename, subdir)

    def list_artifacts(self, subdir: Optional[str] = None) -> list[Path]:
        """List all artifacts for this task."""
        return self.artifact_manager.list_artifacts(self.task_id, subdir)
