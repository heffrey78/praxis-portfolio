"""Tests for the plugin test runner."""

import json
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from src.testing.plugin_test_runner import PluginTestGenerator, PluginTestRunner


class TestPluginTestRunner:
    """Test the PluginTestRunner class."""

    def test_initialization(self):
        """Test test runner initialization."""
        plugin_path = Path("/test/plugin")
        runner = PluginTestRunner(plugin_path)

        assert runner.plugin_path == plugin_path
        assert runner.test_path == plugin_path / "tests"

    @patch("subprocess.run")
    def test_run_tests_success(self, mock_run):
        """Test running tests successfully."""
        plugin_path = Path("/test/plugin")
        runner = PluginTestRunner(plugin_path)

        # Mock successful test run
        mock_run.return_value = Mock(
            returncode=0, stdout="All tests passed", stderr=""
        )

        results = runner.run_tests(verbose=True, coverage_enabled=False)

        assert results["success"] is True
        assert results["stdout"] == "All tests passed"
        assert results["stderr"] == ""
        assert results["coverage"] is None

        # Verify pytest was called correctly
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        assert "-m" in args
        assert "pytest" in args
        assert "-v" in args
        assert str(plugin_path / "tests") in args

    @patch("subprocess.run")
    def test_run_tests_failure(self, mock_run):
        """Test handling test failures."""
        plugin_path = Path("/test/plugin")
        runner = PluginTestRunner(plugin_path)

        # Mock failed test run
        mock_run.return_value = Mock(
            returncode=1, stdout="", stderr="Test failed"
        )

        results = runner.run_tests(verbose=False, coverage_enabled=False)

        assert results["success"] is False
        assert results["stderr"] == "Test failed"

    @patch("subprocess.run")
    @patch("json.load")
    @patch("pathlib.Path.open")
    def test_run_tests_with_coverage(self, mock_open, mock_json_load, mock_run):
        """Test running tests with coverage."""
        plugin_path = Path("/test/plugin")
        runner = PluginTestRunner(plugin_path)

        # Mock successful test run
        mock_run.return_value = Mock(
            returncode=0, stdout="Tests passed", stderr=""
        )

        # Mock coverage.json
        coverage_data = {
            "totals": {
                "percent_covered": 85.5,
                "num_statements": 100,
                "missing_lines": 15,
            }
        }
        mock_json_load.return_value = coverage_data

        results = runner.run_tests(coverage_enabled=True)

        assert results["success"] is True
        assert results["coverage"] is not None
        assert results["coverage"]["percent"] == 85.5
        assert results["coverage"]["lines"] == 100
        assert results["coverage"]["missing"] == 15

        # Verify coverage args were added
        args = mock_run.call_args[0][0]
        assert "--cov" in args
        assert "--cov-report" in args

    def test_parse_coverage_missing_file(self):
        """Test parsing coverage when file is missing."""
        plugin_path = Path("/test/plugin")
        runner = PluginTestRunner(plugin_path)

        with patch("builtins.open", side_effect=FileNotFoundError):
            coverage = runner._parse_coverage()

        assert coverage is None

    def test_parse_coverage_invalid_json(self):
        """Test parsing coverage with invalid JSON."""
        plugin_path = Path("/test/plugin")
        runner = PluginTestRunner(plugin_path)

        with patch("builtins.open", create=True) as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = (
                "invalid json"
            )
            coverage = runner._parse_coverage()

        assert coverage is None


class TestPluginTestGenerator:
    """Test the PluginTestGenerator class."""

    def test_generate_test_file(self):
        """Test generating test file content."""
        content = PluginTestGenerator.generate_test_file(
            "my-plugin", "MyPlugin"
        )

        assert "Tests for my-plugin plugin" in content
        assert "class TestMyPlugin(PluginTestCase):" in content
        assert "from ..plugin import MyPlugin" in content
        assert "return MyPlugin()" in content
        assert "@pytest.mark.asyncio()" in content
        assert "test_basic_execution" in content
        assert "test_error_handling" in content
        assert "test_configuration" in content
        assert "test_performance" in content

    def test_generate_conftest_file(self):
        """Test generating conftest.py content."""
        content = PluginTestGenerator.generate_conftest_file()

        assert "import asyncio" in content
        assert "import pytest" in content
        assert "def event_loop():" in content
        assert "def pytest_configure(config):" in content
        assert "benchmark: mark test as a performance benchmark" in content