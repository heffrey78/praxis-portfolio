"""Unit tests for MCP server resources.

This module contains tests for the MCP server resource handlers, focusing on:
- Pipeline resources
- Plugin resources
- Task resources
"""

import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest

from mcp.server.fastmcp.server import Context, FastMCP
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition
from src.mcp.resources.pipelines import (
    get_pipeline_actual_handler,
    register_pipeline_resources,
)
from src.mcp.resources.plugins import register_plugin_resources
from src.mcp.resources.tasks import _list_artifacts, register_task_resources

if TYPE_CHECKING:
    from pathlib import Path


class TestPipelineResources:
    """Tests for pipeline-related resources."""

    @pytest.fixture()
    def mock_fastmcp(self):
        """Create a mock FastMCP instance."""
        server = MagicMock(spec=FastMCP)  # Use spec for better mocking
        # Ensure the .resource attribute is a mock that can track calls
        server.resource = MagicMock(return_value=MagicMock())
        # Ensure .add_resource is also a mock
        server.add_resource = MagicMock()
        # Mock get_context as it's used by the handler
        server.get_context = MagicMock()
        return server

    @pytest.fixture()
    def mock_context(self):
        """Create a mock Context with lifespan_context."""
        context_obj = MagicMock(
            spec=Context
        )  # Use spec for better type hinting if Context is a class
        praxis_lifespan_ctx = MagicMock()
        # Ensure 'container' key access on praxis_lifespan_ctx returns the correct container mock
        # and other key accesses return a default MagicMock or raise an error as appropriate.

        # The actual container instance that will be configured and returned by praxis_lifespan_ctx['container']
        container_instance = MagicMock(spec=DependencyContainer)

        def getitem_side_effect(key):
            if key == "container":
                return container_instance
            # For other keys, you might want to return a new MagicMock or raise KeyError
            # depending on how strictly you want to mock.
            # For now, let's return a new MagicMock for unspecified keys.
            return MagicMock()

        praxis_lifespan_ctx.__getitem__.side_effect = getitem_side_effect

        context_obj.request_context.lifespan_context = praxis_lifespan_ctx

        # This is the pipeline_registry that container_instance.get_pipeline_registry() should return
        pipeline_registry_instance = MagicMock()
        container_instance.get_pipeline_registry.return_value = (
            pipeline_registry_instance
        )

        # The fixture returns the top-level context, the specific container instance we configured,
        # and the pipeline_registry instance for tests to use for further setup/assertions.
        return context_obj, container_instance, pipeline_registry_instance

    def test_register_pipeline_resources(self, mock_fastmcp):
        """Test that pipeline resources are registered correctly."""
        register_pipeline_resources(mock_fastmcp)

        # Check that @server.resource was called for "pipelines://list"
        mock_fastmcp.resource.assert_any_call(
            "pipelines://list",
            name="list_available_pipelines",
            description="Lists all available pipelines and their basic information.",
            mime_type="application/json",
        )

        # Check that @server.resource was called for "pipeline://{pipeline_id}"
        mock_fastmcp.resource.assert_any_call(
            "pipeline://{pipeline_id}",
            name="get_pipeline_details",
            description="Retrieves detailed information for a specific pipeline.",
            mime_type="application/x-yaml",
        )

        # Ensure it was called for these two resources (and potentially others if the function evolves)
        # A more robust check might be to count calls or ensure specific handlers are registered if needed.
        # For now, checking that it was called at least for these two is a good step.
        assert (
            mock_fastmcp.resource.call_count >= 2
        ), f"Expected at least 2 calls to mock_fastmcp.resource, got {mock_fastmcp.resource.call_count}"

    @patch("src.mcp.resources.pipelines.get_pipeline_actual_handler")
    def test_get_pipeline_wrapper(self, mock_get_pipeline_actual_handler, mock_fastmcp):
        """Test the get_pipeline_wrapper correctly calls the actual handler."""
        # Setup mock for FastMCP server instance
        # In the actual code, 'server' inside get_pipeline_wrapper refers to the FastMCP instance
        # passed to register_pipeline_resources. So, we need mock_fastmcp to be that instance.

        # Capture the get_pipeline_wrapper function
        captured_handlers = {}

        def mock_decorator_factory_for_get(path, *args, **kwargs):  # handles kwargs
            def decorator(func):
                captured_handlers[path] = func
                return func

            return decorator

        mock_fastmcp.resource.side_effect = mock_decorator_factory_for_get
        register_pipeline_resources(
            mock_fastmcp
        )  # This will register get_pipeline_wrapper

        wrapper_func = captured_handlers.get("pipeline://{pipeline_id}")
        assert wrapper_func is not None, "get_pipeline_wrapper was not captured"

        mock_mcp_ctx = MagicMock(spec=Context)
        mock_fastmcp.get_context.return_value = mock_mcp_ctx

        mock_get_pipeline_actual_handler.return_value = "mocked yaml output"

        pipeline_id_to_test = "test_pipe"
        result = wrapper_func(pipeline_id_to_test)  # Call the captured wrapper

        # Assert that server.get_context() was called by the wrapper
        mock_fastmcp.get_context.assert_called_once()
        # Assert that the actual handler was called with the context from get_context and pipeline_id
        mock_get_pipeline_actual_handler.assert_called_once_with(
            mock_mcp_ctx, pipeline_id_to_test
        )
        assert result == "mocked yaml output"

    def test_list_pipelines_handler_content(self, mock_fastmcp, mock_context):
        """Test the list_pipelines_handler content generation."""
        context_obj, container, pipeline_registry = mock_context

        # The handler itself will call server.get_context(), so ensure it's set up.
        mock_fastmcp.get_context.return_value = context_obj

        mock_pipeline1 = MagicMock()
        mock_pipeline1.name = "Test Pipeline 1"
        mock_pipeline1.description = "A test pipeline 1"
        mock_pipeline1.params = []

        mock_pipeline2 = MagicMock()
        mock_pipeline2.name = "Test Pipeline 2"
        mock_pipeline2.description = "A test pipeline 2"
        mock_pipeline2.params = [MagicMock(), MagicMock()]  # 2 params

        pipeline_registry.get_all.return_value = {
            "pipe1": mock_pipeline1,
            "pipe2": mock_pipeline2,
        }

        captured_handlers = {}

        # This side_effect captures any function decorated by mock_fastmcp.resource
        # It stores them in captured_handlers, keyed by the resource URI (path).
        def mock_decorator_factory_for_resource(
            path_or_uri_or_func, *args_decorator, **kwargs_decorator
        ):
            # This function is the actual side_effect for mock_fastmcp.resource
            # It needs to handle two ways @server.resource can be used:
            # 1. @server.resource("uri_path", name="res_name", ...)
            # 2. @server.resource (as a bare decorator, less common for FastMCP resources with paths)

            # Case 1: @server.resource("uri_path", name="res_name", ...)
            # In this case, path_or_uri_or_func is the URI string.
            # The decorator call returns another function (the actual decorator) that takes the handler function.
            if isinstance(path_or_uri_or_func, str):
                uri_path = path_or_uri_or_func

                def actual_decorator(handler_func):
                    captured_handlers[uri_path] = handler_func
                    return (
                        handler_func  # The decorator must return the original function
                    )

                return actual_decorator
            # Case 2: @server.resource (used as @server.resource before a function definition)
            # Here, path_or_uri_or_func is the handler function itself.
            # This is less likely for resources that need a path like "pipelines://list"
            if callable(path_or_uri_or_func):
                handler_func = path_or_uri_or_func
                # We need a way to determine its URI. This mock setup might be too simple if used this way.
                # For "pipelines://list", it's always called with the URI string first.
                # So, this branch might not be hit for the specific resource we're testing.
                # If it were, we'd need to inspect handler_func or have a predefined mapping.
                # For now, let's assume this case is not how "pipelines://list" is registered.
                # Or, we can raise an error to indicate this mock needs enhancement for that case.
                # For the list_pipelines_handler, we know it has a path "pipelines://list".
                # The call mock_fastmcp.resource("pipelines://list", ...) will match the first case.
                print(
                    f"Warning: mock_fastmcp.resource called directly with function {handler_func.__name__}, URI may not be captured correctly for this test."
                )
                # Fallback or raise: For this test, we rely on the URI being the first arg.
                return handler_func  # Return the function as a basic decorator would.

            # Should not happen if .resource is called correctly
            return MagicMock()  # Fallback

        mock_fastmcp.resource.side_effect = mock_decorator_factory_for_resource

        register_pipeline_resources(mock_fastmcp)  # This populates captured_handlers

        list_pipelines_func = captured_handlers.get("pipelines://list")
        assert (
            list_pipelines_func is not None
        ), f"list_pipelines_handler for 'pipelines://list' was not captured. Captured: {captured_handlers.keys()}"

        result_json = list_pipelines_func()  # Call the captured handler
        result_data = json.loads(result_json)

        expected_data = [
            {
                "id": "pipe1",
                "name": "Test Pipeline 1",
                "description": "A test pipeline 1",
                "param_count": 0,
            },
            {
                "id": "pipe2",
                "name": "Test Pipeline 2",
                "description": "A test pipeline 2",
                "param_count": 2,
            },
        ]
        # Sort both lists of dictionaries by 'id' before comparison to ensure order doesn't matter
        assert sorted(result_data, key=lambda x: x["id"]) == sorted(
            expected_data, key=lambda x: x["id"]
        )

    @patch("src.mcp.resources.pipelines.yaml.dump")
    def test_get_pipeline_actual_handler_content(
        self, mock_yaml_dump, mock_fastmcp, mock_context
    ):
        """Test the get_pipeline_actual_handler content generation and that it calls yaml.dump."""
        context_obj, container, pipeline_registry = mock_context

        mock_pipeline_def = MagicMock(spec=PipelineDefinition)
        mock_pipeline_def.id = "test_id"
        mock_pipeline_def.name = "Test Pipeline"
        mock_pipeline_def.description = "A test pipeline description."

        param1_mock = MagicMock()
        param1_mock.name = "param1"
        param1_mock.required = True
        param1_mock.description = "desc1"
        param1_mock.type = "string"
        param1_mock.default = None

        param2_mock = MagicMock()
        param2_mock.name = "param2"
        param2_mock.required = False
        param2_mock.description = "desc2"
        param2_mock.type = "integer"
        param2_mock.default = 123

        mock_pipeline_def.params = [param1_mock, param2_mock]

        step1_mock = MagicMock()
        step1_mock.name = "step1"
        step1_mock.plugin = "pluginA"
        step1_mock.depends_on = []
        step1_mock.fail_on_error = True
        step1_mock.config = {}

        step2_mock = MagicMock()
        step2_mock.name = "step2"
        step2_mock.plugin = "pluginB"
        step2_mock.depends_on = ["step1"]
        step2_mock.fail_on_error = False
        step2_mock.config = {"key": "value"}

        mock_pipeline_def.steps = [step1_mock, step2_mock]

        pipeline_registry.get.return_value = mock_pipeline_def

        pipeline_id_to_test = "test_id"
        # Directly test get_pipeline_actual_handler
        get_pipeline_actual_handler(context_obj, pipeline_id_to_test)

        # Verify pipeline_registry.get was called
        pipeline_registry.get.assert_called_once_with(pipeline_id_to_test)

        # Verify yaml.dump was called with the correct dictionary structure
        expected_dict_to_dump = {
            "id": "test_id",
            "name": "Test Pipeline",
            "description": "A test pipeline description.",
            "params": [
                {
                    "name": "param1",
                    "required": True,
                    "description": "desc1",
                    "type": "string",
                    "default": None,
                },
                {
                    "name": "param2",
                    "required": False,
                    "description": "desc2",
                    "type": "integer",
                    "default": 123,
                },
            ],
            "steps": [
                {
                    "name": "step1",
                    "plugin": "pluginA",
                    "depends_on": [],
                    "fail_on_error": True,
                    "config": {},
                },
                {
                    "name": "step2",
                    "plugin": "pluginB",
                    "depends_on": ["step1"],
                    "fail_on_error": False,
                    "config": {"key": "value"},
                },
            ],
        }
        mock_yaml_dump.assert_called_once_with(expected_dict_to_dump)

    def test_list_pipelines_yaml_handler(self, mock_fastmcp, mock_context):
        context_obj, container, pipeline_registry = mock_context
        mock_fastmcp.get_context.return_value = context_obj
        pipeline_registry.get_all.return_value = {
            "p": MagicMock(to_dict=lambda: {"id": "p"})
        }

        captured = {}

        def decorator(uri, *a, **k):
            def wrap(func):
                captured[uri] = func
                return func

            return wrap

        mock_fastmcp.resource.side_effect = decorator
        register_pipeline_resources(mock_fastmcp)
        handler = captured.get("pipelines://yaml")
        assert handler
        result = handler()
        assert "id: p" in result

    def test_get_pipeline_actual_handler_not_found(self, mock_fastmcp, mock_context):
        """Test get_pipeline_actual_handler when a pipeline is not found."""
        context_obj, container, pipeline_registry = mock_context
        pipeline_registry.get.return_value = None

        with pytest.raises(ValueError, match="Pipeline 'nonexistent_pipe' not found"):
            get_pipeline_actual_handler(context_obj, "nonexistent_pipe")


