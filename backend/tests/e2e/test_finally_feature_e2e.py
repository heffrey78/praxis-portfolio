"""End-to-end tests for the finally feature in pipelines."""

import tempfile

import pytest

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.dag_executor import DAGExecutor, PipelineExecutionError
from src.core.dependency_container import DependencyContainer
from src.core.step_config import StepConfig
from src.core.step_registry import StepRegistry
from src.services.task_service import TaskManager
from src.testing.plugin_test_utils import create_test_plugin


@pytest.fixture()
def temp_dir():
    """Create a temporary directory for artifacts."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture()
def container(temp_dir):
    """Create a test dependency container."""
    artifact_manager = ArtifactManager(temp_dir)
    task_manager = TaskManager(storage_path=temp_dir)
    step_registry = StepRegistry()

    container = DependencyContainer(
        artifact_manager=artifact_manager,
        task_manager=task_manager,
        step_registry=step_registry,
    )

    # Register test plugins
    from src.plugins.utility.test_failure import TestFailurePlugin

    step_registry.register("test_failure", TestFailurePlugin)

    # Register a simple success plugin
    success_plugin = create_test_plugin(
        name="test_success",
        outputs=["result"],
        run_func=lambda ctx: ctx.set("result", "success"),
    )
    step_registry.register("test_success", success_plugin)

    # Register a cleanup plugin that tracks execution
    class CleanupPlugin:
        NAME = "cleanup"
        VERSION = "1.0.0"
        DESCRIPTION = "Cleanup plugin for testing"

        def __init__(self, artifact_manager=None, config=None, provider_manager=None):
            self.config = config or {}

        async def run(self, context: PipelineContext) -> None:
            # Track that cleanup ran
            cleanup_log = context.get("cleanup_log", [])
            cleanup_log.append(self.config.get("name", "unnamed"))
            context["cleanup_log"] = cleanup_log

    step_registry.register("cleanup", CleanupPlugin)

    return container


class TestFinallyFeatureE2E:
    """End-to-end tests for finally feature."""

    @pytest.mark.asyncio()
    async def test_finally_steps_run_after_success(self, container):
        """Test that finally steps run after successful execution."""
        steps = [
            StepConfig(name="step1", plugin="test_success"),
            StepConfig(name="step2", plugin="test_success", depends_on=["step1"]),
            StepConfig(
                name="cleanup",
                plugin="cleanup",
                depends_on=["step1"],
                is_finally=True,
                config={"name": "cleanup1"},
            ),
        ]

        context = PipelineContext(
            task_id="test-task", artifact_manager=container.artifact_manager
        )
        executor = DAGExecutor(container)

        await executor.executeDAG(context, steps)

        # Check that cleanup ran
        assert "cleanup_log" in context
        assert "cleanup1" in context["cleanup_log"]

    @pytest.mark.asyncio()
    async def test_finally_steps_run_after_failure(self, container):
        """Test that finally steps run even after failures."""
        steps = [
            StepConfig(name="step1", plugin="test_success"),
            StepConfig(
                name="step2",
                plugin="test_failure",
                depends_on=["step1"],
                config={"should_fail": True},
                fail_on_error=False,
            ),
            StepConfig(
                name="cleanup",
                plugin="cleanup",
                depends_on=["step1"],
                is_finally=True,
                config={"name": "cleanup_after_fail"},
            ),
        ]

        context = PipelineContext(
            task_id="test-task", artifact_manager=container.artifact_manager
        )
        executor = DAGExecutor(container)

        await executor.executeDAG(context, steps)

        # Check that cleanup ran despite failure
        assert "cleanup_log" in context
        assert "cleanup_after_fail" in context["cleanup_log"]

    @pytest.mark.asyncio()
    async def test_multiple_finally_steps(self, container):
        """Test multiple finally steps execute in correct order."""
        steps = [
            StepConfig(name="main", plugin="test_success"),
            StepConfig(
                name="cleanup1",
                plugin="cleanup",
                depends_on=["main"],
                is_finally=True,
                config={"name": "first"},
            ),
            StepConfig(
                name="cleanup2",
                plugin="cleanup",
                depends_on=["main"],
                is_finally=True,
                config={"name": "second"},
            ),
            StepConfig(
                name="final_cleanup",
                plugin="cleanup",
                depends_on=["cleanup1", "cleanup2"],
                is_finally=True,
                config={"name": "final"},
            ),
        ]

        context = PipelineContext(
            task_id="test-task", artifact_manager=container.artifact_manager
        )
        executor = DAGExecutor(container)

        await executor.executeDAG(context, steps)

        # Check all cleanups ran
        cleanup_log = context.get("cleanup_log", [])
        assert len(cleanup_log) == 3
        assert "first" in cleanup_log
        assert "second" in cleanup_log
        assert "final" in cleanup_log
        # Final should be last (after first and second)
        assert cleanup_log.index("final") > cleanup_log.index("first")
        assert cleanup_log.index("final") > cleanup_log.index("second")

    @pytest.mark.asyncio()
    async def test_critical_failure_still_runs_finally(self, container):
        """Test that finally steps run even after critical failures."""
        steps = [
            StepConfig(
                name="critical",
                plugin="test_failure",
                config={"should_fail": True},
                fail_on_error=True,
            ),
            StepConfig(
                name="cleanup",
                plugin="cleanup",
                is_finally=True,
                config={"name": "after_critical"},
            ),
        ]

        context = PipelineContext(
            task_id="test-task", artifact_manager=container.artifact_manager
        )
        executor = DAGExecutor(container)

        # Expect PipelineExecutionError due to critical failure
        with pytest.raises(PipelineExecutionError) as exc_info:
            await executor.executeDAG(context, steps)

        # Check that the error has normal phase error
        assert exc_info.value.has_normal_error()

        # But cleanup should still have run
        assert "cleanup_log" in context
        assert "after_critical" in context["cleanup_log"]

    @pytest.mark.asyncio()
    async def test_finally_step_failure_does_not_fail_pipeline(self, container):
        """Test that failures in finally steps don't fail the pipeline."""
        steps = [
            StepConfig(name="main", plugin="test_success"),
            StepConfig(
                name="cleanup",
                plugin="test_failure",
                depends_on=["main"],
                is_finally=True,
                config={"should_fail": True},
            ),
        ]

        context = PipelineContext(
            task_id="test-task", artifact_manager=container.artifact_manager
        )
        executor = DAGExecutor(container)

        # Should not raise - finally failures are logged but don't fail pipeline
        await executor.executeDAG(context, steps)

        # Main step should have succeeded
        assert "result" in context

    @pytest.mark.asyncio()
    async def test_finally_with_conditional_dependencies(self, container):
        """Test finally steps with conditional dependencies."""

        # Create a condition plugin
        class ConditionPlugin:
            NAME = "condition"
            VERSION = "1.0.0"
            DESCRIPTION = "Condition plugin"

            def __init__(
                self, artifact_manager=None, config=None, provider_manager=None
            ):
                self.config = config or {}

            async def run(self, context: PipelineContext) -> bool:
                return self.config.get("result", True)

        container.step_registry.register("condition", ConditionPlugin)

        steps = [
            StepConfig(name="check", plugin="condition", config={"result": True}),
            StepConfig(
                name="cleanup_on_true",
                plugin="cleanup",
                depends_on=["check.true"],
                is_finally=True,
                config={"name": "true_cleanup"},
            ),
            StepConfig(
                name="cleanup_on_false",
                plugin="cleanup",
                depends_on=["check.false"],
                is_finally=True,
                config={"name": "false_cleanup"},
            ),
        ]

        context = PipelineContext(
            task_id="test-task", artifact_manager=container.artifact_manager
        )
        executor = DAGExecutor(container)

        await executor.executeDAG(context, steps)

        # Only true cleanup should have run
        cleanup_log = context.get("cleanup_log", [])
        assert "true_cleanup" in cleanup_log
        assert "false_cleanup" not in cleanup_log
