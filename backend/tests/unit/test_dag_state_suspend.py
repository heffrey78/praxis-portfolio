"""Unit tests for DAGState suspend/resume functionality."""

from __future__ import annotations

import time
from typing import Any, Dict, List

import pytest

from src.core.dag_state import DAGState
from src.core.step_config import StepConfig


class TestDAGStateSuspension:
    """Tests for DAGState suspension functionality."""

    @pytest.fixture()
    def basic_steps(self) -> List[StepConfig]:
        """Create basic step configuration."""
        return [
            StepConfig(name="step1", plugin="plugin1", depends_on=[]),
            StepConfig(name="step2", plugin="plugin2", depends_on=["step1"]),
            StepConfig(name="step3", plugin="plugin3", depends_on=["step1"]),
        ]

    def test_mark_step_suspended(self, basic_steps: List[StepConfig]) -> None:
        """Test marking a step as suspended."""
        dag_state = DAGState(basic_steps)

        # Mark step as running first
        dag_state.mark_step_running("step1")
        assert "step1" in dag_state.running_steps

        # Mark as suspended
        dag_state.mark_step_suspended("step1")

        assert "step1" in dag_state.suspended_steps
        assert "step1" not in dag_state.running_steps
        assert dag_state.step_states["step1"].status == "suspended"
        # Start time should be preserved
        assert dag_state.step_states["step1"].start_time is not None

    def test_mark_unknown_step_suspended(self, basic_steps: List[StepConfig]) -> None:
        """Test marking unknown step as suspended raises error."""
        dag_state = DAGState(basic_steps)

        with pytest.raises(ValueError, match="Unknown step: unknown"):
            dag_state.mark_step_suspended("unknown")

    def test_mark_step_resumed(self, basic_steps: List[StepConfig]) -> None:
        """Test marking a suspended step as resumed."""
        dag_state = DAGState(basic_steps)

        # Suspend a step
        dag_state.mark_step_running("step2")
        start_time = dag_state.step_states["step2"].start_time
        dag_state.mark_step_suspended("step2")

        # Resume it
        dag_state.mark_step_resumed("step2")

        assert "step2" not in dag_state.suspended_steps
        assert (
            "step2" not in dag_state.running_steps
        )  # Should not be in running_steps yet
        assert (
            dag_state.step_states["step2"].status == "pending"
        )  # Should be pending, ready to run
        # Start time should be preserved
        assert dag_state.step_states["step2"].start_time == start_time

    def test_mark_non_suspended_step_resumed(
        self, basic_steps: List[StepConfig]
    ) -> None:
        """Test resuming a non-suspended step raises error."""
        dag_state = DAGState(basic_steps)

        with pytest.raises(ValueError, match="Step step1 is not suspended"):
            dag_state.mark_step_resumed("step1")

    def test_suspended_steps_not_ready(self, basic_steps: List[StepConfig]) -> None:
        """Test that suspended steps are not considered ready."""
        dag_state = DAGState(basic_steps)

        # Complete first step
        dag_state.mark_step_completed("step1")

        # Step2 should be ready
        assert dag_state.is_step_ready("step2", {"step2": []}, {})

        # Suspend step2
        dag_state.mark_step_suspended("step2")

        # Now it should not be ready
        assert not dag_state.is_step_ready("step2", {"step2": []}, {})

    def test_get_remaining_steps_excludes_suspended(
        self, basic_steps: List[StepConfig]
    ) -> None:
        """Test that suspended steps are not in remaining steps."""
        dag_state = DAGState(basic_steps)

        # Initially all steps are remaining
        assert len(dag_state.get_remaining_steps()) == 3

        # Suspend one step
        dag_state.mark_step_suspended("step1")

        # Now only 2 steps remaining
        assert len(dag_state.get_remaining_steps()) == 2
        assert "step1" not in dag_state.get_remaining_steps()

    def test_multiple_suspended_steps(self, basic_steps: List[StepConfig]) -> None:
        """Test handling multiple suspended steps."""
        dag_state = DAGState(basic_steps)

        # Mark steps as running
        dag_state.mark_step_running("step1")
        dag_state.mark_step_completed("step1")
        dag_state.mark_step_running("step2")
        dag_state.mark_step_running("step3")

        # Suspend both parallel steps
        dag_state.mark_step_suspended("step2")
        dag_state.mark_step_suspended("step3")

        assert len(dag_state.suspended_steps) == 2
        assert "step2" in dag_state.suspended_steps
        assert "step3" in dag_state.suspended_steps
        assert len(dag_state.running_steps) == 0


class TestDAGStateSerialization:
    """Tests for DAGState serialization with suspension support."""

    def test_serialize_with_suspended_steps(self) -> None:
        """Test serializing DAG state with suspended steps."""
        steps = [
            StepConfig(name="download", plugin="downloader", depends_on=[]),
            StepConfig(name="process", plugin="processor", depends_on=["download"]),
        ]

        dag_state = DAGState(steps)
        dag_state.start_execution()

        # Execute and suspend
        dag_state.mark_step_completed("download", artifacts=["file.txt"])
        dag_state.mark_step_running("process")
        dag_state.mark_step_suspended("process")

        # Serialize
        data = dag_state.to_dict()

        assert "suspended_steps" in data
        assert data["suspended_steps"] == ["process"]
        assert data["step_states"]["process"]["status"] == "suspended"
        assert data["completed_steps"] == ["download"]

    def test_deserialize_with_suspended_steps(self) -> None:
        """Test deserializing DAG state with suspended steps."""
        data: Dict[str, Any] = {
            "steps": [
                {
                    "name": "step1",
                    "plugin": "plugin1",
                    "depends_on": [],
                    "config": {},
                    "connections": None,
                    "loop_config": None,
                    "condition": None,
                    "fail_on_error": True,
                }
            ],
            "step_states": {
                "step1": {
                    "name": "step1",
                    "status": "suspended",
                    "start_time": time.time(),
                    "end_time": None,
                    "error": None,
                    "artifacts": [],
                }
            },
            "completed_steps": [],
            "failed_steps": [],
            "running_steps": [],
            "skipped_steps": [],
            "suspended_steps": ["step1"],
            "start_time": time.time(),
            "end_time": None,
            "total_steps": 1,
            "step_numbers": {"step1": 1},
        }

        # Deserialize
        dag_state = DAGState.from_dict(data)

        assert "step1" in dag_state.suspended_steps
        assert dag_state.step_states["step1"].status == "suspended"
        assert len(dag_state.steps) == 1

    def test_round_trip_serialization(self) -> None:
        """Test full round-trip serialization."""
        steps = [
            StepConfig(name="a", plugin="p1", depends_on=[]),
            StepConfig(name="b", plugin="p2", depends_on=["a"]),
            StepConfig(name="c", plugin="p3", depends_on=["a"]),
        ]

        original = DAGState(steps)
        original.start_execution()
        original.mark_step_completed("a")
        original.mark_step_running("b")
        original.mark_step_suspended("b")
        original.mark_step_skipped("c")

        # Serialize and deserialize
        data = original.to_dict()
        restored = DAGState.from_dict(data)

        # Verify state matches
        assert restored.completed_steps == original.completed_steps
        assert restored.suspended_steps == original.suspended_steps
        assert restored.skipped_steps == original.skipped_steps
        assert restored.start_time == original.start_time

        # Verify step states
        for name in ["a", "b", "c"]:
            assert (
                restored.step_states[name].status == original.step_states[name].status
            )
