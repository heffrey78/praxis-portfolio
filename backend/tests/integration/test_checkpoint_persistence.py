"""Integration tests for checkpoint persistence during pipeline suspend/resume."""

import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException, PluginSuspendedException
from src.core.executor_registry import ExecutorRegistry
from src.core.pipeline_definition import PipelineDefinition
from src.core.step_config import StepConfig
from src.models.checkpoint import PipelineCheckpoint


@pytest.mark.asyncio()
class TestCheckpointPersistence:
    """Test checkpoint persistence without mocking CheckpointManager."""

    @pytest.fixture()
    async def temp_artifacts_dir(self):
        """Create a temporary artifacts directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture()
    async def container(self, temp_artifacts_dir):
        """Create real dependency container with real checkpoint manager."""
        container = DependencyContainer()

        # Override artifact manager to use temp directory
        artifact_manager = container.get_artifact_manager()
        artifact_manager.base_dir = temp_artifacts_dir

        # Ensure checkpoint manager uses the same directory
        checkpoint_manager = container.get_checkpoint_manager()
        checkpoint_manager.artifact_manager = artifact_manager

        return container

    @pytest.fixture()
    def test_pipeline(self):
        """Create test pipeline definition."""
        return PipelineDefinition(
            id="test-checkpoint-pipeline",
            name="Test Checkpoint Pipeline",
            description="Pipeline for testing checkpoint persistence",
            steps=[
                StepConfig(
                    name="step1", plugin="agent", config={"mode": "interactive"}
                ),
                StepConfig(
                    name="step2", plugin="echo", config={}, depends_on=["step1"]
                ),
            ],
            params=[],
        )

    async def test_checkpoint_persistence_during_suspend_resume(
        self, container, test_pipeline, temp_artifacts_dir
    ):
        """Test that checkpoints are persisted and can be loaded during suspend/resume cycle."""

        # Create interactive executor
        executor = InteractivePipelineExecutor(container)

        # Register the test pipeline
        pipeline_registry = container.get_pipeline_registry()
        pipeline_registry.register(test_pipeline)

        # Create orchestrator
        orchestrator = container.get_orchestrator()

        # Create task
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(test_pipeline.id, {})

        # Create context
        context = PipelineContext(
            task_id=task_id,
            artifact_manager=container.get_artifact_manager(),
            type_registry=None,
        )
        context._container = container

        # Mock the agent plugin to suspend
        checkpoint_id = None

        with patch("src.plugins.core.agent.plugin.AgentPlugin.run") as mock_agent_run:
            # Raise PluginSuspendedException to trigger suspension
            async def mock_run(ctx):
                # Create a mock executor for unified executor mode
                mock_executor = MagicMock()
                mock_executor.context = MagicMock(tools=["resume_pipeline"])
                ExecutorRegistry._executors["test-executor"] = mock_executor

                raise PluginSuspendedException(
                    message="Test suspension",
                    suspend_info={
                        "use_unified_executor": True,
                        "executor_id": "test-executor",
                        "session_id": "test-session",
                        "agent_name": "Test Agent",
                    },
                )

            mock_agent_run.side_effect = mock_run

            # Mock CLI to simulate user providing data
            mock_cli = MagicMock()
            mock_cli.start_interactive_session = AsyncMock()
            mock_cli.wait_for_user_input = AsyncMock(return_value="/exit")
            executor.cli_handler = mock_cli

            # Run the pipeline - it should suspend
            try:
                await orchestrator.run_pipeline(test_pipeline.id, context)
                pytest.fail("Pipeline should have suspended")
            except Exception as ex:
                # The suspension might be wrapped in DAGExecutionError
                suspension_ex = None
                if hasattr(ex, "__cause__") and isinstance(
                    ex.__cause__, PipelineSuspendedException
                ):
                    suspension_ex = ex.__cause__
                elif isinstance(ex, PipelineSuspendedException):
                    suspension_ex = ex
                else:
                    # Look deeper in the exception chain
                    current = ex
                    while current:
                        if isinstance(current, PipelineSuspendedException):
                            suspension_ex = current
                            break
                        current = getattr(current, "__cause__", None)

                    if not suspension_ex:
                        raise  # Re-raise if it's not the expected error

                # Extract checkpoint ID from the suspension exception
                assert suspension_ex is not None, "No PipelineSuspendedException found"
                checkpoint_id = suspension_ex.checkpoint_id
                assert (
                    checkpoint_id is not None
                ), "No checkpoint ID in suspension exception"

                # CRITICAL TEST: Try to load the checkpoint WITHOUT mocking
                checkpoint_manager = container.get_checkpoint_manager()

                # First verify the checkpoint file exists
                checkpoint_dir = temp_artifacts_dir / task_id / "checkpoints"
                checkpoint_file = checkpoint_dir / f"{checkpoint_id}.json"

                print(f"\nDEBUG: Looking for checkpoint at: {checkpoint_file}")
                print(f"DEBUG: Checkpoint dir exists: {checkpoint_dir.exists()}")
                if checkpoint_dir.exists():
                    print(
                        f"DEBUG: Files in checkpoint dir: {list(checkpoint_dir.iterdir())}"
                    )

                # THIS IS THE ACTUAL TEST - Load checkpoint without mocking
                loaded_checkpoint = await checkpoint_manager.load_checkpoint(
                    task_id, checkpoint_id
                )

                # If this assertion fails, we've reproduced the user's error
                assert (
                    loaded_checkpoint is not None
                ), f"Checkpoint {checkpoint_id} not found!"
                assert isinstance(loaded_checkpoint, PipelineCheckpoint)
                assert loaded_checkpoint.checkpoint_id == checkpoint_id
                assert loaded_checkpoint.task_id == task_id

                # Clean up
                ExecutorRegistry.remove("test-executor")

    async def test_checkpoint_file_creation(self, container, temp_artifacts_dir):
        """Test that checkpoint files are actually created on disk."""
        import logging

        logging.basicConfig(level=logging.DEBUG)

        checkpoint_manager = container.get_checkpoint_manager()

        task_id = "test-task-123"

        # Create a mock context that uses the artifact manager's directory structure
        task_dir = container.get_artifact_manager().get_task_dir(task_id)

        # Use a regular object instead of MagicMock to avoid accidental attribute creation
        class MockContext:
            def __init__(self):
                self.artifacts_dir = str(task_dir)
                self.task_id = task_id
                self._data = {"test_data": "value"}
                self._loop_iteration_index = None
                self._loop_step_name = None

        mock_context = MockContext()

        # Create checkpoint using the proper method
        try:
            created_checkpoint_id = await checkpoint_manager.create_checkpoint(
                task_id=task_id,
                pipeline_id="test-pipeline",
                dag_state=MagicMock(to_dict=lambda: {"test": "state"}),
                context=mock_context,
                suspended_at_steps=["test_step"],
                suspend_data={"test_step": {"test": "suspend"}},
                suspend_reasons={"test_step": "Test reason"},
            )
        except Exception as e:
            print(f"ERROR creating checkpoint: {e}")
            import traceback

            traceback.print_exc()
            raise

        print(f"\nDEBUG: Created checkpoint ID: {created_checkpoint_id}")

        # Verify files exist in the artifact manager's directory
        checkpoint_dir = task_dir / "checkpoints"
        print(f"DEBUG: Looking for checkpoint dir at: {checkpoint_dir}")
        print(f"DEBUG: Checkpoint dir exists: {checkpoint_dir.exists()}")
        if checkpoint_dir.exists():
            files = list(checkpoint_dir.iterdir())
            print(f"DEBUG: Files in checkpoint dir: {files}")
            for f in files:
                if f.is_file() and f.suffix == ".json":
                    print(f"  - JSON file: {f.name}")

        assert checkpoint_dir.exists()

        # Also check for the auxiliary files
        dag_state_file = checkpoint_dir / f"{created_checkpoint_id}_dag_state.json"
        context_file = checkpoint_dir / f"{created_checkpoint_id}_context.json"
        print(f"DEBUG: DAG state file exists: {dag_state_file.exists()}")
        print(f"DEBUG: Context file exists: {context_file.exists()}")

        checkpoint_file = checkpoint_dir / f"{created_checkpoint_id}.json"
        print(f"DEBUG: Looking for checkpoint file at: {checkpoint_file}")
        print(f"DEBUG: Checkpoint file exists: {checkpoint_file.exists()}")

        assert checkpoint_file.exists()

        # Verify we can load it back
        loaded = await checkpoint_manager.load_checkpoint(
            task_id, created_checkpoint_id
        )
        assert loaded is not None
        assert loaded.checkpoint_id == created_checkpoint_id

    async def test_interactive_pipeline_executor_checkpoint_handling(
        self, container, test_pipeline, temp_artifacts_dir
    ):
        """Test the full interactive pipeline executor flow with real checkpoints."""

        # Register the test pipeline
        pipeline_registry = container.get_pipeline_registry()
        pipeline_registry.register(test_pipeline)

        # Create executor
        executor = InteractivePipelineExecutor(container)

        # Create a task ID for this test
        task_manager = container.get_task_manager()
        task_id = task_manager.create_task(test_pipeline.id, {})

        # Track checkpoint operations
        checkpoint_saves = []
        checkpoint_loads = []

        # Patch the CheckpointManager class methods directly to catch all instances
        from src.core.checkpoint_manager import CheckpointManager

        original_create = CheckpointManager.create_checkpoint
        original_load = CheckpointManager.load_checkpoint

        async def tracked_create(self, *args, **kwargs):
            checkpoint_saves.append((args, kwargs))
            return await original_create(self, *args, **kwargs)

        async def tracked_load(self, *args, **kwargs):
            checkpoint_loads.append((args, kwargs))
            result = await original_load(self, *args, **kwargs)
            return result

        CheckpointManager.create_checkpoint = tracked_create
        CheckpointManager.load_checkpoint = tracked_load

        # Mock agent to suspend then resume
        suspend_count = 0

        with patch("src.plugins.core.agent.plugin.AgentPlugin.run") as mock_agent_run:

            async def mock_run(ctx):
                nonlocal suspend_count
                suspend_count += 1

                if suspend_count == 1:
                    # First call - suspend
                    # Don't provide a checkpoint_id - let the system create it

                    # Create mock executor
                    mock_executor = MagicMock()
                    mock_executor.agent = MagicMock(name="Test Agent")
                    mock_executor.context = MagicMock(tools=["resume_pipeline"])

                    # Mock execute_turn to exit immediately
                    async def mock_execute_turn(user_input):
                        # Create a proper response object with all required attributes
                        response = MagicMock()
                        response.content = "Exiting"
                        response.pipeline_resumed = False
                        response.collected_data = {"test": "data"}
                        return response

                    mock_executor.execute_turn = mock_execute_turn
                    mock_executor.get_collected_data = lambda: {"test": "data"}
                    mock_executor.get_conversation_history = list

                    ExecutorRegistry._executors["test-executor"] = mock_executor

                    # Raise PluginSuspendedException to trigger checkpoint creation
                    raise PluginSuspendedException(
                        message="Test suspension",
                        suspend_info={
                            "use_unified_executor": True,
                            "executor_id": "test-executor",
                            "session_id": "test-session",
                            "agent_name": "Test Agent",
                        },
                    )
                # Second call - after resume, just return success
                return {"status": "completed"}

            mock_agent_run.side_effect = mock_run

            # Mock CLI handler - patch both methods to avoid hanging
            with patch.object(
                executor.cli_handler, "wait_for_user_input", new_callable=AsyncMock
            ) as mock_wait:
                mock_wait.return_value = "/exit"
                with patch.object(
                    executor.cli_handler,
                    "start_interactive_session",
                    new_callable=AsyncMock,
                ):
                    # Mock echo plugin
                    with patch(
                        "src.plugins.core.echo.plugin.EchoPlugin.run"
                    ) as mock_echo:
                        mock_echo.return_value = {"message": "Processed"}

                        # Execute pipeline
                        success, message = await executor.execute(
                            pipeline=test_pipeline, params={}, quiet=False, verbose=True
                        )

                        # Verify checkpoint was saved
                        assert len(checkpoint_saves) > 0, "No checkpoints were saved"

                        # Verify checkpoint was loaded
                        assert len(checkpoint_loads) > 0, "No checkpoints were loaded"

                        # The key assertion - checkpoint loads should have succeeded
                        # Filter out calls that have the expected arguments (some may use kwargs)
                        valid_loads = [
                            (args, kwargs)
                            for args, kwargs in checkpoint_loads
                            if len(args) >= 2
                            or ("task_id" in kwargs and "checkpoint_id" in kwargs)
                        ]
                        assert (
                            len(valid_loads) > 0
                        ), "At least one checkpoint load should have proper arguments"

                        # Verify the checkpoint was actually created and loaded
                        if checkpoint_loads:
                            # Get the first load call details
                            first_load_args = checkpoint_loads[0][0]
                            if len(first_load_args) >= 2:
                                loaded_task_id = first_load_args[0]
                                checkpoint_id = first_load_args[1]
                                # Verify the checkpoint file exists
                                checkpoint_dir = (
                                    temp_artifacts_dir / loaded_task_id / "checkpoints"
                                )
                                checkpoint_file = (
                                    checkpoint_dir / f"{checkpoint_id}.json"
                                )
                                assert (
                                    checkpoint_file.exists()
                                ), f"Checkpoint file {checkpoint_file} should exist"

                        # Clean up
                        ExecutorRegistry.remove("test-executor")

                        # Restore original methods
                        CheckpointManager.create_checkpoint = original_create
                        CheckpointManager.load_checkpoint = original_load

    async def test_checkpoint_not_found_error_reproduction(
        self, container, test_pipeline
    ):
        """Reproduce the exact error the user is experiencing."""

        # Create a suspension with a checkpoint ID
        checkpoint_id = "244f46d2-35c6-484a-9785-8df8cbaf3c0b"  # Same as user's error
        task_id = "test-task-404"

        suspension = PipelineSuspendedException(
            message="Test",
            checkpoint_id=checkpoint_id,
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        # Try to resume - this should fail with checkpoint not found
        executor = InteractivePipelineExecutor(container)
        orchestrator = container.get_orchestrator()

        # This should raise the same error the user sees
        with pytest.raises(RuntimeError, match=f"Checkpoint {checkpoint_id} not found"):
            # Simulate the resume attempt
            checkpoint_manager = container.get_checkpoint_manager()
            checkpoint = await checkpoint_manager.load_checkpoint(
                task_id, checkpoint_id
            )
            if not checkpoint:
                raise RuntimeError(f"Checkpoint {checkpoint_id} not found")
