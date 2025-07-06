"""Test runner for plugin tests with coverage support."""

import json
import subprocess  # nosec B404 - Required for running pytest
import sys
from pathlib import Path
from typing import Any, Dict, Optional


class PluginTestRunner:
    """Run tests for plugins with coverage."""

    def __init__(self, plugin_path: Path) -> None:
        """Initialize test runner.

        Args:
            plugin_path: Path to the plugin directory
        """
        self.plugin_path = plugin_path
        self.test_path = plugin_path / "tests"

    def run_tests(
        self, verbose: bool = False, coverage_enabled: bool = True
    ) -> Dict[str, Any]:
        """Run plugin tests.

        Args:
            verbose: Enable verbose output
            coverage_enabled: Enable coverage reporting

        Returns:
            Dictionary with test results
        """
        args = [sys.executable, "-m", "pytest"]

        if verbose:
            args.append("-v")

        if coverage_enabled:
            args.extend(
                [
                    "--cov",
                    str(self.plugin_path),
                    "--cov-report",
                    "term-missing",
                    "--cov-report",
                    "json",
                ]
            )

        args.append(str(self.test_path))

        result = subprocess.run(  # nosec B603
            # Safe: args are constructed with controlled values:
            # sys.executable (current Python), fixed pytest arguments,
            # and plugin_path/test_path from constructor (not user input)
            args,
            capture_output=True,
            text=True,
            check=False,
        )

        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "coverage": self._parse_coverage() if coverage_enabled else None,
        }

    def _parse_coverage(self) -> Optional[Dict[str, Any]]:
        """Parse coverage results.

        Returns:
            Dictionary with coverage metrics or None if parsing fails
        """
        try:
            with Path("coverage.json").open() as f:
                data = json.load(f)

            return {
                "percent": data["totals"]["percent_covered"],
                "lines": data["totals"]["num_statements"],
                "missing": data["totals"]["missing_lines"],
            }
        except (FileNotFoundError, KeyError, json.JSONDecodeError):
            return None


class PluginTestGenerator:
    """Generate test templates for plugins."""

    @staticmethod
    def generate_test_file(plugin_name: str, plugin_class_name: str) -> str:
        """Generate test file content.

        Args:
            plugin_name: Name of the plugin
            plugin_class_name: Name of the plugin class

        Returns:
            Generated test file content
        """
        return f'''"""
Tests for {plugin_name} plugin.
"""
import pytest
from src.testing.plugin_test_framework import PluginTestCase, PluginTestFixtures
from ..plugin import {plugin_class_name}


class Test{plugin_class_name}(PluginTestCase):
    """Test suite for {plugin_name}."""

    @pytest.fixture()
    def plugin(self):
        """Create plugin instance."""
        return {plugin_class_name}()

    @pytest.fixture()
    def test_data(self):
        """Provide test data."""
        return PluginTestFixtures.sample_text_input()

    @pytest.mark.asyncio()
    async def test_basic_execution(self, plugin, test_data):
        """Test basic plugin execution."""
        result = await self.run_plugin(plugin, test_data)

        # Assert output is valid
        self.assert_output_schema(result, plugin.OutputModel)

        # Add specific assertions here
        assert result is not None, f"Plugin execution failed: expected valid output from {plugin_class_name}, but got None"

    @pytest.mark.asyncio()
    async def test_error_handling(self, plugin):
        """Test plugin error handling."""
        # Test with invalid input
        with pytest.raises(Exception):
            await self.run_plugin(plugin, {{"invalid": "data"}})

    @pytest.mark.asyncio()
    async def test_configuration(self, plugin, test_data):
        """Test plugin configuration."""
        config = {{"example_field": "custom_value"}}

        result = await self.run_plugin(plugin, test_data, config)

        # Verify configuration was applied
        assert plugin.cfg.example_field == "custom_value", f"Plugin configuration not applied: expected 'custom_value' but got '{{plugin.cfg.example_field}}'"

    @pytest.mark.benchmark
    async def test_performance(self, plugin, test_data):
        """Test plugin performance."""
        from src.testing.plugin_test_framework import PluginPerformanceTester

        tester = PluginPerformanceTester(plugin)
        results = await tester.benchmark(test_data, iterations=10)

        # Assert performance requirements
        assert results["mean"] < 0.1, f"Plugin performance test failed: mean execution time {{results['mean']:.3f}}s exceeds 100ms limit (0.1s)"
'''

    @staticmethod
    def generate_conftest_file() -> str:
        """Generate pytest conftest.py file content.

        Returns:
            Generated conftest.py content
        """
        return '''"""
Pytest configuration for plugin tests.
"""
import pytest


# Use pytest-asyncio's event loop fixture instead of creating our own
# This avoids event loop conflicts and follows best practices
pytest_plugins = ("pytest_asyncio",)


def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line(
        "markers", "benchmark: mark test as a performance benchmark"
    )
'''
