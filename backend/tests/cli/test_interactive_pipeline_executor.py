"""Tests for interactive pipeline executor."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.agent_context import AgentContext
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException
from src.core.executor_registry import ExecutorRegistry
from src.core.pipeline_events import EventType, PipelineEvent


class TestInteractivePipelineExecutor:
    """Test interactive pipeline executor functionality."""

    @pytest.fixture()
    def container(self):
        """Create test dependency container."""
        container = DependencyContainer()
        return container

    @pytest.fixture()
    def executor(self, container):
        """Create test executor."""
        return InteractivePipelineExecutor(container)

    @pytest.fixture()
    def mock_cli_handler(self):
        """Create mock CLI handler."""
        handler = MagicMock()
        handler.start_interactive_session = AsyncMock()
        handler.wait_for_user_input = AsyncMock()
        return handler

    @pytest.fixture()
    def mock_agent_executor(self):
        """Create mock agent executor."""

        class MockExecutor:
            def __init__(self):
                self.context = AgentContext(
                    agent_id="test-agent",
                    agent_name="Test Agent",
                    session_id="test-session",
                    tools=["resume_pipeline", "other_tool"],
                )
                self.agent = MagicMock(name="Test Agent")

            async def execute_turn(self, user_input):
                class Response:
                    def __init__(self, content, resumed=False, data=None):
                        self.content = content
                        self.pipeline_resumed = resumed
                        self.collected_data = data or {}

                if "exit" in user_input.lower():
                    return Response("Goodbye!", False)
                return Response("Agent response", True, {"collected": "data"})

            def get_collected_data(self):
                return {"test": "data"}

            def get_conversation_history(self):
                return [
                    {"role": "user", "content": "test"},
                    {"role": "assistant", "content": "response"},
                ]

        return MockExecutor()

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_handle_exit_command_unified_executor(
        self, mock_agent_service, executor, mock_cli_handler, mock_agent_executor
    ):
        """Test /exit command handling in unified executor mode."""
        # Mock AgentService to avoid config loading
        mock_agent_service.return_value = MagicMock()

        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "/exit"

        # Register mock executor
        with ExecutorRegistry._lock:
            ExecutorRegistry._executors["test-executor"] = mock_agent_executor

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        try:
            result = await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

            # Verify result structure
            assert result is not None
            assert "collect_data" in result
            assert result["collect_data"]["complete"] is True
            assert "collected_data" in result["collect_data"]
            assert "conversation_history" in result["collect_data"]

            # Verify executor was cleaned up
            assert ExecutorRegistry.get("test-executor") is None

        finally:
            # Clean up
            ExecutorRegistry.remove("test-executor")

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_handle_bye_command_unified_executor(
        self, mock_agent_service, executor, mock_cli_handler, mock_agent_executor
    ):
        """Test /bye command handling in unified executor mode."""
        # Mock AgentService to avoid config loading
        mock_agent_service.return_value = MagicMock()

        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "/bye"

        # Register mock executor
        with ExecutorRegistry._lock:
            ExecutorRegistry._executors["test-executor"] = mock_agent_executor

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        try:
            result = await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

            # Verify result
            assert result is not None
            assert result["collect_data"]["complete"] is True

        finally:
            ExecutorRegistry.remove("test-executor")

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_agent_pipeline_resume(
        self, mock_agent_service, executor, mock_cli_handler, mock_agent_executor
    ):
        """Test agent-initiated pipeline resume."""
        # Mock AgentService to avoid config loading
        mock_agent_service.return_value = MagicMock()

        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "complete the task"

        # Register mock executor
        with ExecutorRegistry._lock:
            ExecutorRegistry._executors["test-executor"] = mock_agent_executor

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        try:
            result = await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

            # Verify agent resumed pipeline
            assert result is not None
            assert "collect_data" in result
            assert result["collect_data"]["complete"] is True
            assert result["collect_data"]["collected_data"] == {"collected": "data"}

        finally:
            ExecutorRegistry.remove("test-executor")

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_cancel_command(
        self, mock_agent_service, executor, mock_cli_handler, mock_agent_executor
    ):
        """Test /cancel command handling."""
        # Mock AgentService to avoid config loading
        mock_agent_service.return_value = MagicMock()

        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "/cancel"

        # Register mock executor
        with ExecutorRegistry._lock:
            ExecutorRegistry._executors["test-executor"] = mock_agent_executor

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        try:
            result = await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

            # Verify cancellation
            assert result is None

        finally:
            # Executor should be cleaned up even on cancel
            assert ExecutorRegistry.get("test-executor") is None

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_pipeline_event_structure(
        self, mock_agent_service, executor, mock_cli_handler, mock_agent_executor
    ):
        """Test that PipelineEvent is created with correct structure."""
        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "/exit"

        # Mock event bus to capture events
        mock_event_bus = MagicMock()
        mock_event_bus.publish = AsyncMock()
        executor.event_bus = mock_event_bus

        # Register mock executor
        with ExecutorRegistry._lock:
            ExecutorRegistry._executors["test-executor"] = mock_agent_executor

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "test-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        try:
            await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

            # Find the completion event
            completion_event = None
            for call in mock_event_bus.publish.call_args_list:
                event = call[0][0]
                if hasattr(event, "type") and event.type == EventType.STEP_COMPLETED:
                    completion_event = event
                    break

            assert completion_event is not None
            assert isinstance(completion_event, PipelineEvent)
            assert hasattr(completion_event, "pipeline_id")
            assert completion_event.pipeline_id == "test-pipeline"
            assert hasattr(completion_event, "task_id")
            assert completion_event.task_id == "test-task"
            assert hasattr(completion_event, "data")
            assert "step_name" in completion_event.data
            assert completion_event.data["step_name"] == "collect_data"

            # Verify step_name is NOT a direct attribute
            assert not hasattr(completion_event, "step_name")

        finally:
            ExecutorRegistry.remove("test-executor")

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_missing_executor_error(
        self, mock_agent_service, executor, mock_cli_handler
    ):
        """Test error handling when executor is missing."""
        executor.cli_handler = mock_cli_handler

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_unified_executor": True,
                "executor_id": "missing-executor",
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        with pytest.raises(RuntimeError, match="Executor missing-executor not found"):
            await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_pipeline_runner_mode_exit(
        self, mock_agent_service, executor, mock_cli_handler
    ):
        """Test /exit in pipeline runner mode."""
        # Mock AgentService to avoid config loading
        mock_agent_service.return_value = MagicMock()

        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "/exit"

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={
                "use_pipeline_runner": True,
                "session_id": "test-session",
                "agent_name": "Test Agent",
            },
        )

        result = await executor._handle_agent_suspension(
            suspension=suspension,
            task_id="test-task",
            context=MagicMock(),
            pipeline_id="test-pipeline",
        )

        assert result is not None
        assert "collect_data" in result
        assert result["collect_data"]["complete"] is True
        assert result["collect_data"]["message"] == "User exited session"

    @pytest.mark.asyncio()
    async def test_legacy_mode_exit(self, executor, mock_cli_handler):
        """Test /exit in legacy mode."""
        executor.cli_handler = mock_cli_handler
        mock_cli_handler.wait_for_user_input.return_value = "/exit"

        # Mock checkpoint manager
        mock_checkpoint_manager = MagicMock()
        mock_checkpoint_manager.load_checkpoint = AsyncMock(return_value=None)
        executor.container.get_checkpoint_manager = MagicMock(
            return_value=mock_checkpoint_manager
        )

        suspension = PipelineSuspendedException(
            message="Test suspension",
            checkpoint_id="test-checkpoint",
            suspended_steps=["collect_data"],
            suspend_info={},  # No specific mode flags
        )

        # Create proper async mock for AgentService
        mock_agent_service = MagicMock()
        mock_agent_service.cleanup = AsyncMock()
        mock_agent_service.run_conversation = AsyncMock(
            return_value={"content": "test response"}
        )

        with (
            patch(
                "src.cli.interactive_pipeline_executor.AgentService",
                return_value=mock_agent_service,
            ),
            patch("src.cli.interactive_pipeline_executor.ConversationManager"),
        ):
            result = await executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

        assert result is not None
        assert "collect_data" in result
        assert result["collect_data"]["complete"] is True
        assert result["collect_data"]["message"] == "User exited session"

    @pytest.mark.asyncio()
    async def test_resume_checkpoint_parameter_type(self, executor):
        """Test that resume_from_checkpoint is called with correct parameter types."""
        from datetime import datetime, timedelta, timezone

        from src.models.checkpoint import PipelineCheckpoint

        # Create mock orchestrator
        mock_orchestrator = MagicMock()
        mock_orchestrator.run_pipeline = AsyncMock()
        mock_orchestrator.resume_from_checkpoint = AsyncMock()

        # Create mock checkpoint
        test_checkpoint = PipelineCheckpoint(
            checkpoint_id="test-checkpoint",
            task_id="test-task",
            pipeline_id="test-pipeline",
            created_at=datetime.now(timezone.utc),
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            dag_state_path="/path/to/dag.json",
            context_path="/path/to/context.json",
        )

        # Mock checkpoint manager to return checkpoint
        mock_checkpoint_manager = MagicMock()
        mock_checkpoint_manager.load_checkpoint = AsyncMock(
            return_value=test_checkpoint
        )
        executor.container.get_checkpoint_manager = MagicMock(
            return_value=mock_checkpoint_manager
        )

        # Mock task manager
        mock_task_manager = MagicMock()
        mock_task_manager.create_task = MagicMock(return_value="test-task")
        executor.container.get_task_manager = MagicMock(return_value=mock_task_manager)

        # Mock artifact manager
        mock_artifact_manager = MagicMock()
        executor.container.get_artifact_manager = MagicMock(
            return_value=mock_artifact_manager
        )

        # Make orchestrator raise suspension on first call
        mock_orchestrator.run_pipeline.side_effect = [
            PipelineSuspendedException(
                message="Test suspension",
                checkpoint_id="test-checkpoint",
                suspended_steps=["test_step"],
            ),
            None,  # Success on resume
        ]

        # Mock the suspension handler to return resume data
        with (
            patch.object(
                executor, "_is_interactive_agent_suspension", return_value=True
            ),
            patch.object(
                executor,
                "_handle_agent_suspension",
                return_value={"test_step": {"complete": True}},
            ),
        ):
            # Create test pipeline
            from src.core.pipeline_definition import PipelineDefinition

            test_pipeline = PipelineDefinition(
                id="test-pipeline",
                name="Test Pipeline",
                description="Test",
                steps=[],
                params=[],
            )

            # Run the suspension handling
            await executor._run_with_suspension_handling(
                mock_orchestrator, test_pipeline, MagicMock(), "test-task"
            )

            # Verify resume_from_checkpoint was called with correct types
            mock_orchestrator.resume_from_checkpoint.assert_called_once()
            call_args = mock_orchestrator.resume_from_checkpoint.call_args

            # First argument should be PipelineCheckpoint object
            assert isinstance(call_args[0][0], PipelineCheckpoint)
            assert call_args[0][0].checkpoint_id == "test-checkpoint"

            # Second argument should be dict
            assert isinstance(call_args[0][1], dict)
            assert "test_step" in call_args[0][1]
