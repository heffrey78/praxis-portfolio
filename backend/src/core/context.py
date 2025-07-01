import logging
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from src.core.artifact_manager import ArtifactManager

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer
    from src.core.providers import ChatProvider
    from src.core.type_registry import TypeRegistry

logger = logging.getLogger(__name__)


@dataclass
class ArtifactInfo:
    name: str  # Logical name (e.g., "transcript", "chapters")
    path: str  # Relative path within task dir (e.g., "text/transcript.txt")
    type: str  # File type/format (e.g., "json", "text")
    size: int  # Size in bytes


class PipelineContext:
    """Context object for sharing data between pipeline steps.

    PipelineContext is the foundational context for all pipeline operations,
    providing core functionality for data sharing, artifact management, and
    provider configuration. It serves as the primary interface for plugins
    to interact with the pipeline execution environment.

    ARCHITECTURAL RELATIONSHIP WITH ExecutionContext:

    PipelineContext handles:
    - Data storage and retrieval between steps
    - Artifact management and persistence
    - Provider (AI model) configuration
    - Type compatibility resolution
    - Progress reporting

    ExecutionContext wraps PipelineContext and adds:
    - Suspend/resume lifecycle management
    - Checkpoint tracking for recovery
    - Execution-specific metadata (loop iteration, step name)
    - Formal execution state management

    WHY TWO CONTEXTS?

    1. Separation of Concerns:
       - PipelineContext: Plugin-facing API, stable interface
       - ExecutionContext: Execution flow control, can evolve independently

    2. Backward Compatibility:
       - Existing plugins expect PipelineContext interface
       - New execution features added without breaking changes

    3. Migration Path:
       - Allows gradual transition to more formal execution model
       - Can eventually merge once all plugins modernized

    In practice:
    - Regular pipeline runs use PipelineContext directly
    - Advanced features (suspend/resume) use ExecutionContext wrapping PipelineContext
    - ExecutionContext delegates all pipeline operations to wrapped PipelineContext

    This design ensures single source of truth for pipeline state while
    enabling advanced execution control features.
    """

    def __init__(
        self,
        task_id: str,
        artifact_manager: ArtifactManager,
        type_registry: Optional["TypeRegistry"] = None,
    ) -> None:
        """Initialize the context.

        Args:
            task_id: ID of the task this context belongs to
            artifact_manager: Manager for storing artifacts
            type_registry: Optional TypeRegistry for field compatibility resolution
        """
        self.task_id = task_id
        self.artifact_manager = artifact_manager
        self._data: Dict[str, Any] = {}
        self._lock = Lock()
        self._provider: Optional[ChatProvider] = None
        self._model: Optional[str] = None
        self._container: Optional["DependencyContainer"] = None  # DependencyContainer
        self._current_step: Optional[str] = None  # Current step name
        self._loop_iteration_index: Optional[int] = (
            None  # Index for loop artifact naming
        )
        self._loop_step_name: Optional[str] = (
            None  # Name of the loop step for artifact naming
        )
        self._saved_artifacts: List[ArtifactInfo] = []  # Track saved artifacts
        self._type_registry = type_registry  # Store injected type registry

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
                logger.debug(
                    f"Resolved compatible field '{key}' through type compatibility"
                )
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
        # If no type registry is available, we can't do compatibility resolution
        if self._type_registry is None:
            return None

        registry = self._type_registry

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
            for text_field in (
                "text",
                "content",
                "transcript",
                "timestamped_transcript",
            ):
                if text_field in self._data and isinstance(self._data[text_field], str):
                    logger.debug(
                        f"Found str-type compatible field '{text_field}' for '{key}'"
                    )
                    return self._data[text_field]

        # Fall back to standard registry compatibility
        for field, value in self._data.items():
            if registry.are_compatible(field, key):
                logger.debug(
                    f"Registry says field '{field}' is compatible with '{key}'"
                )

                # Extra check for text fields - they must be strings
                if key in ("text", "content", "transcript") and not isinstance(
                    value, str
                ):
                    logger.warning(
                        f"Field '{field}' matched as compatible with '{key}', but value is not a string. Type: {type(value)}"
                    )
                    continue  # Skip non-string values for text fields

                return value

        return None

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def update(self, other: Dict[str, Any]) -> None:
        with self._lock:
            self._data.update(other)

    def copy(self) -> "PipelineContext":
        """Create a deep copy of the context."""
        with self._lock:
            new_context = PipelineContext(
                self.task_id, self.artifact_manager, self._type_registry
            )
            new_context._data = deepcopy(self._data)
            new_context._provider = self._provider
            new_context._model = self._model
            new_context._container = self._container
            new_context._current_step = self._current_step
            new_context._loop_iteration_index = self._loop_iteration_index
            new_context._loop_step_name = self._loop_step_name
            new_context._saved_artifacts = deepcopy(self._saved_artifacts)
            return new_context

    def set_current_step(self, step_name: str) -> None:
        """Set the current step name for progress reporting.

        Args:
            step_name: Name of the currently executing step
        """
        self._current_step = step_name

    def set_container(self, container: "DependencyContainer") -> None:
        """Set the dependency container reference.

        Args:
            container: DependencyContainer instance
        """
        self._container = container

    def update_progress(
        self, progress_pct: float, status_message: Optional[str] = None
    ) -> None:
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
                message=status_message,
            )
        except Exception as e:
            import logging

            logging.warning(f"Error updating progress: {str(e)}")

    def set_provider(
        self, provider: "ChatProvider", model: Optional[str] = None
    ) -> None:
        """Set the AI provider and optional model for this context.

        Args:
            provider: ChatProvider instance to use
            model: Optional model identifier. If not provided, uses provider's default
        """
        with self._lock:
            self._provider = provider
            self._model = model

    def get_provider(self) -> Optional["ChatProvider"]:
        """Get the current AI provider."""
        return self._provider

    def get_model(self) -> Optional[str]:
        """Get the current model identifier."""
        return self._model

    @property
    def has_provider(self) -> bool:
        """Check if a provider is configured."""
        return self._provider is not None

    def get_data(self) -> Dict[str, Any]:
        """Get a copy of the internal data dictionary."""
        with self._lock:
            return self._data.copy()

    def set_loop_iteration_index(self, index: Optional[int]) -> None:
        """Set the loop iteration index for artifact naming.

        Args:
            index: The iteration index, or None to clear
        """
        self._loop_iteration_index = index

    def get_loop_iteration_index(self) -> Optional[int]:
        """Get the current loop iteration index."""
        return self._loop_iteration_index

    def set_loop_context(self, step_name: str, iteration_index: int) -> None:
        """Set both loop step name and iteration index for artifact naming.

        Args:
            step_name: Name of the loop step
            iteration_index: The iteration index
        """
        self._loop_step_name = step_name
        self._loop_iteration_index = iteration_index

    def clear_loop_context(self) -> None:
        """Clear loop context (step name and iteration index)."""
        self._loop_step_name = None
        self._loop_iteration_index = None

    async def save_artifact(
        self,
        name: str,
        content: Any,
        subdir: Optional[str] = None,
        content_type: Optional[
            str
        ] = None,  # Logical name (optional, defaults to filename stem)
    ) -> str:
        """Saves an artifact and returns its relative path."""
        logger.info(
            f"PipelineContext.save_artifact: Called. name='{name}', type(content)='{type(content)}', subdir='{subdir}', content_type='{content_type}', loop_idx={self._loop_iteration_index}, loop_step={self._loop_step_name}"
        )
        filename_to_save = name
        if self._loop_iteration_index is not None:
            if self._loop_step_name:
                filename_to_save = (
                    f"{self._loop_step_name}_loop_{self._loop_iteration_index}_{name}"
                )
            else:
                filename_to_save = f"loop_{self._loop_iteration_index}_{name}"
            logger.debug(
                f"PipelineContext.save_artifact: Applying loop prefix. filename_to_save='{filename_to_save}'"
            )
        else:
            logger.debug(
                f"PipelineContext.save_artifact: No loop prefix. filename_to_save='{filename_to_save}'"
            )

        # Save using artifact manager
        logger.info(
            f"PipelineContext.save_artifact: Calling artifact_manager.save_artifact with task_id='{self.task_id}', filename_to_save='{filename_to_save}', subdir='{subdir}'"
        )
        await self.artifact_manager.save_artifact(
            self.task_id,
            filename_to_save,
            content,
            subdir=subdir,  # Pass subdir if provided
        )
        # Get the path to the saved artifact - this is not a coroutine
        saved_path = self.artifact_manager.get_artifact_path(
            self.task_id, filename_to_save, subdir=subdir
        )

        # Determine artifact type from extension
        artifact_type = (
            saved_path.suffix.lstrip(".") if saved_path.suffix else "unknown"
        )

        # Get artifact size
        try:
            artifact_size = saved_path.stat().st_size
        except FileNotFoundError:
            artifact_size = 0  # Should not happen if write_artifact succeeded

        # Record the saved artifact
        relative_path = str(
            saved_path.relative_to(self.artifact_manager.get_task_dir(self.task_id))
        )
        self._saved_artifacts.append(
            ArtifactInfo(
                name=name, path=relative_path, type=artifact_type, size=artifact_size
            )
        )
        logger.info(
            f"Saved artifact: name='{name}', path='{relative_path}', type='{artifact_type}', size={artifact_size}"
        )

        return relative_path

    def get_saved_artifacts(self) -> List[ArtifactInfo]:
        """Retrieve the list of artifacts saved during this context's lifetime."""
        return self._saved_artifacts

    def clear_saved_artifacts(self) -> None:
        """Clear the list of saved artifacts."""
        self._saved_artifacts = []

    def set_saved_artifacts(self, artifacts: List[ArtifactInfo]) -> None:
        """Set the list of saved artifacts.

        Args:
            artifacts: List of ArtifactInfo objects
        """
        self._saved_artifacts = artifacts

    def get_artifact_path(self, filename: str, subdir: Optional[str] = None) -> Path:
        """Get the path to an artifact for this task."""
        return self.artifact_manager.get_artifact_path(self.task_id, filename, subdir)

    def artifact_exists(self, filename: str, subdir: Optional[str] = None) -> bool:
        """Check if an artifact exists for this task."""
        return self.artifact_manager.artifact_exists(self.task_id, filename, subdir)

    def list_artifacts(self, subdir: Optional[str] = None) -> list[Path]:
        """List all artifacts for this task."""
        # Note: artifact_manager.list_artifacts returns List[ArtifactCommand], not paths
        # This needs to be implemented differently
        artifacts = self.artifact_manager.list_artifacts(self.task_id)
        # Convert ArtifactCommand objects to paths
        return [
            Path(
                self.artifact_manager.get_artifact_path(
                    self.task_id, cmd.filename, cmd.subdir
                )
            )
            for cmd in artifacts
        ]
