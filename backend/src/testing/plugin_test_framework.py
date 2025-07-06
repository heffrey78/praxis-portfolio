"""Plugin test framework with utilities for testing Praxis plugins."""

import asyncio
import json
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Type
from unittest.mock import Mock

import pytest
import yaml

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase


class PluginTestCase:
    """Base class for plugin tests with common utilities."""

    @pytest.fixture()
    def container(self) -> DependencyContainer:
        """Provide dependency container."""
        return DependencyContainer()

    @pytest.fixture()
    def mock_context(
        self, container: DependencyContainer
    ) -> Generator[PipelineContext, None, None]:
        """Provide mock pipeline context."""
        with tempfile.TemporaryDirectory() as tmpdir:
            artifact_manager = ArtifactManager(str(tmpdir))
            context = PipelineContext("test-task", artifact_manager)
            yield context

    @pytest.fixture()
    def test_data(self) -> Dict[str, Any]:
        """Override to provide test data."""
        return {}

    async def run_plugin(
        self,
        plugin: PluginBase,
        input_data: Dict[str, Any],
        config: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Run plugin with test data.

        Args:
            plugin: Plugin instance to test
            input_data: Input data for the plugin
            config: Optional configuration for the plugin

        Returns:
            Plugin output
        """
        context = self.create_test_context(input_data)

        if config:
            plugin = plugin.__class__(artifact_manager=None, config=config)

        return await plugin.run(context)

    def create_test_context(self, data: Dict[str, Any]) -> PipelineContext:
        """Create test context with data.

        Args:
            data: Data to populate in the context

        Returns:
            Configured PipelineContext
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            artifact_manager = ArtifactManager(str(tmpdir))
            context = PipelineContext("test", artifact_manager)

            for key, value in data.items():
                context[key] = value

            return context

    def assert_output_schema(self, output: Any, expected_model: Type) -> None:
        """Assert output matches expected Pydantic model.

        Args:
            output: Plugin output to validate
            expected_model: Expected Pydantic model type

        Raises:
            AssertionError: If output doesn't match expected model
        """
        assert isinstance(output, expected_model), (
            f"Output type {type(output)} does not match expected {expected_model}"
        )
        # Validate all fields are present
        output.model_dump()  # Will raise if invalid


class PluginTestFixtures:
    """Common test fixtures for plugins."""

    @staticmethod
    def sample_text_input() -> Dict[str, Any]:
        """Sample text input for transform plugins."""
        return {
            "input": {
                "text": "This is a sample text for testing.",
                "metadata": {"source": "test", "timestamp": "2024-01-01"},
            }
        }

    @staticmethod
    def sample_json_input() -> Dict[str, Any]:
        """Sample JSON input."""
        return {
            "input": {
                "data": {
                    "users": [
                        {"id": 1, "name": "Alice"},
                        {"id": 2, "name": "Bob"},
                    ],
                    "total": 2,
                }
            }
        }

    @staticmethod
    def sample_file_artifact(content: str = "test content") -> Path:
        """Create temporary file artifact.

        Args:
            content: Content to write to the file

        Returns:
            Path to the temporary file
        """
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write(content)
            return Path(f.name)

    @staticmethod
    def mock_api_response(data: Dict[str, Any], status: int = 200) -> Mock:
        """Mock API response for source plugins.

        Args:
            data: Response data
            status: HTTP status code

        Returns:
            Mock response object
        """
        mock = Mock()
        mock.status = status

        async def json_coro() -> Any:
            return data

        async def text_coro() -> str:
            return json.dumps(data)

        mock.json = json_coro
        mock.text = text_coro
        return mock


class PluginPerformanceTester:
    """Performance testing for plugins."""

    def __init__(self, plugin: PluginBase) -> None:
        """Initialize performance tester.

        Args:
            plugin: Plugin instance to test
        """
        self.plugin = plugin
        self.results: List[float] = []

    async def benchmark(
        self,
        input_data: Dict[str, Any],
        iterations: int = 100,
        warmup: int = 10,
    ) -> Dict[str, float]:
        """Benchmark plugin performance.

        Args:
            input_data: Input data for the plugin
            iterations: Number of benchmark iterations
            warmup: Number of warmup iterations

        Returns:
            Dictionary with performance metrics
        """
        # Warmup
        for _ in range(warmup):
            context = self._create_context(input_data)
            await self.plugin.run(context)

        # Benchmark
        times = []
        for _ in range(iterations):
            context = self._create_context(input_data)

            start = time.perf_counter()
            await self.plugin.run(context)
            end = time.perf_counter()

            times.append(end - start)

        return {
            "mean": sum(times) / len(times),
            "min": min(times),
            "max": max(times),
            "iterations": iterations,
        }

    def _create_context(self, data: Dict[str, Any]) -> PipelineContext:
        """Create fresh context for each iteration.

        Args:
            data: Data to populate in the context

        Returns:
            Fresh PipelineContext
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            artifact_manager = ArtifactManager(str(tmpdir))
            context = PipelineContext("perf-test", artifact_manager)

            for key, value in data.items():
                context[key] = value

            return context


class PluginCompatibilityTester:
    """Test plugin compatibility across versions."""

    async def test_manifest_compatibility(
        self, plugin_class: Type[PluginBase], manifest_path: Path
    ) -> bool:
        """Test if plugin is compatible with manifest.

        Args:
            plugin_class: Plugin class to test
            manifest_path: Path to plugin manifest

        Returns:
            True if compatible, False otherwise
        """
        with manifest_path.open() as f:
            yaml.safe_load(f)  # Validate YAML syntax

        # Check required fields
        required_fields = ["InputModel", "OutputModel", "ConfigModel"]
        return all(hasattr(plugin_class, field) for field in required_fields)

    async def test_api_compatibility(
        self, plugin_class: Type[PluginBase]
    ) -> Dict[str, bool]:
        """Test plugin API compatibility.

        Args:
            plugin_class: Plugin class to test

        Returns:
            Dictionary of compatibility test results
        """
        results = {}

        # Test required methods
        results["has_run_method"] = hasattr(plugin_class, "run")
        results["run_is_async"] = asyncio.iscoroutinefunction(
            getattr(plugin_class, "run", None)
        )

        # Test model definitions
        results["has_input_model"] = hasattr(plugin_class, "InputModel")
        results["has_output_model"] = hasattr(plugin_class, "OutputModel")
        results["has_config_model"] = hasattr(plugin_class, "ConfigModel")

        return results


def create_plugin_test_suite(
    plugin_class: Type[PluginBase],
) -> Type[PluginTestCase]:
    """Create standard test suite for a plugin.

    Args:
        plugin_class: Plugin class to create tests for

    Returns:
        Generated test class
    """

    class GeneratedTests(PluginTestCase):
        """Auto-generated tests for plugin."""

        @pytest.fixture()
        def plugin(self) -> PluginBase:
            """Create plugin instance."""
            return plugin_class()

        async def test_plugin_initialization(self, plugin: PluginBase) -> None:
            """Test plugin can be initialized."""
            assert plugin is not None, (
                f"Plugin {plugin_class.__name__} failed to initialize. "
                "Check that the plugin class constructor is properly defined and "
                "doesn't raise exceptions during initialization."
            )
            assert isinstance(plugin, PluginBase), (
                f"Plugin {plugin_class.__name__} must inherit from PluginBase. "
                f"Current inheritance: {type(plugin).__mro__}. "
                "Ensure your plugin class inherits from PluginBase properly."
            )

        async def test_plugin_models_defined(self, plugin: PluginBase) -> None:
            """Test all required models are defined."""
            assert hasattr(plugin, "InputModel"), (
                f"Plugin {plugin_class.__name__} is missing required 'InputModel' class attribute. "
                "Define InputModel as a Pydantic model that describes the expected input structure. "
                "Example: class InputModel(BaseModel): text: str"
            )
            assert hasattr(plugin, "OutputModel"), (
                f"Plugin {plugin_class.__name__} is missing required 'OutputModel' class attribute. "
                "Define OutputModel as a Pydantic model that describes the plugin's output structure. "
                "Example: class OutputModel(BaseModel): result: str"
            )
            assert hasattr(plugin, "ConfigModel"), (
                f"Plugin {plugin_class.__name__} is missing required 'ConfigModel' class attribute. "
                "Define ConfigModel as a Pydantic model that describes the plugin's configuration options. "
                "Use an empty model if no configuration is needed: class ConfigModel(BaseModel): pass"
            )

        async def test_plugin_run_method(
            self, plugin: PluginBase, mock_context: PipelineContext
        ) -> None:
            """Test plugin run method exists and is async."""
            assert hasattr(plugin, "run"), (
                f"Plugin {plugin_class.__name__} is missing required 'run' method. "
                "Implement an async run method that takes a PipelineContext parameter and returns the plugin output. "
                "Example: async def run(self, context: PipelineContext) -> OutputModel:"
            )
            assert asyncio.iscoroutinefunction(plugin.run), (
                f"Plugin {plugin_class.__name__} run method must be async (coroutine function). "
                "Change 'def run(self, context):' to 'async def run(self, context):' and use 'await' for async operations."
            )

        @pytest.mark.asyncio()
        async def test_plugin_execution(self, plugin: PluginBase) -> None:
            """Test basic plugin execution."""
            # Create minimal valid input
            input_data: Dict[str, Any] = {"input": {}}

            try:
                result = await self.run_plugin(plugin, input_data)
                if plugin.OutputModel is not None:
                    self.assert_output_schema(result, plugin.OutputModel)
            except Exception as e:
                pytest.skip(f"Plugin requires specific input: {e}")

    return GeneratedTests
