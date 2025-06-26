"""Execution context for pipeline execution.

This module provides a formal execution context that carries all cross-cutting
concerns through the pipeline execution stack, replacing the ad-hoc attribute
injection pattern.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Dict, List, Optional, TypeVar, Union

if TYPE_CHECKING:
    from src.core.agent_spec import AgentSpec
    from src.core.artifact_manager import ArtifactManager
    from src.core.checkpoint_manager import CheckpointManager
    from src.core.dependency_container import DependencyContainer
    from src.core.providers import ChatProvider
    from src.core.tool_registry import ToolRegistry
    from src.core.type_registry import TypeRegistry

T = TypeVar("T")


@dataclass
class ExecutionContext:
    """Formal execution context for pipeline execution.

    This context carries all runtime data needed during pipeline execution,
    eliminating the need for manual attribute copying and providing type safety.

    The context supports dict-like access for backward compatibility with code
    that expects PipelineContext behavior.
    """

    # Core execution data
    task_id: str
    artifact_manager: "ArtifactManager"
    container: "DependencyContainer"

    # Optional execution data
    type_registry: Optional["TypeRegistry"] = None
    checkpoint_manager: Optional["CheckpointManager"] = None
    tool_registry: Optional["ToolRegistry"] = None
    loop_iteration: Optional[int] = None
    step_name: Optional[str] = None

    # Suspension/resume data
    checkpoint_id: Optional[str] = None
    resume_data: Optional[Dict[str, Any]] = None
    is_resume: bool = False

    # Pipeline-specific data
    pipeline_tools: Optional[Dict[str, Any]] = None
    pipeline_config: Optional[Dict[str, Any]] = None

    # Agent-specific data
    agent_spec: Optional["AgentSpec"] = None

    # Session data
    session_id: Optional[str] = None

    # Provider data for AI interactions
    _provider: Optional["ChatProvider"] = None
    _model: Optional[str] = None

    # Extensibility
    extras: Dict[str, Any] = field(default_factory=dict)

    def spawn_child(self, **overrides: Any) -> "ExecutionContext":
        """Create a child context with selective overrides.

        This is useful when entering a new execution scope (e.g., a loop iteration
        or a specific step) where some context values need to change.

        Args:
            **overrides: Keyword arguments to override in the child context

        Returns:
            A new ExecutionContext with the specified overrides applied
        """
        return replace(self, **overrides)

    def get_artifact_path(self, *parts: str) -> str:
        """Get a path within the task's artifact directory.

        Args:
            *parts: Path components to join

        Returns:
            Full path within the artifact directory
        """
        return str(self.artifact_manager.get_artifact_path(self.task_id, *parts))

    def get_checkpoint_dir(self) -> str:
        """Get the checkpoint directory for this task.

        Returns:
            Path to the checkpoint directory
        """
        # Checkpoints are stored in a subdirectory of the artifacts directory
        checkpoint_dir = self.artifact_manager.get_artifact_path(
            self.task_id, "checkpoints"
        )
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        return str(checkpoint_dir)

    async def save_artifact(
        self,
        filename: str,
        content: Union[str, bytes, Dict[str, Any], List[Any]],
        subdir: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Save an artifact through the artifact manager.

        Args:
            filename: Name of the artifact file
            content: Content to save (string, bytes, dict, or list)
            subdir: Optional subdirectory within task directory
            metadata: Optional metadata to store with artifact

        Raises:
            RuntimeError: If saving fails
        """
        await self.artifact_manager.save_artifact(
            task_id=self.task_id,
            filename=filename,
            content=content,
            subdir=subdir,
            metadata=metadata,
        )

    # Dict-like interface for backward compatibility
    def __getitem__(self, key: str) -> Any:
        """Support dict-like access for backward compatibility."""
        if hasattr(self, key):
            return getattr(self, key)
        return self.extras.get(key)

    def __setitem__(self, key: str, value: Any) -> None:
        """Support dict-like assignment for backward compatibility."""
        if hasattr(self, key):
            setattr(self, key, value)
        else:
            self.extras[key] = value

    def __contains__(self, key: str) -> bool:
        """Support 'in' operator for backward compatibility."""
        return hasattr(self, key) or key in self.extras

    def get(self, key: str, default: Any = None) -> Any:
        """Support dict-like get for backward compatibility."""
        if hasattr(self, key):
            return getattr(self, key)
        return self.extras.get(key, default)

    def __getattr__(self, name: str) -> Any:
        """Support attribute access to extras for backward compatibility."""
        if name in self.extras:
            return self.extras[name]
        raise AttributeError(
            f"'{type(self).__name__}' object has no attribute '{name}'"
        )

    def __setattr__(self, name: str, value: Any) -> None:
        """Support attribute assignment for backward compatibility."""
        # Check if it's a defined field
        if name in self.__dataclass_fields__:
            object.__setattr__(self, name, value)
        else:
            # Store in extras for dynamic attributes
            if "extras" in self.__dict__:
                self.extras[name] = value
            else:
                object.__setattr__(self, name, value)

    # Provider methods for plugin compatibility
    def get_provider(self) -> Optional["ChatProvider"]:
        """Get the current AI provider."""
        return self._provider

    def set_provider(
        self, provider: "ChatProvider", model: Optional[str] = None
    ) -> None:
        """Set the AI provider and optional model for this context.

        Args:
            provider: ChatProvider instance to use
            model: Optional model identifier. If not provided, uses provider's default
        """
        self._provider = provider
        self._model = model

    def get_model(self) -> Optional[str]:
        """Get the current model identifier."""
        return self._model

    @property
    def has_provider(self) -> bool:
        """Check if a provider is configured."""
        return self._provider is not None


def create_execution_context(
    task_id: str, container: "DependencyContainer", **kwargs: Any
) -> ExecutionContext:
    """Factory function to create an ExecutionContext.

    This is the primary way to create a new execution context, ensuring
    all required dependencies are properly initialized.

    Args:
        task_id: Unique identifier for the task
        container: Dependency injection container
        **kwargs: Additional optional parameters

    Returns:
        Configured ExecutionContext instance
    """
    # Extract core services from container
    artifact_manager = container.get_artifact_manager()
    type_registry = container.get_type_registry()
    checkpoint_manager = container.get_checkpoint_manager()

    # Create context with all services
    return ExecutionContext(
        task_id=task_id,
        artifact_manager=artifact_manager,
        container=container,
        type_registry=type_registry,
        checkpoint_manager=checkpoint_manager,
        **kwargs,
    )
