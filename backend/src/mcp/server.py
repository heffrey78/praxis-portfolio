"""MCP server implementation for Praxis."""

import asyncio
import logging
from typing import Optional, Dict, Any, List, Set, Tuple
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path

try:
    from mcp.server.fastmcp import FastMCP, Context
    from mcp import ClientSession, StdioServerParameters
except ImportError:
    raise ImportError(
        "MCP SDK not found. Please install it with 'pip install mcp[cli]' or 'pdm add mcp[cli]'"
    )

from src.core.dependency_container import DependencyContainer
from mcp.server.fastmcp.utilities.logging import get_logger
from src.core.context import PipelineContext
from pydantic import AnyUrl

logger = get_logger(__name__)

class PraxisContext:
    """Context object for the Praxis MCP server."""
    
    def __init__(self, container: DependencyContainer):
        """Initialize the Praxis context.
        
        Args:
            container: The Praxis dependency container
        """
        self.container = container


@asynccontextmanager
async def praxis_lifespan(server: FastMCP) -> AsyncIterator[PraxisContext]:
    """Initialize and clean up Praxis resources.
    
    Args:
        server: The MCP server instance
        
    Yields:
        PraxisContext: The Praxis context object
    """
    # Create the Praxis dependency container
    container = DependencyContainer()
    
    try:
        # Yield the context to the server
        yield PraxisContext(container)
    finally:
        # Clean up resources if needed
        # This is where we would close any open connections, etc.
        pass


def create_server(**settings: Any) -> FastMCP:
    """Create and configure the MCP server instance.

    Args:
        **settings: Settings to pass to the FastMCP constructor.

    Returns:
        FastMCP: The configured server instance.
    """
    container = DependencyContainer()

    @asynccontextmanager
    async def lifespan(app: FastMCP):
        print("Praxis MCP Server Lifespan: Startup")
        # Make the container available in the lifespan context
        # This allows access to it in resources/tools via ctx.request_context.lifespan_context.container
        praxis_pipeline_context = PipelineContext(task_id="mcp_server_lifespan", artifact_manager=container.get_artifact_manager())
        praxis_pipeline_context.set_container(container)
        yield {"container": container, "praxis_pipeline_context": praxis_pipeline_context}
        print("Praxis MCP Server Lifespan: Shutdown")

    # Combine lifespan with other settings passed
    combined_settings = {"lifespan": lifespan, **settings}

    server = FastMCP(
        name="PraxisMCPServer",
        instructions="This server exposes Praxis pipeline functionalities via MCP.",
        **combined_settings
    )
    
    # Register resources, tools, and prompts
    _register_resources(server)
    _register_tools(server)
    _register_prompts(server)
    
    return server


def _register_resources(server: FastMCP) -> None:
    """Register all MCP resources.
    
    Args:
        server: The MCP server instance
    """
    # Import resource handlers
    from .resources.pipelines import register_pipeline_resources
    from .resources.plugins import register_plugin_resources
    from .resources.tasks import register_task_resources
    
    # Register all resources
    register_pipeline_resources(server)
    register_plugin_resources(server)
    register_task_resources(server)


def _register_tools(server: FastMCP) -> None:
    """Register all MCP tools.
    
    Args:
        server: The MCP server instance
    """
    # Import tool handlers
    from .tools.pipeline import register_pipeline_tools
    from .tools.plugin import register_plugin_tools
    from .tools.task import register_task_tools
    
    # Register all tools
    register_pipeline_tools(server)
    register_plugin_tools(server)
    register_task_tools(server)


def _register_prompts(server: FastMCP) -> None:
    """Register all MCP prompts.
    
    Args:
        server: The MCP server instance
    """
    # Import prompt handlers
    from .prompts.pipeline import register_pipeline_prompts
    from .prompts.plugin import register_plugin_prompts
    from .prompts.task import register_task_prompts
    
    # Register all prompts
    register_pipeline_prompts(server)
    register_plugin_prompts(server)
    register_task_prompts(server)


if __name__ == "__main__":
    # Create and run the server
    server = create_server()
    server.run() 