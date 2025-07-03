"""Refactored E2E tests for pipeline execution using new test fixtures.

Demonstrates simplified E2E testing with builders and mock factories.
"""

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from tests.async_helpers import async_test
from tests.fixtures import PipelineBuilder, StepBuilder


class E2ETestHelper:
    """Helper class for E2E testing with improved abstractions."""

    def __init__(self, artifacts_dir: Path):
        """Initialize E2E test helper."""
        self.artifacts_dir = artifacts_dir
        self.command_runner = CommandRunner()

    async def run_pipeline(
        self,
        pipeline_name: str,
        params: Dict[str, Any],
        expected_artifacts: List[str],
        timeout: float = 30.0,
    ) -> str:
        """Run pipeline and verify artifacts - async version."""
        # Run pipeline command
        result = await self.command_runner.run_praxis_async(
            ["pipeline", "run", pipeline_name, "--verbose", "--no-interactive"]
            + [f"--param={k}={v}" for k, v in params.items()],
            timeout=timeout,
        )

        # Extract task ID
        task_id = self.extract_task_id(result.stdout)

        # Verify success
        assert result.exit_code == 0, f"Pipeline failed: {result.stderr}"
        assert self.is_task_successful(task_id), f"Task {task_id} did not complete"

        # Check artifacts
        for artifact in expected_artifacts:
            assert self.check_artifact_exists(
                task_id, artifact
            ), f"Artifact {artifact} not found"

        return task_id

    def extract_task_id(self, output: str) -> str:
        """Extract task ID from command output."""
        import re

        match = re.search(r"Task ID: ([a-f0-9-]+)", output)
        if not match:
            raise ValueError("Could not find task ID in output")
        return match.group(1)

    def is_task_successful(self, task_id: str) -> bool:
        """Check if task completed successfully."""
        history = self.load_task_history()

        # Check both full and partial IDs
        for full_id, task in history.get("tasks", {}).items():
            if full_id == task_id or full_id.startswith(task_id):
                return task["status"] == "completed"
        return False

    def check_artifact_exists(self, task_id: str, artifact_name: str) -> bool:
        """Check if artifact exists."""
        history = self.load_task_history()

        # Find task
        found_task = None
        for full_id, task in history.get("tasks", {}).items():
            if full_id == task_id or full_id.startswith(task_id):
                found_task = task
                break

        if not found_task:
            return False

        # Check artifact
        artifacts = found_task.get("artifacts", {})
        if artifact_name not in artifacts:
            return False

        # Verify file exists
        rel_path = artifacts[artifact_name].get("path", "")
        if not rel_path:
            return False

        artifact_path = self.artifacts_dir / found_task["task_id"] / rel_path
        return artifact_path.exists()

    def load_task_history(self) -> Dict[str, Any]:
        """Load task history JSON."""
        history_file = self.artifacts_dir / "task_history.json"
        if not history_file.exists():
            return {"tasks": {}}

        with history_file.open() as f:
            return json.load(f)


class CommandRunner:
    """Simplified command runner for E2E tests."""

    @staticmethod
    async def run_praxis_async(
        args: List[str], timeout: float = 30.0
    ) -> "CommandResult":
        """Run praxis command asynchronously."""
        import asyncio

        command = ["pdm", "run", "praxis"] + args

        proc = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return CommandResult(
                exit_code=proc.returncode or 0,
                stdout=stdout.decode() if stdout else "",
                stderr=stderr.decode() if stderr else "",
            )
        except asyncio.TimeoutError as e:
            proc.kill()
            await proc.communicate()
            raise TimeoutError(f"Command timed out after {timeout} seconds") from e


class CommandResult:
    """Result from running a command."""

    def __init__(self, exit_code: int, stdout: str, stderr: str):
        """Initialize command result."""
        self.exit_code = exit_code
        self.stdout = stdout
        self.stderr = stderr


