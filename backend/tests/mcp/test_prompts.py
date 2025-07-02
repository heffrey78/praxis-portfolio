"""Unit tests for MCP server prompts.

This module contains tests for the MCP server prompt templates, focusing on:
- Pipeline prompts
- Plugin prompts
- Task prompts
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.core.dependency_container import DependencyContainer
from src.mcp.prompts.pipeline import register_pipeline_prompts
from src.mcp.prompts.plugin import register_plugin_prompts
from src.mcp.prompts.task import register_task_prompts


# Module-level fixture for base context setup, can be used by other fixtures
@pytest.fixture()
def base_mock_context():
    context = MagicMock()
    praxis_ctx = MagicMock()
    container = MagicMock(spec=DependencyContainer)
    context.request_context.lifespan_context = praxis_ctx
    praxis_ctx.container = container
    return context, container


class TestPipelinePrompts:
    """Tests for pipeline-related prompts."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.prompt = MagicMock(
            return_value=MagicMock()
        )  # Mock the decorator interface
        return server

    @pytest.fixture()
    def mock_pipeline_prompt_context(self, base_mock_context):
        context_obj, container = base_mock_context
        pipeline_registry = MagicMock()
        mock_pipeline = MagicMock()
        mock_pipeline.name = "Test Pipeline"
        mock_pipeline.description = "A test pipeline"
        mock_pipeline.params = [
            MagicMock(
                name="param1",
                type="string",
                description="Test parameter",
                required=True,
                default=None,
            )
        ]
        mock_pipeline.steps = []  # Add steps if needed for prompt content

        pipeline_registry.get.return_value = mock_pipeline  # Changed from get_pipeline
        container.get_pipeline_registry.return_value = pipeline_registry

        return context_obj, container, pipeline_registry, mock_pipeline

    def test_register_pipeline_prompts(self, mock_fastmcp):
        register_pipeline_prompts(mock_fastmcp)
        assert mock_fastmcp.prompt.call_count >= 1

    @pytest.mark.asyncio()
    async def test_pipeline_parameters_prompt(
        self, mock_fastmcp, mock_pipeline_prompt_context
    ):
        context_obj, container, pipeline_registry, mock_pipeline = (
            mock_pipeline_prompt_context
        )

        captured_handlers = {}

        def mock_decorator_factory(name_or_func=None, **kwargs):
            def decorator(func):
                handler_name = (
                    name_or_func if isinstance(name_or_func, str) else func.__name__
                )
                captured_handlers[handler_name] = func
                return func

            if callable(name_or_func):
                handler_name = name_or_func.__name__
                captured_handlers[handler_name] = name_or_func
                return name_or_func
            return decorator

        mock_fastmcp.prompt.side_effect = mock_decorator_factory

        with patch("src.mcp.prompts.pipeline.base") as mock_base_module:
            # Ensure base.SystemMessage etc. are MagicMock
            mock_base_module.SystemMessage = MagicMock()
            mock_base_module.UserMessage = MagicMock()
            mock_base_module.AssistantMessage = MagicMock()

            register_pipeline_prompts(mock_fastmcp)
            handler = captured_handlers.get("pipeline_parameters")
            assert handler is not None, "pipeline_parameters handler not captured"

            messages = await handler(context_obj, "test_pipeline")
            assert len(messages) == 3  # AssistantMessage, UserMessage, AssistantMessage
            pipeline_registry.get.assert_called_once_with("test_pipeline")
            # Check if mock_base messages were called - no SystemMessage in this prompt
            mock_base_module.UserMessage.assert_called_once()
            mock_base_module.AssistantMessage.assert_called()  # Called twice


