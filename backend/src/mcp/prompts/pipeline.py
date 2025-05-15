"""Pipeline-related prompts for the MCP server."""

from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.prompts import base

from src.core.dependency_container import DependencyContainer


def register_pipeline_prompts(server: FastMCP) -> None:
    """Register all pipeline-related prompts with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.prompt()
    async def pipeline_parameters(ctx: Context, pipeline_id: str) -> List[base.Message]:
        """Generate a prompt to guide providing parameters for a pipeline.
        
        Args:
            pipeline_id: ID of the pipeline
            
        Returns:
            List[base.Message]: List of prompt messages
            
        Raises:
            ValueError: If the pipeline is not found
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx.container
        
        # Get the pipeline registry
        pipeline_registry = container.get_pipeline_registry()
        
        # Get the pipeline
        pipeline = pipeline_registry.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline '{pipeline_id}' not found")
        
        # Build parameter descriptions
        param_descriptions = []
        for param in pipeline.params:
            required_str = " (Required)" if param.required else " (Optional)"
            default_str = f", default: {param.default}" if param.default else ""
            param_descriptions.append(f"- {param.name}{required_str}: {param.description}{default_str}")
        
        # Build step descriptions
        step_descriptions = []
        for step in pipeline.steps:
            step_descriptions.append(f"- {step.name}: Uses the '{step.plugin}' plugin")
        
        # Build the prompt
        return [
            base.SystemMessage(
                f"You are assisting with executing the '{pipeline.name}' pipeline. "
                f"Please provide the required parameters to run this pipeline successfully."
            ),
            base.UserMessage(
                f"# {pipeline.name}\n"
                f"\n"
                f"{pipeline.description}\n"
                f"\n"
                f"## Parameters\n"
                f"\n"
                f"{''.join(param_descriptions)}\n"
                f"\n"
                f"## Pipeline Steps\n"
                f"\n"
                f"{''.join(step_descriptions)}\n"
                f"\n"
                f"Please provide values for the required parameters to run this pipeline."
            ),
            base.AssistantMessage(
                "I'll help you run this pipeline. Let's provide the necessary parameters:"
            )
        ] 