@pytest.mark.e2e()
class TestPipelineExecutionRefactored:
    """Refactored E2E tests demonstrating simplified patterns."""

    @pytest.fixture()
    def e2e_helper(self, tmp_path):
        """Create E2E test helper."""
        artifacts_dir = tmp_path / "artifacts"
        artifacts_dir.mkdir(exist_ok=True)

        # Mock task history for testing
        history = {
            "tasks": {},
            "version": "1.0",
        }
        (artifacts_dir / "task_history.json").write_text(json.dumps(history))

        return E2ETestHelper(artifacts_dir)

    @pytest.fixture()
    def test_files(self, tmp_path):
        """Create test files for pipelines."""
        files = {}

        # Create test text file
        files["input.txt"] = tmp_path / "input.txt"
        files["input.txt"].write_text("Hello, World!")

        # Create test JSON file
        files["config.json"] = tmp_path / "config.json"
        files["config.json"].write_text('{"key": "value", "count": 42}')

        # Create test CSV file
        files["data.csv"] = tmp_path / "data.csv"
        files["data.csv"].write_text("name,age\nAlice,30\nBob,25")

        return files

    @async_test(timeout=60.0)
    async def test_simple_pipeline_execution(self, e2e_helper, test_files):
        """Test simple pipeline execution - refactored."""
        # Run pipeline with parameters
        task_id = await e2e_helper.run_pipeline(
            pipeline_name="simple_example",
            params={
                "input_file": str(test_files["input.txt"]),
                "output_prefix": "test",
            },
            expected_artifacts=["processed_output", "summary"],
        )

        # Additional verification if needed
        assert task_id is not None
        assert len(task_id) > 8  # Valid UUID format

    @async_test(timeout=60.0)
    async def test_data_processing_pipeline(self, e2e_helper, test_files):
        """Test data processing pipeline - refactored."""
        task_id = await e2e_helper.run_pipeline(
            pipeline_name="data_processor",
            params={
                "data_file": str(test_files["data.csv"]),
                "config_file": str(test_files["config.json"]),
                "mode": "analysis",
            },
            expected_artifacts=["analysis_report", "processed_data", "metrics"],
        )

        # Verify specific artifact content
        artifacts_dir = e2e_helper.artifacts_dir / task_id
        report_path = artifacts_dir / "analysis_report.json"

        assert report_path.exists()
        report = json.loads(report_path.read_text())
        assert "summary" in report
        assert "metrics" in report

    @async_test(timeout=90.0)
    async def test_pipeline_with_retries(self, e2e_helper, test_files):
        """Test pipeline with retry logic - refactored."""
        # Create pipeline configuration that includes retries
        pipeline_config = (
            PipelineBuilder("retry_pipeline", "Pipeline with Retries")
            .with_steps(
                StepBuilder("fetch", "http_fetcher")
                .with_retry(3)
                .with_timeout(10)
                .build(),
                StepBuilder("process", "processor").with_dependencies("fetch").build(),
            )
            .build()
        )

        # Run with retry parameters
        task_id = await e2e_helper.run_pipeline(
            pipeline_name="retry_example",
            params={
                "url": "https://example.com/api/data",
                "retry_count": "3",
                "timeout": "10",
            },
            expected_artifacts=["fetched_data", "processed_result"],
        )

        assert task_id is not None

    @async_test(timeout=60.0)
    async def test_conditional_pipeline_execution(self, e2e_helper, test_files):
        """Test conditional pipeline execution - refactored."""
        # Test with condition met
        task_id_met = await e2e_helper.run_pipeline(
            pipeline_name="conditional_example",
            params={
                "input_file": str(test_files["input.txt"]),
                "condition_value": "true",
            },
            expected_artifacts=["main_output", "conditional_output"],
        )

        # Test with condition not met
        task_id_not_met = await e2e_helper.run_pipeline(
            pipeline_name="conditional_example",
            params={
                "input_file": str(test_files["input.txt"]),
                "condition_value": "false",
            },
            expected_artifacts=["main_output"],  # No conditional output
        )

        # Verify conditional artifact only exists when condition met
        assert e2e_helper.check_artifact_exists(task_id_met, "conditional_output")
        assert not e2e_helper.check_artifact_exists(
            task_id_not_met, "conditional_output"
        )


class TestPipelineErrorHandling:
    """Test error handling scenarios with simplified setup."""

    @pytest.fixture()
    def e2e_helper(self, tmp_path):
        """Create E2E helper with error injection capabilities."""
        return E2ETestHelper(tmp_path / "artifacts")

    @async_test(timeout=30.0)
    async def test_pipeline_with_missing_parameter(self, e2e_helper):
        """Test pipeline behavior with missing required parameter."""
        with pytest.raises(AssertionError, match="Pipeline failed"):
            await e2e_helper.run_pipeline(
                pipeline_name="parameter_required",
                params={},  # Missing required parameter
                expected_artifacts=[],
            )

    @async_test(timeout=30.0)
    async def test_pipeline_with_invalid_file(self, e2e_helper):
        """Test pipeline behavior with invalid file path."""
        with pytest.raises(AssertionError, match="Pipeline failed"):
            await e2e_helper.run_pipeline(
                pipeline_name="file_processor",
                params={
                    "input_file": "/nonexistent/file.txt",
                },
                expected_artifacts=[],
            )


# Benefits of refactored E2E tests:
# 1. Async execution prevents blocking on long-running pipelines
# 2. Helper classes encapsulate common E2E operations
# 3. Fixtures provide consistent test data setup
# 4. Clear separation between test logic and infrastructure
# 5. Better error messages and debugging support
