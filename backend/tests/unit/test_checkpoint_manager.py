"""Unit tests for checkpoint manager."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, Mock, patch

import pytest

from src.core.artifact_manager import ArtifactManager
from src.core.checkpoint_manager import LARGE_OBJECT_THRESHOLD, CheckpointManager
from src.core.context import PipelineContext
from src.core.dag_executor import StepStatus
from src.core.dag_state import DAGState, StepState
from src.core.step_config import StepConfig


@pytest.fixture()
def artifact_manager(tmp_path: Path) -> ArtifactManager:
    """Create artifact manager for testing."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)

    manager = MagicMock(spec=ArtifactManager)
    manager.artifacts_dir = str(artifacts_dir)
    manager.base_dir = str(artifacts_dir)  # Add base_dir attribute
    manager.get_artifacts_dir = Mock(
        side_effect=lambda task_id: str(artifacts_dir / task_id)
    )

    # Add get_task_dir method that returns a Path object
    def get_task_dir_impl(task_id: str) -> Path:
        task_dir = artifacts_dir / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        return task_dir

    manager.get_task_dir = Mock(side_effect=get_task_dir_impl)
    return manager


@pytest.fixture()
def checkpoint_manager(artifact_manager: ArtifactManager) -> CheckpointManager:
    """Create checkpoint manager for testing."""
    return CheckpointManager(artifact_manager)


