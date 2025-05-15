"""Unit tests for MCP server resources.

This module contains tests for the MCP server resource handlers, focusing on:
- Pipeline resources
- Plugin resources
- Task resources
"""

import unittest
import json
import pytest
from unittest.mock import patch, MagicMock, mock_open
from pathlib import Path
from starlette.requests import Request
from starlette.responses import PlainTextResponse, StreamingResponse

from src.mcp.resources.pipelines import register_pipeline_resources, get_pipeline_actual_handler, list_pipelines_handler, FunctionResource
from src.mcp.resources.plugins import register_plugin_resources
from src.mcp.resources.tasks import register_task_resources, _list_artifacts
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition
from mcp.server.fastmcp.server import Context, FastMCP
from mcp.server.fastmcp.resources import Resource
from mcp.server.fastmcp.exceptions import ResourceError
from mcp.server.lowlevel.server import Server as MCPServer


class TestPipelineResources:
    """Tests for pipeline-related resources."""
    
    @pytest.fixture
    def mock_fastmcp(self):
        """Create a mock FastMCP instance."""
        server = MagicMock()
        # Ensure the .resource attribute is a mock that can track calls
        server.resource = MagicMock(return_value=MagicMock()) 
        return server
    
    @pytest.fixture
    def mock_context(self):
        """Create a mock Context with lifespan_context."""
        context = MagicMock()
        praxis_ctx = MagicMock()
        container = MagicMock(spec=DependencyContainer)
        
        context.request_context.lifespan_context = praxis_ctx
        praxis_ctx.container = container
        
        pipeline_registry = MagicMock()
        container.get_pipeline_registry.return_value = pipeline_registry
        
        return context, container, pipeline_registry
    
    def test_register_pipeline_resources(self, mock_fastmcp):
        """Test that pipeline resources are registered correctly."""
        register_pipeline_resources(mock_fastmcp)
        
        # Check for pipelines://list (now using add_resource with FunctionResource)
        # We need to assert that add_resource was called and inspect its argument.
        # This is a bit more involved than just checking the URI.
        # We'll check if add_resource was called at least once.
        mock_fastmcp.add_resource.assert_called() 
        
        # Find the call that has a FunctionResource with uri "pipelines://list"
        found_list_pipelines_resource = False
        for call_args in mock_fastmcp.add_resource.call_args_list:
            args, kwargs = call_args
            if args and isinstance(args[0], FunctionResource):
                resource_arg = args[0]
                if str(resource_arg.uri) == "pipelines://list":
                    found_list_pipelines_resource = True
                    # Optionally, assert other properties of the FunctionResource
                    assert resource_arg.name == "list_available_pipelines"
                    assert resource_arg.mime_type == "application/json"
                    assert callable(resource_arg.fn) 
                    break
        assert found_list_pipelines_resource, "FunctionResource for 'pipelines://list' not added via add_resource"

        # Check for pipeline://{pipeline_id} (still using @server.resource decorator)
        mock_fastmcp.resource.assert_any_call("pipeline://{pipeline_id}", name="get_pipeline_details", description="Retrieves detailed information for a specific pipeline.", mime_type="application/x-yaml")

    @patch("src.mcp.resources.pipelines.get_pipeline_actual_handler")
    def test_get_pipeline_wrapper(self, mock_get_pipeline_actual_handler, mock_fastmcp):
        """Test the get_pipeline_wrapper correctly calls the actual handler."""
        # Setup mock for FastMCP server instance
        # In the actual code, 'server' inside get_pipeline_wrapper refers to the FastMCP instance
        # passed to register_pipeline_resources. So, we need mock_fastmcp to be that instance.
        
        # Capture the get_pipeline_wrapper function
        captured_handlers = {}
        def mock_decorator_factory_for_get(path, *args, **kwargs): # handles kwargs
            def decorator(func):
                captured_handlers[path] = func
                return func
            return decorator
        
        mock_fastmcp.resource.side_effect = mock_decorator_factory_for_get
        register_pipeline_resources(mock_fastmcp) # This will register get_pipeline_wrapper
        
        wrapper_func = captured_handlers.get("pipeline://{pipeline_id}")
        assert wrapper_func is not None, "get_pipeline_wrapper was not captured"

        mock_mcp_ctx = MagicMock(spec=Context)
        mock_fastmcp.get_context.return_value = mock_mcp_ctx
        
        mock_get_pipeline_actual_handler.return_value = "mocked yaml output"
        
        pipeline_id_to_test = "test_pipe"
        result = wrapper_func(pipeline_id_to_test) # Call the captured wrapper

        # Assert that server.get_context() was called by the wrapper
        mock_fastmcp.get_context.assert_called_once()
        # Assert that the actual handler was called with the context from get_context and pipeline_id
        mock_get_pipeline_actual_handler.assert_called_once_with(mock_mcp_ctx, pipeline_id_to_test)
        assert result == "mocked yaml output"

    def test_list_pipelines_handler_content(self, mock_fastmcp, mock_context):
        """Test the list_pipelines_handler content generation."""
        context_obj, container, pipeline_registry = mock_context
        
        mock_pipeline1 = MagicMock()
        mock_pipeline1.name = "Test Pipeline 1"
        mock_pipeline1.description = "A test pipeline 1"
        mock_pipeline1.params = []
        
        mock_pipeline2 = MagicMock()
        mock_pipeline2.name = "Test Pipeline 2"
        mock_pipeline2.description = "A test pipeline 2"
        mock_pipeline2.params = [MagicMock(), MagicMock()] # 2 params

        pipeline_registry.get_all.return_value = {
            "pipe1": mock_pipeline1,
            "pipe2": mock_pipeline2
        }
        
        # Directly test the list_pipelines_handler function
        result_json = list_pipelines_handler(context_obj)
        result_data = json.loads(result_json)
        
        expected_data = [
            {
                "id": "pipe1",
                "name": "Test Pipeline 1",
                "description": "A test pipeline 1",
                "param_count": 0
            },
            {
                "id": "pipe2",
                "name": "Test Pipeline 2",
                "description": "A test pipeline 2",
                "param_count": 2
            }
        ]
        assert sorted(result_data, key=lambda x: x['id']) == sorted(expected_data, key=lambda x: x['id'])

    @patch("src.mcp.resources.pipelines.yaml.dump")
    def test_get_pipeline_actual_handler_content(self, mock_yaml_dump, mock_fastmcp, mock_context):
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
                {"name": "param1", "required": True, "description": "desc1", "type": "string", "default": None},
                {"name": "param2", "required": False, "description": "desc2", "type": "integer", "default": 123}
            ],
            "steps": [
                {"name": "step1", "plugin": "pluginA", "depends_on": [], "fail_on_error": True, "config": {}},
                {"name": "step2", "plugin": "pluginB", "depends_on": ["step1"], "fail_on_error": False, "config": {"key": "value"}}
            ]
        }
        mock_yaml_dump.assert_called_once_with(expected_dict_to_dump)

    def test_get_pipeline_actual_handler_not_found(self, mock_fastmcp, mock_context):
        """Test get_pipeline_actual_handler when a pipeline is not found."""
        context_obj, container, pipeline_registry = mock_context
        pipeline_registry.get.return_value = None
        
        with pytest.raises(ValueError, match="Pipeline 'nonexistent_pipe' not found"):
            get_pipeline_actual_handler(context_obj, "nonexistent_pipe")


class TestPluginResources:
    """Tests for plugin-related resources."""
    
    @pytest.fixture
    def mock_fastmcp(self):
        server = MagicMock()
        server.resource = MagicMock(return_value=MagicMock())
        return server
    
    # mock_context fixture can be reused or specialized if needed
    @pytest.fixture
    def mock_plugin_context(self, mock_context): # Using mock_context as a base
        context_obj, container, _ = mock_context # We don't need pipeline_registry here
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
    
    @pytest.fixture
    def mock_fastmcp(self):
        server = MagicMock()
        server.resource = MagicMock(return_value=MagicMock())
        return server

    @pytest.fixture
    def mock_task_context(self, mock_context): # Using mock_context as a base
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
        (text_dir / "test_text_artifact.txt").write_text('Test content')
        (task_dir / "root_json_artifact.json").write_text('{"root": true}')
        (task_dir / "root_text_artifact.txt").write_text('Root content')
        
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