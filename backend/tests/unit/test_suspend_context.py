"""Unit tests for suspend context."""

from __future__ import annotations

from src.core.suspend_context import SuspendContext


class TestSuspendContext:
    """Test suspend context functionality."""

    def test_request_suspend_basic(self) -> None:
        """Test basic suspend request."""
        ctx = SuspendContext()

        ctx.request_suspend(step_name="process_data", reason="User requested pause")

        assert ctx.is_suspension_requested() is True
        assert "process_data" in ctx.suspended_steps
        assert ctx.suspend_reasons["process_data"] == "User requested pause"

    def test_request_suspend_with_data(self) -> None:
        """Test suspend request with additional data."""
        ctx = SuspendContext()

        suspend_data = {
            "progress": 0.75,
            "items_processed": 150,
            "checkpoint": "state_data",
        }

        ctx.request_suspend(
            step_name="batch_process",
            reason="Checkpoint at 75% completion",
            data=suspend_data,
        )

        assert ctx.is_suspension_requested() is True
        assert "batch_process" in ctx.suspended_steps
        assert ctx.suspend_data["batch_process"] == suspend_data
        assert ctx.suspend_data["batch_process"]["progress"] == 0.75

    def test_multiple_suspend_requests(self) -> None:
        """Test multiple steps requesting suspension."""
        ctx = SuspendContext()

        ctx.request_suspend("step1", "Reason 1", {"data": 1})
        ctx.request_suspend("step2", "Reason 2", {"data": 2})
        ctx.request_suspend("step3", "Reason 3")

        assert len(ctx.suspended_steps) == 3
        assert ctx.suspended_steps == ["step1", "step2", "step3"]
        assert len(ctx.suspend_reasons) == 3
        assert len(ctx.suspend_data) == 2  # step3 has no data

    def test_duplicate_suspend_request(self) -> None:
        """Test duplicate suspend requests from same step."""
        ctx = SuspendContext()

        ctx.request_suspend("process", "First reason", {"attempt": 1})
        ctx.request_suspend("process", "Updated reason", {"attempt": 2})

        # Should not duplicate in list
        assert ctx.suspended_steps == ["process"]
        assert len(ctx.suspended_steps) == 1

        # Should update reason and data
        assert ctx.suspend_reasons["process"] == "Updated reason"
        assert ctx.suspend_data["process"]["attempt"] == 2

    def test_is_suspension_requested_empty(self) -> None:
        """Test suspension check when no requests."""
        ctx = SuspendContext()
        assert ctx.is_suspension_requested() is False

    def test_get_suspension_info(self) -> None:
        """Test getting all suspension information."""
        ctx = SuspendContext()

        ctx.request_suspend("step1", "Test reason", {"key": "value"})
        ctx.checkpoint_id = "test-checkpoint-123"
        ctx.checkpoint_path = "/path/to/checkpoint"

        info = ctx.get_suspension_info()

        assert info["suspended_steps"] == ["step1"]
        assert info["suspend_reasons"]["step1"] == "Test reason"
        assert info["suspend_data"]["step1"]["key"] == "value"
        assert info["checkpoint_id"] == "test-checkpoint-123"
        assert info["checkpoint_path"] == "/path/to/checkpoint"

    def test_get_suspension_info_empty(self) -> None:
        """Test getting suspension info when empty."""
        ctx = SuspendContext()
        info = ctx.get_suspension_info()

        assert info["suspended_steps"] == []
        assert info["suspend_reasons"] == {}
        assert info["suspend_data"] == {}
        assert info["checkpoint_id"] is None
        assert info["checkpoint_path"] is None
