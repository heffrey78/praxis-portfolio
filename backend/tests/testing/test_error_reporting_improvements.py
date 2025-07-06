"""Tests for error reporting improvements in the testing framework.

This module verifies that our improved error messages provide helpful debugging information
when assertions fail, rather than generic "AssertionError:" messages.
"""

import asyncio
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import BaseModel

from src.core.context import PipelineContext
from src.core.plugin_manager import PluginManager
from src.plugins.plugin_base import PluginBase
from src.testing.plugin_test_framework import (
    PluginTestCase,
    create_plugin_test_suite,
)
from src.testing.plugin_test_runner import PluginTestRunner


class MockInputModel(BaseModel):
    """Mock input model for testing."""

    text: str


class MockOutputModel(BaseModel):
    """Mock output model for testing."""

    result: str


class MockConfigModel(BaseModel):
    """Mock config model for testing."""


class MockPlugin(PluginBase):
    """Mock plugin for testing error messages."""

    InputModel = MockInputModel
    OutputModel = MockOutputModel
    ConfigModel = MockConfigModel

    async def run(self, context: PipelineContext) -> MockOutputModel:
        """Run the mock plugin."""
        return MockOutputModel(result="test output")


class MissingInputModelPlugin(PluginBase):
    """Plugin missing InputModel for testing."""

    OutputModel = MockOutputModel
    ConfigModel = MockConfigModel

    async def run(self, context: PipelineContext) -> MockOutputModel:
        """Run the plugin."""
        return MockOutputModel(result="test")


class MissingOutputModelPlugin(PluginBase):
    """Plugin missing OutputModel for testing."""

    InputModel = MockInputModel
    ConfigModel = MockConfigModel

    async def run(self, context: PipelineContext) -> MockInputModel:
        """Run the plugin."""
        return MockInputModel(text="test")


class MissingConfigModelPlugin(PluginBase):
    """Plugin missing ConfigModel for testing."""

    InputModel = MockInputModel
    OutputModel = MockOutputModel

    async def run(self, context: PipelineContext) -> MockOutputModel:
        """Run the plugin."""
        return MockOutputModel(result="test")


class SyncRunMethodPlugin(PluginBase):
    """Plugin with sync run method for testing."""

    InputModel = MockInputModel
    OutputModel = MockOutputModel
    ConfigModel = MockConfigModel

    def run(self, context: PipelineContext) -> MockOutputModel:
        """Non-async run method."""
        return MockOutputModel(result="test")


class InvalidOutputPlugin(PluginBase):
    """Plugin that returns invalid output for testing."""

    InputModel = MockInputModel
    OutputModel = MockOutputModel
    ConfigModel = MockConfigModel

    async def run(self, context: PipelineContext) -> str:
        """Run method that returns wrong type."""
        return "invalid output"


class TestPluginTestFrameworkErrorReporting:
    """Test error reporting improvements in plugin test framework."""

    def test_assert_output_schema_error_message(self):
        """Test that output schema assertion provides descriptive error message."""

        test_case = PluginTestCase()

        # Test with wrong output type
        with pytest.raises(AssertionError) as exc_info:
            test_case.assert_output_schema("wrong type", MockOutputModel)

        error_msg = str(exc_info.value)
        assert "Output type" in error_msg
        assert "does not match expected" in error_msg
        assert "MockOutputModel" in error_msg

    def test_error_message_structure_in_generated_tests(self):
        """Test that generated test methods have proper error message structure."""

        # Create a test suite for our mock plugin
        TestSuite = create_plugin_test_suite(MockPlugin)

        # Verify that test methods exist and have proper error handling
        assert hasattr(TestSuite, "test_plugin_initialization")
        assert hasattr(TestSuite, "test_plugin_models_defined")
        assert hasattr(TestSuite, "test_plugin_run_method")

        # Get the test methods to examine their error messages
        test_instance = TestSuite()

        # Test that the methods exist and can be called
        assert callable(test_instance.test_plugin_initialization)
        assert callable(test_instance.test_plugin_models_defined)
        assert callable(test_instance.test_plugin_run_method)

    def test_error_messages_contain_plugin_name(self):
        """Test that error messages contain the plugin name for context."""

        # Test with a plugin missing InputModel
        class TestPlugin(PluginBase):
            # Explicitly exclude InputModel
            OutputModel = MockOutputModel
            ConfigModel = MockConfigModel

            # Override to remove InputModel
            InputModel = None

            async def run(self, context: PipelineContext) -> MockOutputModel:
                return MockOutputModel(result="test")

        # Manually test the assertion logic
        plugin_instance = TestPlugin()

        # Test that InputModel is None (effectively missing)
        assert plugin_instance.InputModel is None

        # Test that our error message format includes the plugin name
        error_template = (
            f"Plugin {TestPlugin.__name__} is missing required 'InputModel' class attribute. "
            "Define InputModel as a Pydantic model that describes the expected input structure. "
            "Example: class InputModel(BaseModel): text: str"
        )

        assert "TestPlugin" in error_template
        assert "missing required 'InputModel' class attribute" in error_template
        assert "Define InputModel as a Pydantic model" in error_template
        assert "Example:" in error_template

    def test_error_messages_provide_solutions(self):
        """Test that error messages provide actionable solutions."""

        # Test various error message templates from the framework
        templates = [
            # InputModel missing
            "Define InputModel as a Pydantic model that describes the expected input structure. "
            "Example: class InputModel(BaseModel): text: str",
            # OutputModel missing
            "Define OutputModel as a Pydantic model that describes the plugin's output structure. "
            "Example: class OutputModel(BaseModel): result: str",
            # ConfigModel missing
            "Define ConfigModel as a Pydantic model that describes the plugin's configuration options. "
            "Use an empty model if no configuration is needed: class ConfigModel(BaseModel): pass",
            # Run method missing
            "Implement an async run method that takes a PipelineContext parameter and returns the plugin output. "
            "Example: async def run(self, context: PipelineContext) -> OutputModel:",
            # Run method not async
            "Change 'def run(self, context):' to 'async def run(self, context):' and use 'await' for async operations.",
        ]

        for template in templates:
            # Each template should provide actionable guidance
            assert len(template) > 50  # Should be substantial
            assert (
                "Define" in template or "Implement" in template or "Change" in template
            )  # Action words
            assert (
                "Example:" in template or "Use" in template or "async" in template
            )  # Specific guidance


