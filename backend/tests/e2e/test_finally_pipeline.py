"""E2E tests for finally feature in pipelines."""

import pytest

from src.cli.runner import PipelineRunner
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer


@pytest.fixture()
def container() -> DependencyContainer:
    """Create dependency container."""
    return DependencyContainer()


@pytest.fixture()
def runner(container: DependencyContainer) -> PipelineRunner:
    """Create pipeline runner."""
    return PipelineRunner(container)


class TestFinallyPipelineE2E:
    """E2E tests for finally steps in pipelines."""

    @pytest.mark.asyncio()
    async def test_finally_pipeline_yaml(
        self, runner: PipelineRunner, tmp_path
    ) -> None:
        """Test pipeline with finally steps defined in YAML."""
        pipeline_yaml = """
name: test-finally-pipeline
description: Test pipeline with finally steps
params: []
steps:
  - name: setup
    plugin: test_failure
    config:
      should_fail: false
      message: "Setting up"

  - name: process
    plugin: test_failure
    depends_on: [setup]
    config:
      should_fail: false
      message: "Processing data"

  - name: cleanup
    plugin: test_failure
    depends_on: [setup, process]
    finally: true
    config:
      should_fail: false
      message: "Cleaning up resources"
"""

        # Write pipeline file
        pipeline_file = tmp_path / "test-finally.yaml"
        pipeline_file.write_text(pipeline_yaml)

        # Run pipeline
        context = PipelineContext(task_id="test-task")
        result = await runner.run_pipeline(str(pipeline_file), context, {})

        # All steps should succeed
        assert "setup" in context
        assert "process" in context
        assert "cleanup" in context

    @pytest.mark.asyncio()
    async def test_finally_runs_on_failure(
        self, runner: PipelineRunner, tmp_path
    ) -> None:
        """Test that finally steps run even when normal steps fail."""
        pipeline_yaml = """
name: test-finally-failure
description: Test pipeline with failure and finally steps
params: []
steps:
  - name: setup
    plugin: test_failure
    config:
      should_fail: false
      message: "Setting up"

  - name: process
    plugin: test_failure
    depends_on: [setup]
    fail_on_error: false
    config:
      should_fail: true
      message: "This will fail"

  - name: cleanup
    plugin: test_failure
    depends_on: [setup, process]
    finally: true
    config:
      should_fail: false
      message: "Cleaning up after failure"
"""

        # Write pipeline file
        pipeline_file = tmp_path / "test-finally-failure.yaml"
        pipeline_file.write_text(pipeline_yaml)

        # Run pipeline
        context = PipelineContext(task_id="test-task")
        result = await runner.run_pipeline(str(pipeline_file), context, {})

        # Setup and cleanup should succeed, process should fail
        assert "setup" in context
        assert "process" not in context  # Failed steps don't set output
        assert "cleanup" in context  # Finally step should still run

    @pytest.mark.asyncio()
    async def test_critical_failure_with_finally(
        self, runner: PipelineRunner, tmp_path
    ) -> None:
        """Test that finally steps run even after critical failures."""
        pipeline_yaml = """
name: test-critical-failure
description: Test pipeline with critical failure and finally steps
params: []
steps:
  - name: setup
    plugin: test_failure
    config:
      should_fail: false
      message: "Setting up"

  - name: critical_process
    plugin: test_failure
    depends_on: [setup]
    fail_on_error: true
    config:
      should_fail: true
      message: "Critical failure"

  - name: cleanup
    plugin: test_failure
    depends_on: [setup, critical_process]
    finally: true
    config:
      should_fail: false
      message: "Cleaning up after critical failure"

  - name: final_report
    plugin: test_failure
    depends_on: [cleanup]
    finally: true
    config:
      should_fail: false
      message: "Final report"
"""

        # Write pipeline file
        pipeline_file = tmp_path / "test-critical-failure.yaml"
        pipeline_file.write_text(pipeline_yaml)

        # Run pipeline - should raise exception but finally steps should run
        context = PipelineContext(task_id="test-task")

        from src.core.dag_executor import PipelineExecutionError
        with pytest.raises(PipelineExecutionError):
            await runner.run_pipeline(str(pipeline_file), context, {})

        # Check that finally steps ran
        assert "setup" in context
        assert "critical_process" not in context  # Failed
        assert "cleanup" in context  # Finally step ran
        assert "final_report" in context  # Second finally step ran

    @pytest.mark.asyncio()
    async def test_complex_finally_dependencies(
        self, runner: PipelineRunner, tmp_path
    ) -> None:
        """Test complex dependency chains with finally steps."""
        pipeline_yaml = """
name: test-complex-finally
description: Test pipeline with complex finally dependencies
params: []
steps:
  - name: init
    plugin: test_failure
    config:
      should_fail: false
      message: "Initialize"

  - name: fetch_data
    plugin: test_failure
    depends_on: [init]
    config:
      should_fail: false
      message: "Fetching data"

  - name: process_a
    plugin: test_failure
    depends_on: [fetch_data]
    config:
      should_fail: false
      message: "Process A"

  - name: process_b
    plugin: test_failure
    depends_on: [fetch_data]
    fail_on_error: false
    config:
      should_fail: true
      message: "Process B fails"

  - name: aggregate
    plugin: test_failure
    depends_on: [process_a, process_b]
    config:
      should_fail: false
      message: "Aggregate results"

  - name: cleanup_data
    plugin: test_failure
    depends_on: [fetch_data]
    finally: true
    config:
      should_fail: false
      message: "Clean up data"

  - name: cleanup_processes
    plugin: test_failure
    depends_on: [process_a, process_b]
    finally: true
    config:
      should_fail: false
      message: "Clean up processes"

  - name: final_cleanup
    plugin: test_failure
    depends_on: [cleanup_data, cleanup_processes]
    finally: true
    config:
      should_fail: false
      message: "Final cleanup"
"""

        # Write pipeline file
        pipeline_file = tmp_path / "test-complex-finally.yaml"
        pipeline_file.write_text(pipeline_yaml)

        # Run pipeline
        context = PipelineContext(task_id="test-task")
        result = await runner.run_pipeline(str(pipeline_file), context, {})

        # Check execution
        assert "init" in context
        assert "fetch_data" in context
        assert "process_a" in context
        assert "process_b" not in context  # Failed
        assert "aggregate" not in context  # Skipped due to process_b failure
        assert "cleanup_data" in context  # Finally step ran
        assert (
            "cleanup_processes" in context
        )  # Finally step ran (waits for terminal state)
        assert "final_cleanup" in context  # Finally step ran