class TestPluginResources:
    """Tests for plugin-related resources."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.resource = MagicMock(return_value=MagicMock())
        return server

    # mock_context fixture can be reused or specialized if needed
    @pytest.fixture()
    def mock_plugin_context(self, mock_context):  # Using mock_context as a base
        context_obj, container, _ = mock_context  # We don't need pipeline_registry here
        step_registry = MagicMock()
        container.get_step_registry.return_value = step_registry
        return context_obj, container, step_registry

    def test_register_plugin_resources(self, mock_fastmcp):
        register_plugin_resources(mock_fastmcp)
        mock_fastmcp.resource.assert_any_call("plugins://list")
        mock_fastmcp.resource.assert_any_call("plugin://{plugin_id}")
        assert mock_fastmcp.resource.call_count >= 2


class TestTaskResources:
    """Tests for task-related resources."""

    @pytest.fixture()
    def mock_fastmcp(self):
        server = MagicMock()
        server.resource = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture()
    def mock_task_context(self, mock_context):  # Using mock_context as a base
        context_obj, container, _ = mock_context
        task_manager = MagicMock()
        artifact_manager = MagicMock()
        container.get_task_manager.return_value = task_manager
        container.get_artifact_manager.return_value = artifact_manager
        return context_obj, container, task_manager, artifact_manager

    def test_register_task_resources(self, mock_fastmcp):
        register_task_resources(mock_fastmcp)
        mock_fastmcp.resource.assert_any_call("tasks://recent")
        mock_fastmcp.resource.assert_any_call("task://{task_id}")
        mock_fastmcp.resource.assert_any_call("artifact://{task_id}/{artifact_name}")
        assert mock_fastmcp.resource.call_count >= 3

    def test_list_artifacts(self, tmp_path):
        """Test the _list_artifacts helper function."""
        task_dir: Path = tmp_path
        json_dir = task_dir / "json"
        text_dir = task_dir / "text"

        json_dir.mkdir()
        text_dir.mkdir()

        (json_dir / "test_json_artifact.json").write_text('{"test": true}')
        (text_dir / "test_text_artifact.txt").write_text("Test content")
        (task_dir / "root_json_artifact.json").write_text('{"root": true}')
        (task_dir / "root_text_artifact.txt").write_text("Root content")

        artifacts = _list_artifacts(task_dir)

        assert len(artifacts) == 4
        assert "test_json_artifact" in artifacts
        assert artifacts["test_json_artifact"]["type"] == "json"
        assert "test_text_artifact" in artifacts
        assert artifacts["test_text_artifact"]["type"] == "text"
        assert "root_json_artifact" in artifacts
        assert artifacts["root_json_artifact"]["type"] == "json"
        assert "root_text_artifact" in artifacts
        assert artifacts["root_text_artifact"]["type"] == "text"
