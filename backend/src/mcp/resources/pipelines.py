"""Pipeline-related resources for the MCP server."""

import yaml
import json
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.resources import FunctionResource
from pydantic.networks import AnyUrl

from src.core.dependency_container import DependencyContainer


# Actual handler function for getting a specific pipeline needs to be defined before register_pipeline_resources
# if get_pipeline_wrapper (defined inside register_pipeline_resources) is to call it.
# Or, it also needs to be defined inside register_pipeline_resources if it needs access to 'server' for context.
# Let's define it to take ctx, and the wrapper will fetch and pass it.

def get_pipeline_actual_handler(ctx: Context, pipeline_id: str) -> str:
    """Get detailed information about a specific pipeline.
    
    Args:
        ctx: The MCP Context.
        pipeline_id: ID of the pipeline to retrieve
        
    Returns:
        str: YAML string representation of the pipeline
        
    Raises:
        ValueError: If the pipeline is not found
    """
    praxis_ctx = ctx.request_context.lifespan_context
    container = praxis_ctx['container'] # Use dictionary access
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


def register_pipeline_resources(server: FastMCP) -> None:
    """Register all pipeline-related resources with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    
    # Handler function for listing pipelines - defined inside to capture 'server'
    @server.resource("pipelines://list", name="list_available_pipelines", description="Lists all available pipelines and their basic information.", mime_type="application/json")
    def list_pipelines_handler() -> str:
        """List all available pipelines.
        
        Returns:
            str: JSON string containing pipeline information
        """
        ctx: Context = server.get_context() # Manually fetch context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container'] # Use dictionary access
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

    @server.resource("pipelines://yaml", mime_type="application/x-yaml")
    def list_pipelines_yaml_handler() -> str:
        ctx: Context = server.get_context()
        container = ctx.request_context.lifespan_context['container']
        registry = container.get_pipeline_registry()
        pipelines = [p.to_dict() for p in registry.get_all().values()]
        return yaml.dump(pipelines)

    # Wrapper for get_pipeline that the decorator sees, matching URI params
    @server.resource("pipeline://{pipeline_id}", name="get_pipeline_details", description="Retrieves detailed information for a specific pipeline.", mime_type="application/x-yaml")
    def get_pipeline_wrapper(pipeline_id: str) -> str: 
        mcp_context: Context = server.get_context() # Fetch context here
        return get_pipeline_actual_handler(mcp_context, pipeline_id) # Pass it to actual handler

# Ensure imports for DependencyContainer are present at the top of the file
# from src.core.dependency_container import DependencyContainer (if not already there) 