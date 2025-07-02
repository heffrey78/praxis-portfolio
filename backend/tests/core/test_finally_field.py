"""Tests for the finally field in step configuration."""

import pytest

from src.core.step_config import StepConfig


class TestFinallyField:
    """Test cases for finally field validation and behavior."""

    def test_finally_field_defaults_to_false(self):
        """Test that is_finally defaults to False."""
        step = StepConfig(name="test", plugin="test_plugin")
        assert step.is_finally is False

    def test_finally_field_can_be_set_true(self):
        """Test that is_finally can be set to True."""
        step = StepConfig(name="test", plugin="test_plugin", is_finally=True)
        assert step.is_finally is True

    def test_finally_step_cannot_have_fail_on_error_true(self):
        """Test that finally steps cannot have fail_on_error=True."""
        with pytest.raises(
            ValueError, match="Finally step 'test' cannot have fail_on_error=true"
        ):
            StepConfig(
                name="test", plugin="test_plugin", is_finally=True, fail_on_error=True
            )

    def test_finally_step_can_have_fail_on_error_false(self):
        """Test that finally steps can have fail_on_error=False."""
        step = StepConfig(
            name="test", plugin="test_plugin", is_finally=True, fail_on_error=False
        )
        assert step.is_finally is True
        assert step.fail_on_error is False

    def test_finally_step_defaults_to_non_critical(self):
        """Test that finally steps default to non-critical."""
        step = StepConfig(name="test", plugin="test_plugin", is_finally=True)
        assert step.is_finally is True
        assert step.fail_on_error is False  # Defaults from critical=True

    def test_finally_field_with_dependencies(self):
        """Test that finally steps can have dependencies."""
        step = StepConfig(
            name="cleanup",
            plugin="cleanup_plugin",
            is_finally=True,
            depends_on=["setup", "process"],
        )
        assert step.is_finally is True
        assert step.depends_on == ["setup", "process"]

    def test_finally_field_with_config(self):
        """Test that finally steps can have configuration."""
        step = StepConfig(
            name="notify",
            plugin="notifier",
            is_finally=True,
            config={"message": "Pipeline complete"},
        )
        assert step.is_finally is True
        assert step.config == {"message": "Pipeline complete"}
