"""Pipeline-related resources for the MCP server."""

import yaml
import json
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.resources import FunctionResource
from pydantic.networks import AnyUrl

from src.core.dependency_container import DependencyContainer


# Handler function for listing pipelines
def list_pipelines_handler(ctx: Context) -> str:
    """List all available pipelines.
    
    Returns:
        str: JSON string containing pipeline information
    """
    praxis_ctx = ctx.request_context.lifespan_context
    container = praxis_ctx.container
    pipeline_registry = container.get_pipeline_registry()
    pipelines = pipeline_registry.get_all()
    result = []
    for pipeline_id, pipeline in pipelines.items():
        result.append({
            "id": pipeline_id,
            "name": pipeline.name,
            "description": pipeline.description,
            "param_count": len(pipeline.params)
        })
    return json.dumps(result)


def register_pipeline_resources(server: FastMCP) -> None:
    """Register all pipeline-related resources with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    
    # Register pipelines://list directly using FunctionResource
    server.add_resource(
        FunctionResource(
            uri=AnyUrl("pipelines://list"),
            name="list_available_pipelines",
            description="Lists all available pipelines and their basic information.",
            mime_type="application/json",
            fn=list_pipelines_handler
        )
    )
    
    # Wrapper for get_pipeline that the decorator sees, matching URI params
    @server.resource("pipeline://{pipeline_id}", name="get_pipeline_details", description="Retrieves detailed information for a specific pipeline.", mime_type="application/x-yaml")
    def get_pipeline_wrapper(pipeline_id: str) -> str: 
        # Retrieve context from the server instance INSIDE the call
        # This assumes FastMCP server instance is the 'server' passed to register_pipeline_resources
        # and that get_context() works correctly when this wrapper is invoked.
        mcp_context = server.get_context()
        return get_pipeline_actual_handler(mcp_context, pipeline_id)

# Actual handler function for getting a specific pipeline
def get_pipeline_actual_handler(ctx: Context, pipeline_id: str) -> str:
    """Get detailed information about a specific pipeline.
    
    Args:
        pipeline_id: ID of the pipeline to retrieve
        
    Returns:
        str: YAML string representation of the pipeline
        
    Raises:
        ValueError: If the pipeline is not found
    """
    praxis_ctx = ctx.request_context.lifespan_context
    container = praxis_ctx.container
    pipeline_registry = container.get_pipeline_registry()
    pipeline = pipeline_registry.get(pipeline_id)
    if not pipeline:
        raise ValueError(f"Pipeline '{pipeline_id}' not found")
    
    pipeline_dict = {
        "id": pipeline.id,
        "name": pipeline.name,
        "description": pipeline.description,
        "params": [
            {
                "name": param.name,
                "required": param.required,
                "description": param.description,
                "type": param.type,
                "default": param.default
            }
            for param in pipeline.params
        ],
        "steps": [
            {
                "name": step.name,
                "plugin": step.plugin,
                "depends_on": step.depends_on,
                "fail_on_error": step.fail_on_error,
                "config": step.config
            }
            for step in pipeline.steps
        ]
    }
    return yaml.dump(pipeline_dict) 