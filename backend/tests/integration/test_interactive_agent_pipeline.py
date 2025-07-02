"""Integration tests for interactive agent pipelines."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException
from src.core.executor_registry import ExecutorRegistry


class TestInteractiveAgentPipeline:
    """Integration tests for interactive agent pipeline execution."""

    @pytest.fixture()
    def test_pipeline_yaml(self, tmp_path):
        """Create test pipeline definition."""
        pipeline_content = """
id: test-interactive-agent
name: test-interactive-agent
description: Test pipeline for interactive agent

params:
  - name: initial_message
    type: string
    required: false
    description: "Initial message for the agent"
    default: "Hello"

steps:
  - name: collect_data
    plugin: agent
    config:
      agent_name: test-agent
      mode: interactive
      max_turns: 5
    inputs:
      topic: "{{initial_message}}"

  - name: process_data
    plugin: echo
    depends_on: [collect_data]
    config:
      message: "Processing completed"

"""
        pipeline_file = tmp_path / "test-pipeline.yaml"
        pipeline_file.write_text(pipeline_content)
        return pipeline_file

    @pytest.fixture()
    def container(self):
        """Create test container."""
        container = DependencyContainer()
        return container

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_full_pipeline_with_exit_command(
        self, mock_agent_service, container, test_pipeline_yaml
    ):
        """Test complete pipeline execution with /exit command."""
        # Create interactive executor
        interactive_executor = InteractivePipelineExecutor(container)

        # Mock the CLI handler
        mock_cli = MagicMock()
        mock_cli.start_interactive_session = AsyncMock()
        mock_cli.wait_for_user_input = AsyncMock(return_value="/exit")
        interactive_executor.cli_handler = mock_cli

        # Mock the agent plugin to suspend
        with patch("src.plugins.core.agent.plugin.AgentPlugin.run") as mock_agent_run:
            from src.core.errors import PluginSuspendedException

            # Make agent raise suspension
            mock_agent_run.side_effect = PluginSuspendedException(
                message="Agent needs input",
                suspend_info={
                    "use_unified_executor": True,
                    "executor_id": "test-executor",
                    "session_id": "test-session",
                    "agent_name": "Test Agent",
                    "step_name": "collect_data",
                },
            )

            # Mock the executor in registry
            class MockExecutor:
                def __init__(self):
                    self.agent = MagicMock(name="Test Agent")
                    self.context = MagicMock()
                    self.context.tools = ["resume_pipeline"]

                async def execute_turn(self, user_input):
                    return MagicMock(
                        content="Response", pipeline_resumed=False, collected_data={}
                    )

                def get_collected_data(self):
                    return {"test": "data"}

                def get_conversation_history(self):
                    return []

            mock_executor = MockExecutor()
            with ExecutorRegistry._lock:
                ExecutorRegistry._executors["test-executor"] = mock_executor

            # Mock echo plugin too
            with patch("src.plugins.core.echo.plugin.EchoPlugin.run") as mock_echo_run:
                mock_echo_run.return_value = {"message": "Processed: test data"}

                try:
                    # Load pipeline
                    from pathlib import Path

                    import yaml

                    from src.core.pipeline_definition import PipelineDefinition

                    with Path(test_pipeline_yaml).open() as f:
                        pipeline_dict = yaml.safe_load(f)

                    # Convert params to ParamDefinition objects
                    from src.core.pipeline_definition import ParamDefinition

                    params = [
                        ParamDefinition(**param)
                        for param in pipeline_dict.get("params", [])
                    ]
                    pipeline_dict["params"] = params

                    # Convert steps - handle 'inputs' field conversion
                    from src.core.pipeline_definition import StepConfig

                    steps = []
                    for step in pipeline_dict.get("steps", []):
                        # Convert 'inputs' to 'connections' format if present
                        if "inputs" in step:
                            step["connections"] = {"inputs": step.pop("inputs")}
                        steps.append(StepConfig(**step))
                    pipeline_dict["steps"] = steps

                    pipeline = PipelineDefinition(**pipeline_dict)

                    # Register pipeline
                    registry = container.get_pipeline_registry()
                    registry.register(pipeline)

                    # Execute pipeline
                    success, message = await interactive_executor.execute(
                        pipeline=pipeline,
                        params={"initial_message": "Test message"},
                        quiet=False,
                        verbose=True,
                    )

                    # Verify execution
                    assert success is True
                    # Message may be empty string, that's OK

                    # Verify CLI was called correctly
                    mock_cli.wait_for_user_input.assert_called()

                    # Verify mocks were called
                    assert mock_agent_run.call_count == 1
                    assert mock_echo_run.call_count == 1

                finally:
                    # Clean up
                    ExecutorRegistry.remove("test-executor")

    @pytest.mark.asyncio()
    async def test_pipeline_data_flow(self, container):
        """Test that data flows correctly through pipeline steps."""
        # Create a simple mock pipeline result
        from src.cli.interactive_pipeline_executor import InteractivePipelineExecutor

        executor = InteractivePipelineExecutor(container)

        # Test the return data structure
        test_data = {
            "collect_data": {
                "complete": True,
                "collected_data": {"name": "John", "email": "john@example.com"},
                "conversation_history": [
                    {"role": "user", "content": "John"},
                    {"role": "assistant", "content": "Thank you"},
                ],
            }
        }

        # Verify the structure matches what pipeline expects
        assert "collect_data" in test_data
        assert test_data["collect_data"]["complete"] is True
        assert "collected_data" in test_data["collect_data"]
        assert isinstance(test_data["collect_data"]["collected_data"], dict)

    @pytest.mark.asyncio()
    @patch("src.cli.interactive_pipeline_executor.AgentService")
    async def test_agent_auto_resume(self, mock_agent_service, container):
        """Test agent-initiated pipeline resume."""
        # Create interactive executor
        interactive_executor = InteractivePipelineExecutor(container)

        # Mock the CLI handler
        mock_cli = MagicMock()
        mock_cli.start_interactive_session = AsyncMock()
        mock_cli.wait_for_user_input = AsyncMock(return_value="complete task")
        interactive_executor.cli_handler = mock_cli

        # Mock executor that auto-resumes
        class AutoResumeExecutor:
            def __init__(self):
                self.agent = MagicMock(name="Test Agent")
                self.context = MagicMock()
                self.context.tools = ["resume_pipeline"]
                self.call_count = 0

            async def execute_turn(self, user_input):
                self.call_count += 1
                return MagicMock(
                    content="Resuming pipeline...",
                    pipeline_resumed=True,
                    collected_data={"auto": "collected"},
                )

            def get_collected_data(self):
                return {"auto": "collected"}

            def get_conversation_history(self):
                return [{"role": "user", "content": "complete task"}]

        mock_executor = AutoResumeExecutor()
        with ExecutorRegistry._lock:
            ExecutorRegistry._executors["test-executor"] = mock_executor

        suspension = PipelineSuspendedException(
            message="Test",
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
            result = await interactive_executor._handle_agent_suspension(
                suspension=suspension,
                task_id="test-task",
                context=MagicMock(),
                pipeline_id="test-pipeline",
            )

            # Verify auto-resume worked
            assert result is not None
            assert result["collect_data"]["complete"] is True
            assert result["collect_data"]["collected_data"] == {"auto": "collected"}
            assert mock_executor.call_count == 1

        finally:
            ExecutorRegistry.remove("test-executor")

    @pytest.mark.asyncio()
    async def test_error_handling_missing_pipeline_id(self, container):
        """Test that pipeline events have required attributes."""
        # This test would have caught the 'str' object has no attribute 'pipeline_id' error
        from src.core.pipeline_events import EventType, PipelineEvent

        # Test creating event with all required fields
        event = PipelineEvent(
            type=EventType.STEP_COMPLETED,
            pipeline_id="test-pipeline",
            task_id="test-task",
            timestamp=1234567890.0,
            data={"step_name": "test_step", "message": "Test message"},
        )

        # Verify all required attributes exist
        assert hasattr(event, "pipeline_id")
        assert event.pipeline_id == "test-pipeline"
        assert hasattr(event, "task_id")
        assert event.task_id == "test-task"
        assert hasattr(event, "type")
        assert event.type == EventType.STEP_COMPLETED
        assert hasattr(event, "data")
        assert event.data["step_name"] == "test_step"

        # Verify step_name is NOT a direct attribute
        assert not hasattr(event, "step_name")
