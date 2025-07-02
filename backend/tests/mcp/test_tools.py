"""Unit tests for MCP server tools.

This module contains tests for the MCP server tool handlers, focusing on:
- Pipeline tools
- Plugin tools
- Task tools
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.core.dependency_container import DependencyContainer
from src.mcp.tools.pipeline import register_pipeline_tools
from src.mcp.tools.plugin import register_plugin_tools
from src.mcp.tools.task import register_task_tools


# Module-level fixture for base context setup
@pytest.fixture()
def base_mock_tools_context():
    # This context_obj will be passed as 'ctx' to the tool handlers
    # Assuming 'Context' is imported or available (e.g., from mcp.server.fastmcp.server import Context)
    # If not, MagicMock() is fine, but spec=Context is better if Context is a known type.
    try:
        from mcp.server.fastmcp.server import (
            Context as MCPContextType,
        )  # Alias to avoid name clash if test file defines Context
    except ImportError:
        MCPContextType = MagicMock  # Fallback if not available

    context_obj = MagicMock(spec=MCPContextType)
    context_obj.info = AsyncMock()
    context_obj.error = AsyncMock()

    praxis_lifespan_ctx = MagicMock()

    # The actual container instance that will be configured
    # and returned by praxis_lifespan_ctx['container']
    container_instance = MagicMock(
        spec=DependencyContainer
    )  # DependencyContainer is imported

    def getitem_side_effect(key):
        if key == "container":
            return container_instance
        # For other keys, return a new MagicMock to avoid NoneErrors if accessed,
        # or raise KeyError if stricter mocking is desired.
        return MagicMock()

    praxis_lifespan_ctx.__getitem__.side_effect = getitem_side_effect

    # Set up the path from context_obj to praxis_lifespan_ctx
    # FastMCP Context has .request_context.lifespan_context
    context_obj.request_context = MagicMock()
    context_obj.request_context.lifespan_context = praxis_lifespan_ctx

    # Fixture returns the mock context object (for ctx.info etc.)
    # and the container_instance (for test-specific service mocking)
    return context_obj, container_instance


class TestPipelineTools:
    """Tests for pipeline-related tools."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.tool = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture()
    def mock_pipeline_tools_context(self, base_mock_tools_context):
        context, container = base_mock_tools_context
        container.get_orchestrator.return_value = AsyncMock()
        container.get_pipeline_registry.return_value = MagicMock()
        container.get_task_manager.return_value = MagicMock()
        # Specific for pipeline tools if needed, or just return context, container
        return context, container

    def test_register_pipeline_tools(self, mock_fastmcp):
        register_pipeline_tools(mock_fastmcp)
        assert mock_fastmcp.tool.call_count >= 3

    @pytest.mark.asyncio()
    async def test_run_pipeline(self, mock_fastmcp, mock_pipeline_tools_context):
        context_obj, container = mock_pipeline_tools_context
        task_manager = container.get_task_manager()
        task_manager.create_task.return_value = "test_task_id"
        pipeline_registry = container.get_pipeline_registry()
        pipeline_registry.get.return_value = MagicMock()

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

        mock_fastmcp.tool.side_effect = mock_decorator_factory

        register_pipeline_tools(mock_fastmcp)
        handler = captured_handlers.get("run_pipeline")
        assert handler is not None, "run_pipeline handler not captured"

        result = await handler(context_obj, "test_pipeline", {"param1": "value1"})
        assert result == "test_task_id"
        task_manager.create_task.assert_called_once_with(
            "test_pipeline", {"param1": "value1"}
        )


class TestPluginTools:
    """Tests for plugin-related tools."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.tool = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture()
    def mock_plugin_tools_context(self, base_mock_tools_context):
        context, container = base_mock_tools_context
        container.get_step_registry.return_value = MagicMock()
        container.get_task_manager.return_value = MagicMock()
        container.get_artifact_manager.return_value = MagicMock()
        return context, container

    def test_register_plugin_tools(self, mock_fastmcp):
        register_plugin_tools(mock_fastmcp)
        assert mock_fastmcp.tool.call_count >= 1


class TestTaskTools:
    """Tests for task-related tools."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.tool = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture()
    def mock_task_tools_context(self, base_mock_tools_context):
        context, container = base_mock_tools_context
        container.get_task_manager.return_value = MagicMock()
        container.get_artifact_manager.return_value = MagicMock()
        return context, container  # Artifact manager might be needed here for export

    def test_register_task_tools(self, mock_fastmcp):
        register_task_tools(mock_fastmcp)
        assert mock_fastmcp.tool.call_count >= 2

    @pytest.mark.asyncio()
    async def test_export_task_artifacts(
        self, mock_fastmcp, mock_task_tools_context, tmp_path
    ):
        context_obj, container = mock_task_tools_context
        artifact_manager = container.get_artifact_manager()

        task_dir = tmp_path / "test_task"
        task_dir.mkdir()
        artifact_manager.get_task_dir.return_value = task_dir
        (task_dir / "test.txt").write_text("Test content")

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

        mock_fastmcp.tool.side_effect = mock_decorator_factory

        register_task_tools(mock_fastmcp)
        handler = captured_handlers.get("export_task_artifacts")
        assert handler is not None, "export_task_artifacts handler not captured"

        export_path_str = str(tmp_path / "export")
        result = await handler(context_obj, "test_task_id", export_path_str)

        assert result["export_path"] == export_path_str
        artifact_manager.get_task_dir.assert_called_once_with("test_task_id")