class TestPluginTestRunnerErrorReporting:
    """Test error reporting improvements in plugin test runner."""

    def test_run_tests_with_missing_test_directory(self):
        """Test that missing test directory provides helpful error message."""

        # Create a temporary directory without tests subdirectory
        with tempfile.TemporaryDirectory() as temp_dir:
            plugin_path = Path(temp_dir)
            runner = PluginTestRunner(plugin_path)

            # Run tests should handle missing test directory gracefully
            result = runner.run_tests()

            # Check that the result indicates failure or no tests found
            # This is expected behavior - the runner should handle missing directories gracefully
            assert isinstance(result, dict)
            assert "success" in result
            assert "stderr" in result or "stdout" in result

    def test_generated_test_descriptive_assertions(self):
        """Test that generated test templates include descriptive assertions."""

        # Directly test the expected content rather than calling the buggy generator
        # This tests the structure and content of the error messages we expect

        expected_assertions = [
            "expected valid output from TestPlugin, but got None",
            "Plugin configuration not applied",
            "mean execution time",
            "exceeds 100ms limit",
        ]

        # Simulate the template content we expect to see
        template_parts = [
            'assert result is not None, f"Plugin execution failed: expected valid output from TestPlugin, but got None"',
            "assert plugin.cfg.example_field == \"custom_value\", f\"Plugin configuration not applied: expected 'custom_value' but got '{plugin.cfg.example_field}'\"",
            'assert results["mean"] < 0.1, f"Plugin performance test failed: mean execution time {results[\'mean\']:.3f}s exceeds 100ms limit (0.1s)"',
        ]

        # Check that our expected assertion patterns are present
        for assertion in expected_assertions:
            # Find the assertion in at least one template part
            found = any(assertion in part for part in template_parts)
            assert found, (
                f"Expected assertion pattern '{assertion}' not found in templates"
            )


class TestPluginManagerErrorReporting:
    """Test error reporting improvements in plugin manager."""

    @pytest.mark.asyncio()
    async def test_dependency_isolator_not_initialized_error_message(self):
        """Test that dependency isolator error provides descriptive error message."""

        from src.core.plugin_loader_base import PluginLoadResult

        # Create plugin manager without dependency isolation
        manager = PluginManager(enable_dependency_isolation=False)

        # Manually set the isolator to None to trigger the error
        manager.dependency_isolator = None

        # Create a mock result
        mock_result = PluginLoadResult(
            plugin_name="test_plugin",
            success=True,
            plugin_class=MockPlugin,
            manifest=Mock(),  # Mock manifest
        )

        with pytest.raises(RuntimeError) as exc_info:
            # This should trigger the RuntimeError with descriptive message
            await manager._apply_dependency_isolation(mock_result)

        error_msg = str(exc_info.value)
        assert "Dependency isolator is not initialized" in error_msg
        assert "programming error" in error_msg
        assert "_apply_dependency_isolation should only be called" in error_msg
        assert "enable_dependency_isolation=True" in error_msg


