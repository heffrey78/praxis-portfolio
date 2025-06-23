"""Unit tests for suspension exception classes."""

from __future__ import annotations

from typing import Any, Dict

from src.core.errors import PipelineSuspendedException, PluginSuspendedException


class TestPluginSuspendedException:
    """Tests for PluginSuspendedException."""

    def test_create_with_minimal_params(self) -> None:
        """Test creating exception with minimal parameters."""
        suspend_info = {"key": "value"}
        exc = PluginSuspendedException(
            message="Test suspension", suspend_info=suspend_info
        )

        assert str(exc) == "Test suspension"
        assert exc.suspend_info == suspend_info
        assert exc.resume_schema is None

    def test_create_with_resume_schema(self) -> None:
        """Test creating exception with resume schema."""
        suspend_info = {"current_page": 1, "total_pages": 10}
        resume_schema: Dict[str, Any] = {
            "type": "object",
            "properties": {
                "continue": {"type": "boolean"},
                "next_page": {"type": "integer"},
            },
        }

        exc = PluginSuspendedException(
            message="Pagination suspended",
            suspend_info=suspend_info,
            resume_schema=resume_schema,
        )

        assert exc.suspend_info == suspend_info
        assert exc.resume_schema == resume_schema

    def test_empty_suspend_info(self) -> None:
        """Test with empty suspend info dictionary."""
        exc = PluginSuspendedException(message="Suspended", suspend_info={})

        assert exc.suspend_info == {}
        assert len(exc.suspend_info) == 0


class TestPipelineSuspendedException:
    """Tests for PipelineSuspendedException."""

    def test_create_single_step(self) -> None:
        """Test creating exception for single suspended step."""
        exc = PipelineSuspendedException(
            message="Pipeline suspended",
            checkpoint_id="chk-123",
            suspended_steps=["process_data"],
        )

        assert str(exc) == "Pipeline suspended"
        assert exc.checkpoint_id == "chk-123"
        assert exc.suspended_steps == ["process_data"]
        assert len(exc.suspended_steps) == 1

    def test_create_multiple_steps(self) -> None:
        """Test creating exception for multiple suspended steps."""
        steps = ["download", "process", "analyze"]
        exc = PipelineSuspendedException(
            message="Multiple steps suspended",
            checkpoint_id="chk-456",
            suspended_steps=steps,
        )

        assert exc.suspended_steps == steps
        assert len(exc.suspended_steps) == 3

    def test_empty_suspended_steps(self) -> None:
        """Test with empty suspended steps list."""
        exc = PipelineSuspendedException(
            message="No steps suspended", checkpoint_id="chk-789", suspended_steps=[]
        )

        assert exc.suspended_steps == []
        assert len(exc.suspended_steps) == 0

    def test_exception_inheritance(self) -> None:
        """Test that exceptions inherit from correct base classes."""
        plugin_exc = PluginSuspendedException("test", {})
        pipeline_exc = PipelineSuspendedException("test", "id", [])

        # Check inheritance chain
        assert isinstance(plugin_exc, Exception)
        assert isinstance(pipeline_exc, Exception)

        # They should be different types
        assert not isinstance(plugin_exc, PipelineSuspendedException)
        assert not isinstance(pipeline_exc, PluginSuspendedException)