@pytest.fixture()
def sample_dag_state() -> DAGState:
    """Create sample DAG state for testing."""
    # Create step configs
    steps = [
        StepConfig(name="step1", plugin="plugin1", depends_on=[]),
        StepConfig(name="step2", plugin="plugin2", depends_on=["step1"]),
        StepConfig(name="step3", plugin="plugin3", depends_on=["step1"]),
    ]
    dag_state = DAGState(steps)

    # Add some completed steps
    step1 = StepState(
        name="step1",
        status=StepStatus.COMPLETED.value,
        start_time=(datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp(),
        end_time=(datetime.now(timezone.utc) - timedelta(minutes=4)).timestamp(),
        artifacts=["output1.txt", "data1.json"],
    )
    dag_state.step_states["step1"] = step1
    dag_state.completed_steps.add("step1")

    # Add a running step
    step2 = StepState(
        name="step2",
        status=StepStatus.RUNNING.value,
        start_time=(datetime.now(timezone.utc) - timedelta(minutes=2)).timestamp(),
    )
    dag_state.step_states["step2"] = step2
    dag_state.running_steps.add("step2")

    # Add a failed step
    step3 = StepState(
        name="step3",
        status=StepStatus.FAILED.value,
        start_time=(datetime.now(timezone.utc) - timedelta(minutes=3)).timestamp(),
        end_time=(datetime.now(timezone.utc) - timedelta(minutes=2)).timestamp(),
        error=Exception("Test error"),
    )
    dag_state.step_states["step3"] = step3
    dag_state.failed_steps.add("step3")

    dag_state.start_time = (
        datetime.now(timezone.utc) - timedelta(minutes=5)
    ).timestamp()

    return dag_state


@pytest.fixture()
def sample_context(tmp_path: Path) -> PipelineContext:
    """Create sample pipeline context for testing."""
    task_id = str(uuid.uuid4())
    artifacts_dir = tmp_path / "artifacts" / task_id
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    context = MagicMock(spec=PipelineContext)
    context.task_id = task_id
    context.artifacts_dir = str(artifacts_dir)
    context._data = {
        "input_file": "/path/to/input.txt",
        "output_data": {"result": "test", "count": 42},
        "large_data": "x" * (LARGE_OBJECT_THRESHOLD + 1000),  # Large object
        "binary_data": b"binary content",  # Non-JSON serializable
        "openai_provider": MagicMock(),  # Non-serializable provider
    }
    # Add get_data method to return the _data dictionary
    context.get_data = Mock(return_value=context._data)
    context._loop_iteration_index = 2
    context._loop_step_name = "process_items"

    # Add get_loop_iteration_index method for serialization
    context.get_loop_iteration_index = Mock(return_value=2)

    return context


@pytest.mark.asyncio()
class TestCheckpointManager:
    """Test checkpoint manager functionality."""

    async def test_create_checkpoint_basic(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test basic checkpoint creation."""
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={"step2": {"reason": "user_request"}},
            suspend_reasons={"step2": "User requested suspension"},
        )

        assert checkpoint_id is not None
        assert len(checkpoint_id) == 36  # UUID format

        # Verify checkpoint file was created
        checkpoint_dir = Path(sample_context.artifacts_dir) / "checkpoints"
        checkpoint_file = checkpoint_dir / f"{checkpoint_id}.json"
        assert checkpoint_file.exists()

        # Verify checkpoint content
        with checkpoint_file.open() as f:
            checkpoint_data = json.load(f)

        assert checkpoint_data["checkpoint_id"] == checkpoint_id
        assert checkpoint_data["task_id"] == sample_context.task_id
        assert checkpoint_data["pipeline_id"] == "test-pipeline"
        assert checkpoint_data["suspended_at_steps"] == ["step2"]
        assert checkpoint_data["suspend_data"]["step2"]["reason"] == "user_request"

    async def test_create_checkpoint_with_large_objects(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test checkpoint creation with large objects."""
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test suspension"},
        )

        # Verify large objects were saved separately
        checkpoint_dir = Path(sample_context.artifacts_dir) / "checkpoints"
        large_objects_dir = checkpoint_dir / "large_objects"
        assert large_objects_dir.exists()

        # Check that large_data was saved as separate file
        large_data_files = list(
            large_objects_dir.glob(f"{checkpoint_id}_large_data.pkl")
        )
        assert len(large_data_files) == 1

    async def test_create_checkpoint_retry_logic(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test checkpoint creation with retry on failure."""
        # Mock the save methods to fail first two times
        call_count = 0

        async def mock_save_json(path: Path, data: dict) -> None:
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise IOError("Simulated write failure")
            # Third call succeeds - use same logic as real method
            json_str = json.dumps(data, indent=2, default=str)
            with Path(path).open("w") as f:
                f.write(json_str)

        with patch.object(checkpoint_manager, "_save_json_with_lock", mock_save_json):
            checkpoint_id = await checkpoint_manager.create_checkpoint(
                task_id=sample_context.task_id,
                pipeline_id="test-pipeline",
                dag_state=sample_dag_state,
                context=sample_context,
                suspended_at_steps=["step2"],
                suspend_data={},
                suspend_reasons={"step2": "Test"},
                retry_count=3,
            )

            assert checkpoint_id is not None
            assert call_count >= 3  # Should have retried

    async def test_create_checkpoint_retry_exhausted(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test checkpoint creation fails after retries exhausted."""

        async def mock_save_json(path: Path, data: dict) -> None:
            raise IOError("Persistent write failure")

        with (
            patch.object(checkpoint_manager, "_save_json_with_lock", mock_save_json),
            pytest.raises(
                RuntimeError, match="Failed to create checkpoint after 3 attempts"
            ),
        ):
            await checkpoint_manager.create_checkpoint(
                task_id=sample_context.task_id,
                pipeline_id="test-pipeline",
                dag_state=sample_dag_state,
                context=sample_context,
                suspended_at_steps=["step2"],
                suspend_data={},
                suspend_reasons={"step2": "Test"},
                retry_count=3,
            )

    async def test_load_checkpoint_by_id(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test loading checkpoint by ID."""
        # Create a checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        # Load it back
        loaded = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )

        assert loaded is not None
        assert loaded.checkpoint_id == checkpoint_id
        assert loaded.task_id == sample_context.task_id
        assert loaded.pipeline_id == "test-pipeline"
        assert loaded.suspended_at_steps == ["step2"]

    async def test_load_latest_checkpoint(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test loading latest checkpoint for a task."""
        # Create multiple checkpoints
        checkpoint_ids = []
        for i in range(3):
            await asyncio.sleep(0.01)  # Ensure different timestamps
            checkpoint_id = await checkpoint_manager.create_checkpoint(
                task_id=sample_context.task_id,
                pipeline_id="test-pipeline",
                dag_state=sample_dag_state,
                context=sample_context,
                suspended_at_steps=[f"step{i}"],
                suspend_data={},
                suspend_reasons={f"step{i}": f"Test {i}"},
            )
            checkpoint_ids.append(checkpoint_id)

        # Load latest without specifying ID
        loaded = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id
        )

        assert loaded is not None
        assert loaded.checkpoint_id == checkpoint_ids[-1]  # Should be the latest
        assert loaded.suspended_at_steps == ["step2"]

    async def test_load_checkpoint_expired(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test that expired checkpoints are not loaded."""
        # Create an expired checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
            expires_in_hours=-1,  # Already expired
        )

        # Try to load it
        loaded = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )

        assert loaded is None  # Should not load expired checkpoint

    async def test_start_resume_success(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test starting resume successfully."""
        # Create a checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        # Start resume
        success = await checkpoint_manager.start_resume(checkpoint_id)
        assert success is True

        # Verify checkpoint was updated
        loaded = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )
        assert loaded is not None
        assert loaded.resume_started is True
        assert loaded.resume_started_at is not None
        assert loaded.is_resuming() is True

    async def test_start_resume_concurrent_protection(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test concurrent resume protection."""
        # Create a checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        # Start first resume
        success1 = await checkpoint_manager.start_resume(checkpoint_id)
        assert success1 is True

        # Try to start second resume (should fail)
        success2 = await checkpoint_manager.start_resume(checkpoint_id)
        assert success2 is False

    async def test_complete_resume(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test completing resume."""
        # Create and start resume
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        await checkpoint_manager.start_resume(checkpoint_id)

        # Complete resume
        await checkpoint_manager.complete_resume(checkpoint_id)

        # Verify checkpoint was updated
        loaded = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )
        assert loaded is not None
        assert loaded.resume_completed is True
        assert loaded.resume_completed_at is not None
        assert loaded.is_resuming() is False

    async def test_restore_dag_state(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test restoring DAG state from checkpoint."""
        # Create checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        # Load checkpoint
        checkpoint = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )
        assert checkpoint is not None

        # Restore DAG state
        restored_state = await checkpoint_manager.restore_dag_state(checkpoint)

        assert len(restored_state.step_states) == 3
        assert "step1" in restored_state.completed_steps
        assert "step2" in restored_state.running_steps
        assert "step3" in restored_state.failed_steps

        # Check step details
        step1 = restored_state.step_states["step1"]
        assert step1.status == StepStatus.COMPLETED.value
        assert step1.artifacts == ["output1.txt", "data1.json"]

        step3 = restored_state.step_states["step3"]
        # Error objects are preserved during serialization/deserialization
        assert isinstance(step3.error, Exception)
        assert str(step3.error) == "Test error"

    async def test_restore_context(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test restoring context from checkpoint."""
        # Create checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        # Load checkpoint
        checkpoint = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )
        assert checkpoint is not None

        # Create new context to restore into
        new_context = MagicMock(spec=PipelineContext)
        new_context._data = {}
        new_context._loop_iteration_index = None
        new_context._loop_step_name = None

        # Make the mock support dict-like access
        def mock_setitem(self: Any, key: str, value: Any) -> None:
            new_context._data[key] = value

        def mock_getitem(self: Any, key: str) -> Any:
            return new_context._data[key]

        new_context.__setitem__ = mock_setitem
        new_context.__getitem__ = mock_getitem

        # Add methods for loop context
        def set_loop_iteration_index(index: int) -> None:
            new_context._loop_iteration_index = index

        def set_loop_context(step_name: str, iteration_index: int) -> None:
            new_context._loop_step_name = step_name
            new_context._loop_iteration_index = iteration_index

        new_context.set_loop_iteration_index = Mock(
            side_effect=set_loop_iteration_index
        )
        new_context.set_loop_context = Mock(side_effect=set_loop_context)

        # Restore context
        await checkpoint_manager.restore_context(checkpoint, new_context)

        # Verify basic data was restored
        # The restoration happens through the dict-like interface, so check the _data dict
        assert "input_file" in new_context._data
        assert new_context._data["input_file"] == "/path/to/input.txt"
        assert "output_data" in new_context._data
        assert new_context._data["output_data"]["result"] == "test"
        assert new_context._data["output_data"]["count"] == 42

        # Verify large object was restored
        assert "large_data" in new_context._data
        assert len(new_context._data["large_data"]) > LARGE_OBJECT_THRESHOLD

        # Verify loop context was restored
        assert new_context._loop_iteration_index == 2
        # Note: loop_step_name is not serialized for PipelineContext, only ExecutionContext

        # Verify non-serializable objects were skipped
        assert "openai_provider" not in new_context._data

    async def test_serialize_dag_state(
        self, checkpoint_manager: CheckpointManager, sample_dag_state: DAGState
    ) -> None:
        """Test DAG state serialization."""
        serialized = checkpoint_manager._serialize_dag_state(sample_dag_state)

        assert "step_states" in serialized
        assert len(serialized["step_states"]) == 3

        assert serialized["completed_steps"] == ["step1"]
        assert serialized["running_steps"] == ["step2"]
        assert serialized["failed_steps"] == ["step3"]
        assert serialized["skipped_steps"] == []

        # Check datetime serialization - timestamps are stored as floats
        assert serialized["start_time"] is not None
        assert isinstance(serialized["start_time"], (float, int))

    async def test_serialize_context_with_pickle_fallback(
        self, checkpoint_manager: CheckpointManager, sample_context: PipelineContext
    ) -> None:
        """Test context serialization with pickle fallback."""
        serializable_data, large_objects = checkpoint_manager._serialize_context(
            sample_context
        )

        # Check basic serialization
        assert serializable_data["task_id"] == sample_context.task_id
        assert serializable_data["data"]["input_file"] == "/path/to/input.txt"

        # Check large object separation
        assert "large_data" in large_objects
        assert "large_data" not in serializable_data["data"]

        # Check pickle fallback for binary data
        assert "binary_data" in serializable_data["data"]
        assert "_pickle" in serializable_data["data"]["binary_data"]

        # Check non-serializable objects were skipped
        assert "openai_provider" not in serializable_data["data"]
        assert "openai_provider" not in large_objects

    async def test_checkpoint_metadata_index(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test checkpoint metadata index is updated."""
        # Create checkpoint
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
        )

        # Check metadata file was created
        checkpoint_dir = Path(sample_context.artifacts_dir) / "checkpoints"
        metadata_file = checkpoint_dir / "metadata.json"
        assert metadata_file.exists()

        # Verify metadata content
        with metadata_file.open() as f:
            metadata = json.load(f)

        assert "checkpoints" in metadata
        assert len(metadata["checkpoints"]) >= 1

        # Find our checkpoint in metadata
        found = False
        for cp in metadata["checkpoints"]:
            if cp["checkpoint_id"] == checkpoint_id:
                found = True
                assert cp["task_id"] == sample_context.task_id
                break

        assert found, f"Checkpoint {checkpoint_id} not found in metadata"

    async def test_checkpoint_expiration(
        self,
        checkpoint_manager: CheckpointManager,
        sample_dag_state: DAGState,
        sample_context: PipelineContext,
    ) -> None:
        """Test checkpoint expiration logic."""
        # Create checkpoint with custom expiration
        checkpoint_id = await checkpoint_manager.create_checkpoint(
            task_id=sample_context.task_id,
            pipeline_id="test-pipeline",
            dag_state=sample_dag_state,
            context=sample_context,
            suspended_at_steps=["step2"],
            suspend_data={},
            suspend_reasons={"step2": "Test"},
            expires_in_hours=24,  # 1 day
        )

        # Load and check it's not expired
        checkpoint = await checkpoint_manager.load_checkpoint(
            task_id=sample_context.task_id, checkpoint_id=checkpoint_id
        )
        assert checkpoint is not None
        assert not checkpoint.is_expired()

        # Check expiration time is set correctly
        expected_expiry = datetime.now(timezone.utc) + timedelta(hours=24)
        actual_expiry = checkpoint.expires_at

        # Allow 1 minute tolerance for test execution time
        assert abs((expected_expiry - actual_expiry).total_seconds()) < 60
