"""Checkpoint manager for pipeline state persistence and restoration."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import pickle
import sys
import threading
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
        self._resume_locks: Dict[str, threading.Lock] = {}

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

        Args:
            checkpoint_id: Checkpoint identifier

        Returns:
            True if resume started, False if already resuming
        """
        # Use in-memory lock for this process
        if checkpoint_id not in self._resume_locks:
            self._resume_locks[checkpoint_id] = threading.Lock()

        # Try to acquire lock
        lock = self._resume_locks[checkpoint_id]

        # Try to acquire without blocking
        acquired = lock.acquire(blocking=False)
        if not acquired:
            return False

        try:
            # Load checkpoint
            checkpoint = await self._load_checkpoint_by_id(checkpoint_id)
            if not checkpoint:
                return False

            # Check if already resuming
            if checkpoint.is_resuming():
                return False

            # Update checkpoint
            checkpoint.resume_started = True
            checkpoint.resume_started_at = datetime.now(timezone.utc)

            # Save updated checkpoint
            checkpoint_path = (
                Path(checkpoint.dag_state_path).parent / f"{checkpoint_id}.json"
            )
            await self._save_json_with_lock(
                checkpoint_path, checkpoint.model_dump(mode="json")
            )

            return True

        except Exception:
            # Release lock on error
            lock.release()
            raise

    async def complete_resume(self, checkpoint_id: str) -> None:
        """Mark resume as complete.

        Args:
            checkpoint_id: Checkpoint identifier
        """
        try:
            # Load checkpoint
            checkpoint = await self._load_checkpoint_by_id(checkpoint_id)
            if not checkpoint:
                return

            # Update checkpoint
            checkpoint.resume_completed = True
            checkpoint.resume_completed_at = datetime.now(timezone.utc)

            # Save updated checkpoint
            checkpoint_path = (
                Path(checkpoint.dag_state_path).parent / f"{checkpoint_id}.json"
            )
            await self._save_json_with_lock(
                checkpoint_path, checkpoint.model_dump(mode="json")
            )

        finally:
            # Release lock
            if checkpoint_id in self._resume_locks:
                self._resume_locks[checkpoint_id].release()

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
        context._data.update(checkpoint_data)

        # Restore large objects
        for key, path in checkpoint.large_objects.items():
            value = await self._load_pickle_with_lock(Path(path))
            context._data[key] = value

        # Restore loop context if present
        if "loop_iteration_index" in data:
            context._loop_iteration_index = data["loop_iteration_index"]
        if "loop_step_name" in data:
            context._loop_step_name = data["loop_step_name"]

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
        serializable_data = {
            "task_id": context.task_id,
            "loop_iteration_index": context._loop_iteration_index,
            "loop_step_name": context._loop_step_name,
            "data": {},
        }

        large_objects = {}

        # Process context data
        for key, value in context._data.items():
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
            return pickle.loads(path.read_bytes())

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