class TestPluginPrompts:
    """Tests for plugin-related prompts."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.prompt = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture()
    def mock_plugin_prompt_context(self, base_mock_context):
        context_obj, container = base_mock_context
        step_registry = MagicMock()
        mock_plugin_class = MagicMock()
        # Simulate modern Pydantic model structure for input fields
        mock_input_field = MagicMock()
        mock_input_field.required = True
        mock_input_field.field_info.description = "Test plugin parameter"
        mock_input_field.type_ = str
        mock_plugin_class.input = MagicMock(__fields__={"param1": mock_input_field})
        mock_plugin_class.NAME = "Test Plugin"
        mock_plugin_class.DESCRIPTION = "A test plugin for MCP"

        step_registry.get_plugin_class.return_value = mock_plugin_class
        container.get_step_registry.return_value = step_registry
        return context_obj, container, step_registry

    def test_register_plugin_prompts(self, mock_fastmcp):
        register_plugin_prompts(mock_fastmcp)
        assert mock_fastmcp.prompt.call_count >= 1

    @pytest.mark.asyncio()
    async def test_plugin_parameters_prompt(
        self, mock_fastmcp, mock_plugin_prompt_context
    ):
        context_obj, container, step_registry = mock_plugin_prompt_context

        captured_handlers = {}

        def mock_decorator_factory(name_or_func=None, **kwargs):
            def decorator(func):
                handler_name = (
                    name_or_func if isinstance(name_or_func, str) else func.__name__
                )
                captured_handlers[handler_name] = func
                return func

            if callable(name_or_func):
                handler_name = name_or_func.__name__
                captured_handlers[handler_name] = name_or_func
                return name_or_func
            return decorator

        mock_fastmcp.prompt.side_effect = mock_decorator_factory

        with patch("src.mcp.prompts.plugin.base") as mock_base_module:
            mock_base_module.UserMessage = MagicMock()
            mock_base_module.AssistantMessage = MagicMock()

            register_plugin_prompts(mock_fastmcp)
            handler = captured_handlers.get("plugin_parameters")
            assert handler is not None

            messages = await handler(context_obj, "test_plugin_id")
            assert len(messages) == 3
            step_registry.get_plugin_class.assert_called_once_with("test_plugin_id")
            mock_base_module.UserMessage.assert_called()
            mock_base_module.AssistantMessage.assert_called_once()


class TestTaskPrompts:
    """Tests for task-related prompts."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.prompt = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture()
    def mock_task_prompt_context(self, base_mock_context):
        context_obj, container = base_mock_context
        pipeline_registry = (
            MagicMock()
        )  # Need this for pipeline_registry.get in task_analysis
        container.get_pipeline_registry.return_value = pipeline_registry
        mock_pipeline = MagicMock()
        pipeline_registry.get.return_value = mock_pipeline

        task_manager = MagicMock()
        task_manager.get_task_details.return_value = {
            "id": "test_task_id",
            "pipeline_id": "test_pipeline",
            "status": "completed",
            "params": {"param1": "value1"},
            "created_at": "2023-01-01T00:00:00Z",
            "steps": [],
        }
        container.get_task_manager.return_value = task_manager
        artifact_manager = MagicMock()
        # Simulate an existing task directory for artifact listing
        mock_task_dir = MagicMock(spec=Path)
        mock_task_dir.exists.return_value = True
        mock_task_dir.glob.return_value = []  # No artifacts for simplicity here
        artifact_manager.get_task_dir.return_value = mock_task_dir
        container.get_artifact_manager.return_value = artifact_manager
        return context_obj, container, task_manager, artifact_manager, pipeline_registry

    def test_register_task_prompts(self, mock_fastmcp):
        register_task_prompts(mock_fastmcp)
        assert mock_fastmcp.prompt.call_count >= 1

    @pytest.mark.asyncio()
    async def test_task_analysis_prompt(self, mock_fastmcp, mock_task_prompt_context):
        context_obj, container, task_manager, artifact_manager, pipeline_registry = (
            mock_task_prompt_context
        )

        captured_handlers = {}

        def mock_decorator_factory(name_or_func=None, **kwargs):
            def decorator(func):
                handler_name = (
                    name_or_func if isinstance(name_or_func, str) else func.__name__
                )
                captured_handlers[handler_name] = func
                return func

            if callable(name_or_func):
                handler_name = name_or_func.__name__
                captured_handlers[handler_name] = name_or_func
                return name_or_func
            return decorator

        mock_fastmcp.prompt.side_effect = mock_decorator_factory

        with patch("src.mcp.prompts.task.base") as mock_base_module:
            mock_base_module.UserMessage = MagicMock()
            mock_base_module.AssistantMessage = MagicMock()

            register_task_prompts(mock_fastmcp)
            handler = captured_handlers.get("task_analysis")
            assert handler is not None

            messages = await handler(context_obj, "test_task_id")
            assert len(messages) == 3
            task_manager.get_task_details.assert_called_once_with("test_task_id")
            pipeline_registry.get.assert_called_once_with("test_pipeline")
            mock_base_module.UserMessage.assert_called()
            mock_base_module.AssistantMessage.assert_called_once()