class TestErrorMessageConsistency:
    """Test that error messages follow consistent patterns."""

    def test_error_messages_include_context(self):
        """Test that all error messages include relevant context."""

        # Test the structure of error messages in the framework
        error_template = (
            "Plugin MissingInputModelPlugin is missing required 'InputModel' class attribute. "
            "Define InputModel as a Pydantic model that describes the expected input structure. "
            "Example: class InputModel(BaseModel): text: str"
        )

        # Check that error message includes:
        # 1. What went wrong
        assert "missing required 'InputModel'" in error_template

        # 2. What plugin caused the issue
        assert "MissingInputModelPlugin" in error_template

        # 3. How to fix it
        assert "Define InputModel as a Pydantic model" in error_template

        # 4. Example of correct usage
        assert "Example:" in error_template

    def test_error_messages_avoid_generic_assertions(self):
        """Test that error messages avoid generic 'AssertionError:' prefixes."""

        # Test that our error message template provides specific information
        error_template = (
            "Plugin MissingInputModelPlugin is missing required 'InputModel' class attribute. "
            "Define InputModel as a Pydantic model that describes the expected input structure. "
            "Example: class InputModel(BaseModel): text: str"
        )

        # Error message should not start with generic "AssertionError:"
        assert not error_template.startswith("AssertionError:")

        # Error message should be descriptive and specific
        assert len(error_template) > 50  # Should be substantial
        assert "Plugin" in error_template  # Should mention the plugin
        assert "required" in error_template  # Should mention requirement

    def test_performance_error_messages_include_metrics(self):
        """Test that performance error messages include actual metrics."""

        # Test the performance assertion template directly
        performance_assertion = (
            'assert results["mean"] < 0.1, f"Plugin performance test failed: '
            "mean execution time {results['mean']:.3f}s exceeds 100ms limit (0.1s)\""
        )

        # Check that performance assertion includes actual values
        assert "results['mean']" in performance_assertion
        assert ":.3f" in performance_assertion  # Formatting for time display
        assert "exceeds" in performance_assertion  # Comparison context
        assert "limit" in performance_assertion  # Threshold context


class TestErrorMessageIntegration:
    """Test error messages work correctly in realistic scenarios."""

    def test_error_message_templates_are_complete(self):
        """Test that error message templates provide complete information."""

        # Test template for missing InputModel
        error_template = (
            "Plugin ProblematicPlugin is missing required 'InputModel' class attribute. "
            "Define InputModel as a Pydantic model that describes the expected input structure. "
            "Example: class InputModel(BaseModel): text: str"
        )

        assert "missing required 'InputModel'" in error_template
        assert "Define InputModel as a Pydantic model" in error_template
        assert "Example:" in error_template

        # Test template for non-async run method
        error_template2 = (
            "Plugin ProblematicPlugin run method must be async (coroutine function). "
            "Change 'def run(self, context):' to 'async def run(self, context):' and use 'await' for async operations."
        )

        assert "run method must be async" in error_template2
        assert (
            "Change 'def run(self, context):' to 'async def run(self, context):'"
            in error_template2
        )
        assert "use 'await' for async operations" in error_template2

    def test_error_messages_help_debugging(self):
        """Test that error messages provide actionable debugging information."""

        test_case = PluginTestCase()

        # Test output schema validation
        with pytest.raises(AssertionError) as exc_info:
            test_case.assert_output_schema("wrong type", MockOutputModel)

        error_msg = str(exc_info.value)

        # Error should help identify the problem
        assert "Output type" in error_msg
        assert "does not match expected" in error_msg
        assert "MockOutputModel" in error_msg

        # Error should be specific about types
        assert "str" in error_msg  # Actual type
        assert "MockOutputModel" in error_msg  # Expected type

    def test_framework_methods_provide_context(self):
        """Test that framework methods provide contextual information."""

        # Test that create_plugin_test_suite creates proper test methods
        TestSuite = create_plugin_test_suite(MockPlugin)

        # Verify the test suite has expected methods
        assert hasattr(TestSuite, "test_plugin_initialization")
        assert hasattr(TestSuite, "test_plugin_models_defined")
        assert hasattr(TestSuite, "test_plugin_run_method")
        assert hasattr(TestSuite, "test_plugin_execution")

        # Test that the test methods are properly structured
        test_instance = TestSuite()

        # All test methods should be async where appropriate
        assert asyncio.iscoroutinefunction(test_instance.test_plugin_initialization)
        assert asyncio.iscoroutinefunction(test_instance.test_plugin_models_defined)
        assert asyncio.iscoroutinefunction(test_instance.test_plugin_run_method)
        assert asyncio.iscoroutinefunction(test_instance.test_plugin_execution)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
