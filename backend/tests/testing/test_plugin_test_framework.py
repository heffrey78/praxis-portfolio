"""Tests for the plugin testing framework."""

import asyncio
import tempfile
from pathlib import Path
from typing import Any, Dict
from unittest.mock import AsyncMock, Mock, patch

import pytest
from pydantic import BaseModel

from src.plugins.plugin_base import PluginBase
from src.testing.plugin_test_framework import (
    PluginCompatibilityTester,
    PluginPerformanceTester,
    PluginTestCase,
    PluginTestFixtures,
    create_plugin_test_suite,
)


class MockInputModel(BaseModel):
    """Mock input model for testing."""

    text: str


class MockOutputModel(BaseModel):
    """Mock output model for testing."""

    result: str


class MockConfigModel(BaseModel):
    """Mock config model for testing."""

    example_field: str = "default"


class MockPlugin(PluginBase):
    """Mock plugin for testing."""

    InputModel = MockInputModel
    OutputModel = MockOutputModel
    ConfigModel = MockConfigModel

    async def initialize(self) -> None:
        """Initialize the plugin."""
        pass

    async def cleanup(self) -> None:
        """Cleanup the plugin."""
        pass

    async def run(self, context):
        """Mock run method."""
        input_data = self.InputModel(**context["input"])
        return self.OutputModel(result=f"Processed: {input_data.text}")


class TestPluginTestCase:
    """Test the PluginTestCase base class."""

    def test_create_test_context(self):
        """Test creating test context."""
        test_case = PluginTestCase()
        data = {"key1": "value1", "key2": {"nested": "value"}}

        context = test_case.create_test_context(data)

        assert context["key1"] == "value1"
        assert context["key2"]["nested"] == "value"
        assert context.task_id == "test"

    @pytest.mark.asyncio()
    async def test_run_plugin(self):
        """Test running a plugin with test data."""
        test_case = PluginTestCase()
        plugin = MockPlugin()
        input_data = {"input": {"text": "test input"}}

        result = await test_case.run_plugin(plugin, input_data)

        assert isinstance(result, MockOutputModel)
        assert result.result == "Processed: test input"

    @pytest.mark.asyncio()
    async def test_run_plugin_with_config(self):
        """Test running a plugin with configuration."""
        test_case = PluginTestCase()
        plugin = MockPlugin()
        input_data = {"input": {"text": "test"}}
        config = {"example_field": "custom"}

        result = await test_case.run_plugin(plugin, input_data, config)

        assert isinstance(result, MockOutputModel)

    def test_assert_output_schema_valid(self):
        """Test schema assertion with valid output."""
        test_case = PluginTestCase()
        output = MockOutputModel(result="test")

        # Should not raise
        test_case.assert_output_schema(output, MockOutputModel)

    def test_assert_output_schema_invalid(self):
        """Test schema assertion with invalid output."""
        test_case = PluginTestCase()
        output = {"result": "test"}  # Dict instead of model

        with pytest.raises(AssertionError):
            test_case.assert_output_schema(output, MockOutputModel)


class TestPluginTestFixtures:
    """Test the PluginTestFixtures class."""

    def test_sample_text_input(self):
        """Test sample text input fixture."""
        data = PluginTestFixtures.sample_text_input()

        assert "input" in data
        assert "text" in data["input"]
        assert "metadata" in data["input"]
        assert data["input"]["text"] == "This is a sample text for testing."

    def test_sample_json_input(self):
        """Test sample JSON input fixture."""
        data = PluginTestFixtures.sample_json_input()

        assert "input" in data
        assert "data" in data["input"]
        assert "users" in data["input"]["data"]
        assert len(data["input"]["data"]["users"]) == 2

    def test_sample_file_artifact(self):
        """Test file artifact creation."""
        file_path = PluginTestFixtures.sample_file_artifact("test content")

        assert file_path.exists()
        assert file_path.read_text() == "test content"

        # Cleanup
        file_path.unlink()

    @pytest.mark.asyncio()
    async def test_mock_api_response(self):
        """Test mock API response."""
        data = {"status": "ok", "value": 42}
        mock_response = PluginTestFixtures.mock_api_response(data, 200)

        assert mock_response.status == 200
        assert await mock_response.json() == data
        assert await mock_response.text() == '{"status": "ok", "value": 42}'


class TestPluginPerformanceTester:
    """Test the PluginPerformanceTester class."""

    @pytest.mark.asyncio()
    async def test_benchmark(self):
        """Test performance benchmarking."""
        plugin = MockPlugin()
        tester = PluginPerformanceTester(plugin)
        input_data = {"input": {"text": "benchmark test"}}

        results = await tester.benchmark(input_data, iterations=5, warmup=2)

        assert "mean" in results
        assert "min" in results
        assert "max" in results
        assert "iterations" in results
        assert results["iterations"] == 5
        assert results["mean"] > 0
        assert results["min"] <= results["mean"] <= results["max"]


class TestPluginCompatibilityTester:
    """Test the PluginCompatibilityTester class."""

    @pytest.mark.asyncio()
    async def test_manifest_compatibility(self):
        """Test manifest compatibility checking."""
        tester = PluginCompatibilityTester()

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("name: test-plugin\nversion: 1.0.0")
            manifest_path = Path(f.name)

        try:
            result = await tester.test_manifest_compatibility(MockPlugin, manifest_path)
            assert result is True
        finally:
            manifest_path.unlink()

    @pytest.mark.asyncio()
    async def test_api_compatibility(self):
        """Test API compatibility checking."""
        tester = PluginCompatibilityTester()

        results = await tester.test_api_compatibility(MockPlugin)

        assert results["has_run_method"] is True
        assert results["run_is_async"] is True
        assert results["has_input_model"] is True
        assert results["has_output_model"] is True
        assert results["has_config_model"] is True

    @pytest.mark.asyncio()
    async def test_api_compatibility_incomplete_plugin(self):
        """Test API compatibility with incomplete plugin."""

        class IncompletePlugin:
            """Plugin missing required attributes."""

            pass

        tester = PluginCompatibilityTester()
        results = await tester.test_api_compatibility(IncompletePlugin)

        assert results["has_run_method"] is False
        assert results["has_input_model"] is False
        assert results["has_output_model"] is False
        assert results["has_config_model"] is False


class TestCreatePluginTestSuite:
    """Test the create_plugin_test_suite function."""

    def test_create_test_suite(self):
        """Test creating a test suite for a plugin."""
        TestClass = create_plugin_test_suite(MockPlugin)

        assert issubclass(TestClass, PluginTestCase)
        assert hasattr(TestClass, "test_plugin_initialization")
        assert hasattr(TestClass, "test_plugin_models_defined")
        assert hasattr(TestClass, "test_plugin_run_method")
        assert hasattr(TestClass, "test_plugin_execution")

    @pytest.mark.asyncio()
    async def test_generated_tests_run(self):
        """Test that generated tests can run."""
        TestClass = create_plugin_test_suite(MockPlugin)
        test_instance = TestClass()

        # Create plugin instance directly (not via fixture)
        plugin = MockPlugin()
        assert isinstance(plugin, MockPlugin)

        # Test initialization test
        await test_instance.test_plugin_initialization(plugin)

        # Test models test
        await test_instance.test_plugin_models_defined(plugin)

        # Test run method test
        mock_context = Mock()
        await test_instance.test_plugin_run_method(plugin, mock_context)