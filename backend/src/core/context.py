from typing import Any, Dict, Optional, TYPE_CHECKING, List
from pathlib import Path
from threading import Lock
from copy import deepcopy
import logging
from src.core.artifact_manager import ArtifactManager
from src.core.artifacts import ArtifactCommand

if TYPE_CHECKING:
    from src.core.providers import ChatProvider
    from src.core.dependency_container import DependencyContainer

logger = logging.getLogger(__name__)

class PipelineContext:
    """Context object for sharing data between pipeline steps.
    
    The context provides access to:
    - Task-specific data and parameters
    - Artifact storage and retrieval
    - AI provider configuration
    - Progress reporting
    - Transparent field type resolution
    """
    
    def __init__(self, task_id: str, artifact_manager: ArtifactManager):
        """Initialize the context.
        
        Args:
            task_id: ID of the task this context belongs to
            artifact_manager: Manager for storing artifacts
        """
        self.task_id = task_id
        self.artifact_manager = artifact_manager
        self._data: Dict[str, Any] = {}
        self._lock = Lock()
        self._provider = None
        self._model = None
        self._container = None  # DependencyContainer
        self._current_step = None  # Current step name
        self._loop_iteration_index: Optional[int] = None # Index for loop artifact naming

    @property
    def artifacts_dir(self) -> Path:
        """Get the directory where artifacts are stored for this task."""
        return self.artifact_manager.get_task_dir(self.task_id)

    def __getitem__(self, key: str) -> Any:
        with self._lock:
            # First try direct access
            if key in self._data:
                return self._data[key]
                
            # Try type compatibility resolution
            compatible_value = self._find_compatible_value(key)
            if compatible_value is not None:
                logger.debug(f"Resolved compatible field '{key}' through type compatibility")
                return compatible_value
                
            # Nothing found - raise the standard KeyError
            raise KeyError(key)

    def __setitem__(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value

    def __contains__(self, key: str) -> bool:
        with self._lock:
            if key in self._data:
                return True
                
            # Try compatibility check
            return self._find_compatible_value(key) is not None

    def _find_compatible_value(self, key: str) -> Optional[Any]:
        """Find a compatible value for the requested key based on semantic type."""
        # Import here to avoid circular imports
        try:
            from src.core.type_registry import get_type_registry
            registry = get_type_registry()
            
            # Add debug logging
            logger.debug(f"Looking for compatible value for key '{key}'")
            logger.debug(f"Available fields: {list(self._data.keys())}")
            
            # Look for any compatible field name in the context
            # Add explicit type check for text/content/transcript fields
            if key in ("text", "content", "transcript"):
                # First priority: check for the expected source field
                if "transcript" in self._data and isinstance(self._data["transcript"], str):
                    logger.debug(f"Found direct compatible field 'transcript' for '{key}'")
                    return self._data["transcript"]
                
                # Second priority: check for other text fields
                for text_field in ("text", "content", "transcript", "timestamped_text"):
                    if text_field in self._data and isinstance(self._data[text_field], str):
                        logger.debug(f"Found str-type compatible field '{text_field}' for '{key}'")
                        return self._data[text_field]
            
            # Fall back to standard registry compatibility 
            for field, value in self._data.items():
                if registry.are_compatible(field, key):
                    logger.debug(f"Registry says field '{field}' is compatible with '{key}'")
                    
                    # Extra check for text fields - they must be strings
                    if key in ("text", "content", "transcript") and not isinstance(value, str):
                        logger.warning(f"Field '{field}' matched as compatible with '{key}', but value is not a string. Type: {type(value)}")
                        continue  # Skip non-string values for text fields
                        
                    return value
        except ImportError:
            # Type registry not available, fall back to standard behavior
            pass
        except Exception as e:
            logger.error(f"Error finding compatible value for '{key}': {e}")
            
        return None

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def update(self, other: Dict[str, Any]) -> None:
        with self._lock:
            self._data.update(other)

    def copy(self) -> 'PipelineContext':
        """Create a deep copy of the context."""
        with self._lock:
            new_context = PipelineContext(self.task_id, self.artifact_manager)
            new_context._data = deepcopy(self._data)
            new_context._provider = self._provider
            new_context._model = self._model
            new_context._container = self._container
            new_context._current_step = self._current_step
            new_context._loop_iteration_index = self._loop_iteration_index
            return new_context
    
    def set_current_step(self, step_name: str) -> None:
        """Set the current step name for progress reporting.
        
        Args:
            step_name: Name of the currently executing step
        """
        self._current_step = step_name
        
    def set_container(self, container: 'DependencyContainer') -> None:
        """Set the dependency container reference.
        
        Args:
            container: DependencyContainer instance
        """
        self._container = container
        
    def update_progress(self, progress_pct: float, status_message: Optional[str] = None) -> None:
        """Update progress for the current step.
        
        This method allows plugins to report incremental progress during execution.
        The progress information will be stored in the task history and made available
        through the API.
        
        Args:
            progress_pct: Progress percentage (0-100)
            status_message: Optional message describing the current status
        """
        if not self.task_id or not self._current_step:
            return
            
        if self._container is None:
            import logging
            logging.warning("Cannot update progress: no container reference in context")
            return
            
        try:
            task_manager = self._container.get_task_manager()
            task_manager.update_step_progress(
                task_id=self.task_id,
                step_name=self._current_step,
                status="running",
                progress=progress_pct,
                message=status_message
            )
        except Exception as e:
            import logging
            logging.warning(f"Error updating progress: {str(e)}")
            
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

    async def save_artifact(self, filename: str, content: Any, content_type: Optional[str] = None) -> ArtifactCommand:
        """Save an artifact for this task.
        
        Args:
            filename: Name of the file to save
            content: Content to save (str, bytes, or JSON-serializable)
            content_type: Optional content type. If not provided, will be inferred from extension
            
        Returns:
            Command object with execution result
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
                
        # --- Enhancement: Modify filename if in loop context ---    
        effective_filename = filename # Default
        loop_index = getattr(self, '_loop_iteration_index', None)
        if loop_index is not None:
            try:
                import os # Import os here, only needed for loop case
                base, ext = os.path.splitext(filename)
                effective_filename = f"{base}_{loop_index}{ext}"
                logger.debug(f"Loop context detected (index {loop_index}). Mangling artifact name from '{filename}' to '{effective_filename}'")
            except Exception as e:
                logger.warning(f"Failed to mangle filename '{filename}' for loop index {loop_index}: {e}. Using original filename.")
                # Fallback to original filename if splitext or formatting fails
        # --- End Enhancement ---
                
        # Get content type for storage
        storage_type = self.artifact_manager._get_content_type(content)
                
        return await self.artifact_manager.save_artifact(
            self.task_id,
            effective_filename, # Use potentially modified filename
            content,
            subdir=content_type,
            metadata={"content_type": content_type, "storage_type": storage_type}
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
