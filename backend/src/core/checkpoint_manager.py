"""Checkpoint manager for pipeline state persistence and restoration."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import pickle  # nosec B403 - Safe usage: only pickles internally generated data within the application
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from filelock import FileLock

from src.core.dag_state import DAGState
from src.models.checkpoint import PipelineCheckpoint

if TYPE_CHECKING:
    from src.core.artifact_manager import ArtifactManager
    from src.core.context import PipelineContext


logger = logging.getLogger(__name__)

# Size threshold for large objects (1MB)
LARGE_OBJECT_THRESHOLD = 1024 * 1024


class CheckpointManager:
    """Manages checkpoint creation, storage, and restoration for pipeline execution."""

    def __init__(self, artifact_manager: "ArtifactManager") -> None:
        """Initialize checkpoint manager.

        Args:
            artifact_manager: Artifact manager for storage operations
        """
        self.artifact_manager = artifact_manager
        self._resume_locks: Dict[str, FileLock] = {}  # Changed to FileLock
        # Default timeout for resume locks (5 minutes)
        self._resume_lock_timeout = 300

    async def create_checkpoint(
        self,
        task_id: str,
        pipeline_id: str,
        dag_state: DAGState,
        context: PipelineContext,
        suspended_at_steps: List[str],
        suspend_data: Dict[str, Dict[str, Any]],
        suspend_reasons: Dict[str, str],
        expires_in_hours: int = 168,
        retry_count: int = 3,
    ) -> str:
        """Create checkpoint with retry logic.

        Args:
            task_id: Task identifier
            pipeline_id: Pipeline identifier
            dag_state: Current DAG execution state
            context: Pipeline execution context
            suspended_at_steps: Steps where suspension was requested
            suspend_data: Step-specific suspension data
            suspend_reasons: Reasons for suspension per step
            expires_in_hours: Hours until checkpoint expires (default 7 days)
            retry_count: Number of retries for transient failures

        Returns:
            Checkpoint ID

        Raises:
            RuntimeError: If checkpoint creation fails after retries
        """
        checkpoint_id = str(uuid.uuid4())
        # Handle both PipelineContext and ExecutionContext
        # ExecutionContext delegates to PipelineContext, so use artifacts_dir
        checkpoint_dir = Path(context.artifacts_dir) / "checkpoints"
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

        # Create checkpoint metadata
        checkpoint = PipelineCheckpoint(
            checkpoint_id=checkpoint_id,
            task_id=task_id,
            pipeline_id=pipeline_id,
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=expires_in_hours),
            suspended_at_steps=suspended_at_steps,
            suspend_data=suspend_data,
            suspend_reasons=suspend_reasons,
            dag_state_path=str(checkpoint_dir / f"{checkpoint_id}_dag_state.json"),
            context_path=str(checkpoint_dir / f"{checkpoint_id}_context.json"),
        )

        for attempt in range(retry_count):
            try:
                # Serialize DAG state
                dag_state_data = self._serialize_dag_state(dag_state)
                await self._save_json_with_lock(
                    Path(checkpoint.dag_state_path), dag_state_data
                )

                # Serialize context
                context_data, large_objects = self._serialize_context(context)
                await self._save_json_with_lock(
                    Path(checkpoint.context_path), context_data
                )

                # Save large objects separately
                large_objects_dir = checkpoint_dir / "large_objects"
                if large_objects:
                    large_objects_dir.mkdir(exist_ok=True)

                for key, value in large_objects.items():
                    object_path = large_objects_dir / f"{checkpoint_id}_{key}.pkl"
                    await self._save_pickle_with_lock(object_path, value)
                    checkpoint.large_objects[key] = str(object_path)

                # Save checkpoint metadata
                checkpoint_path = checkpoint_dir / f"{checkpoint_id}.json"
                await self._save_json_with_lock(
                    checkpoint_path, checkpoint.model_dump(mode="json")
                )

                # Update metadata index
                await self._update_checkpoint_index(task_id, checkpoint_id)

                logger.info(
                    f"Created checkpoint {checkpoint_id} for task {task_id} "
                    f"at steps {suspended_at_steps}"
                )
                return checkpoint_id

            except Exception as e:
                logger.error(
                    f"Failed to create checkpoint (attempt {attempt + 1}/{retry_count}): {e}"
                )
                if attempt == retry_count - 1:
                    raise RuntimeError(
                        f"Failed to create checkpoint after {retry_count} attempts: {e}"
                    ) from e
                await asyncio.sleep(1)  # Brief delay before retry

        # This should never be reached due to the raise above
        raise RuntimeError("Checkpoint creation failed unexpectedly")

    async def load_checkpoint(
        self, task_id: str, checkpoint_id: Optional[str] = None
    ) -> Optional[PipelineCheckpoint]:
        """Load checkpoint by ID or latest for task.

        Args:
            task_id: Task identifier
            checkpoint_id: Specific checkpoint ID (optional)

        Returns:
            Checkpoint if found and valid, None otherwise
        """
        checkpoint_dir = (
            Path(self.artifact_manager.get_task_dir(task_id)) / "checkpoints"
        )
        if not checkpoint_dir.exists():
            return None

        # Load specific checkpoint or find latest
        if checkpoint_id:
            checkpoint_path = checkpoint_dir / f"{checkpoint_id}.json"
        else:
            # Find latest valid checkpoint
            checkpoint_files = sorted(
                checkpoint_dir.glob("*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )

            # Filter out non-checkpoint files (like metadata.json)
            checkpoint_files = [
                f
                for f in checkpoint_files
                if f.name not in ("metadata.json", "large_objects")
                and not f.name.endswith("_dag_state.json")
                and not f.name.endswith("_context.json")
            ]

            if not checkpoint_files:
                return None

            # Find first non-expired checkpoint
            for cp_file in checkpoint_files:
                try:
                    data = await self._load_json_with_lock(cp_file)
                    checkpoint = PipelineCheckpoint(**data)
                    if not checkpoint.is_expired():
                        return checkpoint
                except Exception as e:
                    logger.error(f"Failed to load checkpoint {cp_file}: {e}")

            return None

        # Load specific checkpoint
        if not checkpoint_path.exists():
            return None

        try:
            data = await self._load_json_with_lock(checkpoint_path)
            checkpoint = PipelineCheckpoint(**data)

            # Check expiration
            if checkpoint.is_expired():
                logger.warning(f"Checkpoint {checkpoint_id} has expired")
                return None

            return checkpoint

        except Exception as e:
            logger.error(f"Failed to load checkpoint {checkpoint_id}: {e}")
            return None

    async def start_resume(self, checkpoint_id: str) -> bool:
        """Mark checkpoint as resuming, return False if already resuming.

        Uses file-based locking to ensure cross-process safety and automatic
        cleanup on process termination.

        Args:
            checkpoint_id: Checkpoint identifier

        Returns:
            True if resume started, False if already resuming
        """
        logger.info(f"Attempting to start resume for checkpoint {checkpoint_id}")

        # Load checkpoint first to get its path
        checkpoint = await self._load_checkpoint_by_id(checkpoint_id)
        if not checkpoint:
            logger.error(f"Checkpoint {checkpoint_id} not found")
            return False

        # Create a dedicated resume lock file path
        checkpoint_dir = Path(checkpoint.dag_state_path).parent
        resume_lock_path = checkpoint_dir / f"{checkpoint_id}_resume.lock"

        # Use FileLock with timeout for cross-process safety
        lock = FileLock(str(resume_lock_path), timeout=0)  # Non-blocking

        try:
            # Try to acquire the lock without blocking
            lock.acquire(blocking=False)
            logger.info(f"Acquired resume lock for checkpoint {checkpoint_id}")

            # Store lock in instance for later release
            # Type annotation already declares FileLock, so this is safe
            if checkpoint_id not in self._resume_locks:
                self._resume_locks[checkpoint_id] = lock  # type: ignore[assignment]

            # Check if checkpoint is stale (based on resume_started_at)
            if checkpoint.resume_started and checkpoint.resume_started_at:
                elapsed = datetime.now(timezone.utc) - checkpoint.resume_started_at
                if elapsed.total_seconds() < self._resume_lock_timeout:
                    logger.warning(
                        f"Checkpoint {checkpoint_id} has recent resume attempt "
                        f"({elapsed.total_seconds():.1f}s ago), refusing resume"
                    )
                    lock.release()
                    return False
                logger.info(
                    f"Checkpoint {checkpoint_id} has stale resume lock "
                    f"({elapsed.total_seconds():.1f}s old), proceeding"
                )

            # Update checkpoint with resume metadata
            checkpoint.resume_started = True
            checkpoint.resume_started_at = datetime.now(timezone.utc)

            # Save updated checkpoint
            checkpoint_path = checkpoint_dir / f"{checkpoint_id}.json"
            await self._save_json_with_lock(
                checkpoint_path, checkpoint.model_dump(mode="json")
            )

            logger.info(f"Successfully started resume for checkpoint {checkpoint_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to acquire resume lock for {checkpoint_id}: {e}")
            # If we managed to store the lock, clean it up
            if checkpoint_id in self._resume_locks:
                try:
                    self._resume_locks[checkpoint_id].release()
                    del self._resume_locks[checkpoint_id]
                except Exception:
                    # Lock release failed during cleanup - log but don't propagate
                    logger.debug(
                        f"Failed to release lock during cleanup for {checkpoint_id}"
                    )
            return False

    async def complete_resume(self, checkpoint_id: str) -> None:
        """Mark resume as complete and release all locks.

        Args:
            checkpoint_id: Checkpoint identifier
        """
        logger.info(f"Completing resume for checkpoint {checkpoint_id}")

        try:
            # Load checkpoint
            checkpoint = await self._load_checkpoint_by_id(checkpoint_id)
            if not checkpoint:
                logger.warning(
                    f"Checkpoint {checkpoint_id} not found during completion"
                )
                return

            # Update checkpoint
            checkpoint.resume_completed = True
            checkpoint.resume_completed_at = datetime.now(timezone.utc)
            # Clear the resume_started flag for future resumes
            checkpoint.resume_started = False

            # Save updated checkpoint
            checkpoint_path = (
                Path(checkpoint.dag_state_path).parent / f"{checkpoint_id}.json"
            )
            await self._save_json_with_lock(
                checkpoint_path, checkpoint.model_dump(mode="json")
            )

            logger.info(f"Successfully completed resume for checkpoint {checkpoint_id}")

        finally:
            # Release the file lock if we have it
            if checkpoint_id in self._resume_locks:
                try:
                    lock = self._resume_locks[checkpoint_id]
                    lock.release()
                    del self._resume_locks[checkpoint_id]
                    logger.info(f"Released resume lock for checkpoint {checkpoint_id}")
                except Exception as e:
                    logger.error(f"Error releasing lock for {checkpoint_id}: {e}")

    async def cleanup_stale_locks(self, task_id: str) -> None:
        """Clean up stale resume locks for a task.

        This method should be called before attempting a resume to ensure
        no stale locks prevent the operation.

        Args:
            task_id: Task identifier
        """
        logger.info(f"Cleaning up stale locks for task {task_id}")

        # Find checkpoint directory for this task
        task_dir = self.artifact_manager.get_task_dir(task_id)
        checkpoint_dir = task_dir / "checkpoints"

        if not checkpoint_dir.exists():
            logger.info(f"No checkpoint directory for task {task_id}")
            return

        # Find all checkpoint files
        for checkpoint_file in checkpoint_dir.glob("*.json"):
            # Skip metadata and auxiliary files
            if checkpoint_file.name.endswith(
                ("_context.json", "_dag_state.json", "metadata.json")
            ):
                continue

            try:
                # Load checkpoint
                checkpoint = await self._load_checkpoint_by_id(checkpoint_file.stem)
                if not checkpoint:
                    continue

                checkpoint_id = checkpoint.checkpoint_id
                resume_lock_path = checkpoint_dir / f"{checkpoint_id}_resume.lock"

                # Check if lock file exists
                if resume_lock_path.exists():
                    try:
                        # Check if checkpoint is stale
                        if checkpoint.resume_started and checkpoint.resume_started_at:
                            elapsed = (
                                datetime.now(timezone.utc)
                                - checkpoint.resume_started_at
                            )
                            if elapsed.total_seconds() > self._resume_lock_timeout:
                                logger.info(
                                    f"Removing stale lock for checkpoint {checkpoint_id} "
                                    f"(age: {elapsed.total_seconds():.1f}s)"
                                )
                                resume_lock_path.unlink()

                                # Also clear the resume_started flag in checkpoint
                                checkpoint.resume_started = False
                                checkpoint.resume_started_at = None
                                checkpoint_path = (
                                    checkpoint_dir / f"{checkpoint_id}.json"
                                )
                                await self._save_json_with_lock(
                                    checkpoint_path, checkpoint.model_dump(mode="json")
                                )
                    except Exception as e:
                        logger.error(
                            f"Error cleaning up lock for checkpoint {checkpoint_id}: {e}"
                        )
            except Exception as e:
                logger.error(f"Error processing checkpoint file {checkpoint_file}: {e}")

    async def force_unlock_checkpoint(self, checkpoint_id: str) -> bool:
        """Force unlock a checkpoint by removing all locks and resetting state.

        WARNING: This should only be used when you're certain no other process
        is using the checkpoint.

        Args:
            checkpoint_id: Checkpoint identifier

        Returns:
            True if unlock was successful
        """
        logger.warning(f"Force unlocking checkpoint {checkpoint_id}")

        try:
            # Load checkpoint
            checkpoint = await self._load_checkpoint_by_id(checkpoint_id)
            if not checkpoint:
                logger.error(f"Checkpoint {checkpoint_id} not found")
                return False

            checkpoint_dir = Path(checkpoint.dag_state_path).parent

            # Remove resume lock file if it exists
            resume_lock_path = checkpoint_dir / f"{checkpoint_id}_resume.lock"
            if resume_lock_path.exists():
                resume_lock_path.unlink()
                logger.info(f"Removed resume lock file for {checkpoint_id}")

            # Clear resume state in checkpoint
            checkpoint.resume_started = False
            checkpoint.resume_started_at = None

            # Save updated checkpoint
            checkpoint_path = checkpoint_dir / f"{checkpoint_id}.json"
            await self._save_json_with_lock(
                checkpoint_path, checkpoint.model_dump(mode="json")
            )

            # Remove from in-memory locks if present
            if checkpoint_id in self._resume_locks:
                with contextlib.suppress(Exception):
                    self._resume_locks[checkpoint_id].release()
                del self._resume_locks[checkpoint_id]

            logger.info(f"Successfully force unlocked checkpoint {checkpoint_id}")
            return True

        except Exception as e:
            logger.error(f"Error force unlocking checkpoint {checkpoint_id}: {e}")
            return False

    async def restore_dag_state(self, checkpoint: PipelineCheckpoint) -> DAGState:
        """Restore DAG state from checkpoint.

        Args:
            checkpoint: Checkpoint to restore from

        Returns:
            Restored DAG state
        """
        data = await self._load_json_with_lock(Path(checkpoint.dag_state_path))

        # Use DAGState's built-in deserialization
        return DAGState.from_dict(data)

    async def restore_context(
        self, checkpoint: PipelineCheckpoint, context: PipelineContext
    ) -> None:
        """Restore context data from checkpoint.

        Args:
            checkpoint: Checkpoint to restore from
            context: Context to restore into
        """
        data = await self._load_json_with_lock(Path(checkpoint.context_path))

        # Restore basic data
        checkpoint_data = data.get("data", {})
        logger.info(f"Restoring context data: {list(checkpoint_data.keys())}")

        # Handle both PipelineContext and ExecutionContext
        # ExecutionContext delegates to PipelineContext, so we can use dict-like interface
        for key, value in checkpoint_data.items():
            # Check if value is a pickled object
            if isinstance(value, dict) and "_pickle" in value:
                # Decode base64-encoded pickle
                pickled_data = base64.b64decode(value["_pickle"])
                context[key] = pickle.loads(pickled_data)  # nosec B301 - Safe: only loads checkpoint data created by the same application
            else:
                context[key] = value

        # Restore large objects
        for key, path in checkpoint.large_objects.items():
            value = await self._load_pickle_with_lock(Path(path))
            # Use dict-like interface for both context types
            context[key] = value

        # Restore loop context if present
        # Restore loop context using public methods
        if "loop_iteration_index" in data and hasattr(
            context, "set_loop_iteration_index"
        ):
            context.set_loop_iteration_index(data["loop_iteration_index"])
        if (
            "loop_step_name" in data
            and "loop_iteration_index" in data
            and hasattr(context, "set_loop_context")
        ):
            context.set_loop_context(
                data["loop_step_name"], data["loop_iteration_index"]
            )

        # Note: Providers and other non-serializable objects need to be
        # reconstructed by the caller based on saved configuration

    def _serialize_dag_state(self, dag_state: DAGState) -> Dict[str, Any]:
        """Serialize DAG state to JSON-compatible format."""
        # Use DAGState's built-in serialization
        return dag_state.to_dict()

    def _serialize_context(
        self, context: PipelineContext
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """Serialize context, separating large objects.

        Returns:
            Tuple of (serializable_data, large_objects)
        """
        # Handle both PipelineContext and ExecutionContext
        loop_iteration_index = None
        loop_step_name = None

        # Get loop context using public methods where available
        loop_iteration_index = None
        loop_step_name = None

        if hasattr(context, "get_loop_iteration_index"):
            loop_iteration_index = context.get_loop_iteration_index()
        elif (
            hasattr(context, "loop_iteration")
            and hasattr(context, "__class__")
            and context.__class__.__name__ == "ExecutionContext"
        ):
            # ExecutionContext specific
            loop_iteration_index = getattr(context, "loop_iteration", None)
            loop_step_name = getattr(context, "step_name", None)

        serializable_data: Dict[str, Any] = {
            "task_id": context.task_id,
            "loop_iteration_index": loop_iteration_index,
            "loop_step_name": loop_step_name,
            "data": {},
        }

        large_objects: Dict[str, Any] = {}

        # Process context data
        # Use get_data() for PipelineContext, extras for ExecutionContext
        if hasattr(context, "get_data"):
            # PipelineContext and ExecutionContext (via delegation)
            context_items = context.get_data().items()
        elif (
            hasattr(context, "extras")
            and hasattr(context, "__class__")
            and context.__class__.__name__ == "ExecutionContext"
        ):
            # ExecutionContext specific extras
            context_items = getattr(context, "extras", {}).items()
        else:
            context_items = {}.items()  # Empty dict items for type compatibility

        for key, value in context_items:
            # Skip non-serializable objects like providers
            if key.endswith("_provider") or key == "provider_manager":
                continue

            try:
                # Try JSON serialization first
                serialized = json.dumps(value)
                size = len(serialized.encode("utf-8"))

                if size > LARGE_OBJECT_THRESHOLD:
                    # Store large objects separately
                    large_objects[key] = value
                else:
                    serializable_data["data"][key] = value

            except (TypeError, ValueError):
                # Fall back to pickle for non-JSON types
                try:
                    pickled = pickle.dumps(value)
                    size = sys.getsizeof(pickled)

                    if size > LARGE_OBJECT_THRESHOLD:
                        large_objects[key] = value
                    else:
                        # Store base64-encoded pickle for small non-JSON objects
                        serializable_data["data"][key] = {
                            "_pickle": base64.b64encode(pickled).decode("utf-8")
                        }
                except Exception as e:
                    logger.warning(f"Could not serialize context key '{key}': {e}")

        return serializable_data, large_objects

    async def _save_json_with_lock(self, path: Path, data: Dict[str, Any]) -> None:
        """Save JSON data with file locking."""
        lock_path = path.with_suffix(".lock")
        lock = FileLock(str(lock_path), timeout=10)

        with lock:
            # Use json.dumps then write to handle any remaining non-serializable objects
            json_str = json.dumps(data, indent=2, default=str)
            path.write_text(json_str)

    async def _load_json_with_lock(self, path: Path) -> Dict[str, Any]:
        """Load JSON data with file locking."""
        lock_path = path.with_suffix(".lock")
        lock = FileLock(str(lock_path), timeout=10)

        with lock:
            return json.loads(path.read_text())

    async def _save_pickle_with_lock(self, path: Path, data: Any) -> None:
        """Save pickled data with file locking."""
        lock_path = path.with_suffix(".lock")
        lock = FileLock(str(lock_path), timeout=10)

        with lock:
            path.write_bytes(pickle.dumps(data))

    async def _load_pickle_with_lock(self, path: Path) -> Any:
        """Load pickled data with file locking."""
        lock_path = path.with_suffix(".lock")
        lock = FileLock(str(lock_path), timeout=10)

        with lock:
            return pickle.loads(path.read_bytes())  # nosec B301 - Safe: only loads checkpoint data created by the same application

    async def _load_checkpoint_by_id(
        self, checkpoint_id: str
    ) -> Optional[PipelineCheckpoint]:
        """Load checkpoint by ID without task_id."""
        # Search all task directories for the checkpoint
        artifacts_root = Path(self.artifact_manager.base_dir)

        # If artifacts_dir appears to be a task-specific dir, go to parent
        if artifacts_root.name and len(artifacts_root.name) == 36:  # UUID length
            artifacts_root = artifacts_root.parent

        for task_dir in artifacts_root.iterdir():
            if not task_dir.is_dir():
                continue

            checkpoint_path = task_dir / "checkpoints" / f"{checkpoint_id}.json"
            if checkpoint_path.exists():
                try:
                    data = await self._load_json_with_lock(checkpoint_path)
                    return PipelineCheckpoint(**data)
                except Exception as e:
                    logger.error(f"Failed to load checkpoint {checkpoint_id}: {e}")

        return None

    async def _update_checkpoint_index(self, task_id: str, checkpoint_id: str) -> None:
        """Update checkpoint metadata index."""
        checkpoint_dir = (
            Path(self.artifact_manager.get_task_dir(task_id)) / "checkpoints"
        )
        metadata_path = checkpoint_dir / "metadata.json"

        # Load existing metadata
        metadata = {}
        if metadata_path.exists():
            try:
                metadata = await self._load_json_with_lock(metadata_path)
            except Exception:
                metadata = {}

        # Update with new checkpoint
        if "checkpoints" not in metadata:
            metadata["checkpoints"] = []

        metadata["checkpoints"].append(
            {
                "checkpoint_id": checkpoint_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "task_id": task_id,
            }
        )

        # Save updated metadata
        await self._save_json_with_lock(metadata_path, metadata)
