"""Unit tests for checkpoint model."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.models.checkpoint import PipelineCheckpoint


class TestPipelineCheckpoint:
    """Test pipeline checkpoint model."""

    def test_checkpoint_creation(self) -> None:
        """Test basic checkpoint creation."""
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=168)

        checkpoint = PipelineCheckpoint(
            checkpoint_id="test-123",
            task_id="task-456",
            pipeline_id="my-pipeline",
            created_at=now,
            expires_at=expires,
            dag_state_path="/path/to/dag_state.json",
            context_path="/path/to/context.json",
        )

        assert checkpoint.checkpoint_id == "test-123"
        assert checkpoint.task_id == "task-456"
        assert checkpoint.pipeline_id == "my-pipeline"
        assert checkpoint.created_at == now
        assert checkpoint.expires_at == expires
        assert checkpoint.version == "1.0"
        assert checkpoint.resume_started is False
        assert checkpoint.resume_completed is False

    def test_checkpoint_with_suspension_data(self) -> None:
        """Test checkpoint with suspension information."""
        checkpoint = PipelineCheckpoint(
            checkpoint_id="test-123",
            task_id="task-456",
            pipeline_id="my-pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
            suspended_at_steps=["process", "validate"],
            suspend_data={
                "process": {"progress": 0.5},
                "validate": {"items_checked": 100},
            },
            suspend_reasons={
                "process": "User pause",
                "validate": "Checkpoint requested",
            },
        )

        assert len(checkpoint.suspended_at_steps) == 2
        assert "process" in checkpoint.suspended_at_steps
        assert checkpoint.suspend_data["process"]["progress"] == 0.5
        assert checkpoint.suspend_reasons["validate"] == "Checkpoint requested"

    def test_is_expired(self) -> None:
        """Test expiration check."""
        # Create expired checkpoint
        expired = PipelineCheckpoint(
            checkpoint_id="expired",
            task_id="task",
            pipeline_id="pipeline",
            created_at=datetime.now(timezone.utc) - timedelta(days=8),
            expires_at=datetime.now(timezone.utc) - timedelta(days=1),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
        )

        assert expired.is_expired() is True

        # Create valid checkpoint
        valid = PipelineCheckpoint(
            checkpoint_id="valid",
            task_id="task",
            pipeline_id="pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
        )

        assert valid.is_expired() is False

    def test_is_resuming(self) -> None:
        """Test resuming state check."""
        checkpoint = PipelineCheckpoint(
            checkpoint_id="test",
            task_id="task",
            pipeline_id="pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
        )

        # Initially not resuming
        assert checkpoint.is_resuming() is False

        # Start resume
        checkpoint.resume_started = True
        checkpoint.resume_started_at = datetime.now(timezone.utc)
        assert checkpoint.is_resuming() is True

        # Complete resume
        checkpoint.resume_completed = True
        checkpoint.resume_completed_at = datetime.now(timezone.utc)
        assert checkpoint.is_resuming() is False

    def test_large_objects_tracking(self) -> None:
        """Test large object path tracking."""
        checkpoint = PipelineCheckpoint(
            checkpoint_id="test",
            task_id="task",
            pipeline_id="pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
            large_objects={
                "dataset": "/path/large/dataset.pkl",
                "model_weights": "/path/large/weights.pkl",
            },
        )

        assert len(checkpoint.large_objects) == 2
        assert checkpoint.large_objects["dataset"] == "/path/large/dataset.pkl"

    def test_metadata_field(self) -> None:
        """Test metadata storage."""
        metadata = {
            "pipeline_version": "2.0",
            "checkpoint_reason": "scheduled",
            "custom_field": "value",
        }

        checkpoint = PipelineCheckpoint(
            checkpoint_id="test",
            task_id="task",
            pipeline_id="pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
            metadata=metadata,
        )

        assert checkpoint.metadata == metadata
        assert checkpoint.metadata["pipeline_version"] == "2.0"

    def test_model_serialization(self) -> None:
        """Test model can be serialized to JSON."""
        checkpoint = PipelineCheckpoint(
            checkpoint_id="test",
            task_id="task",
            pipeline_id="pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/dag.json",
            context_path="/path/ctx.json",
            suspended_at_steps=["step1"],
            metadata={"key": "value"},
        )

        # Should serialize without errors
        json_data = checkpoint.model_dump(mode="json")

        assert json_data["checkpoint_id"] == "test"
        assert json_data["task_id"] == "task"
        assert isinstance(json_data["created_at"], str)  # Datetime serialized to string
        assert isinstance(json_data["expires_at"], str)
        assert json_data["suspended_at_steps"] == ["step1"]
        assert json_data["metadata"]["key"] == "value"
