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
        
        # Access host, port, and sse_path from the 'settings' dictionary
        # captured from the enclosing scope of 'create_server'.
        host = settings.get("host", "127.0.0.1")
        port = settings.get("port", 8080)
        sse_path = settings.get("sse_path", "/sse") # Default to FastMCP's typical if not in settings
        mount_path_arg = settings.get("mount_path", "/mcp") # From CLI args, defaults to /mcp

        print("\n--- MCP Inspector Connection Details ---")
        print(f"Praxis MCP Server running on: http://{host}:{port}")
        print(f"MCP Inspector UI is usually at: http://localhost:6274")
        print("Connect to this server from the MCP Inspector using:")

        print("\n  Using SSE (Server-Sent Events):")
        print(f"    Transport Type: SSE")
        print(f"    URL: http://{host}:{port}{sse_path}") # sse_path is args.mount_path or its default

        print("\n  Using Streamable HTTP:")
        print(f"    Transport Type: streamable-http")
        # For streamable-http, the MCP Inspector will connect to the base URL.
        # The actual tool/prompt paths are relative to this.
        # The `mount_path` from CLI args is more relevant for the default SSE path if not specified,
        # or if we had a global prefix for all HTTP routes, but FastMCP handles routes specifically.
        print(f"    URL: http://{host}:{port}")
        print(f"    (Endpoints like /tools/list, /prompts/call are relative to this base URL)")

        print("\n  Using STDIO (Standard Input/Output):")
        print(f"    This is typically used when running 'pdm run mcp' directly or with '--transport stdio'.")
        print(f"    Use MCP Inspector's CLI mode with your server command:")
        # Construct the example command. Note: pdm run mcp itself will pass --transport stdio if no other http transport is chosen
        # So the user command is `pdm run mcp` (which implies stdio if http args missing) or `pdm run mcp -- --transport stdio` for explicit.
        print(f"    Example: npx @modelcontextprotocol/inspector --cli pdm run mcp -- --transport stdio")
        print(f"    If you start with HTTP mode (e.g. pdm run mcp -- --transport sse --port 8080), use those details above.")
        print(f"    (Your server command and its arguments should follow 'npx ... --cli ... --')")
        print("--- End MCP Inspector Connection Details ---\n")

        # Pre-load plugin information to prevent race conditions
        plugin_service = container.get_plugin_service()
        try:
            print("Pre-loading all plugin information...")
            all_plugin_info = plugin_service.get_all_plugin_info() # This populates the cache
            print(f"Successfully pre-loaded information for {len(all_plugin_info)} plugins.")
        except Exception as e:
            print(f"Error pre-loading plugin information during MCP server startup: {e}")
            # Depending on severity, you might want to re-raise or handle differently
            # For now, just log it and continue, though it might lead to issues later.

        # Make the container available in the lifespan context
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