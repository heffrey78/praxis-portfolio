"""MCP server implementation for Praxis."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Dict

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    raise ImportError(
        "MCP SDK not found. Please install it with 'pip install mcp[cli]' or 'pdm add mcp[cli]'"
    ) from None

from mcp.server.fastmcp.utilities.logging import get_logger
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer

logger = get_logger(__name__)


class PraxisContext:
    """Context object for the Praxis MCP server."""

    def __init__(self, container: DependencyContainer) -> None:
        """Initialize the Praxis context.

        Args:
            container: The Praxis dependency container
        """
        self.container = container


@asynccontextmanager
async def praxis_lifespan(server: Any) -> AsyncIterator[PraxisContext]:
    """Initialize and clean up Praxis resources.

    Args:
        server: The MCP server instance

    Yields:
        PraxisContext: The Praxis context object
    """
    # server parameter is required by MCP framework but not used here
    _ = server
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
    # Add CORS configuration for MCP Inspector
    cors_config: Dict[str, Any] = {
        "allow_origins": ["http://localhost:6274", "https://inspector.mcpapi.dev"],
        "allow_methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["*"],
        "allow_credentials": True,
    }

    container = DependencyContainer()

    @asynccontextmanager
    async def lifespan(server: Any) -> AsyncIterator[dict[str, Any]]:  # noqa: ARG001
        logger.info("Praxis MCP Server Lifespan: Startup")

        # Access host, port, and sse_path from the 'settings' dictionary
        # captured from the enclosing scope of 'create_server'.
        host = settings.get("host", "127.0.0.1")
        port = settings.get("port", 8080)

        # Security check: warn if binding to all interfaces
        if host == "0.0.0.0":  # nosec B104 - This is a security check, not a binding
            logger.warning(
                "⚠️  WARNING: Server is binding to all interfaces (0.0.0.0). "
                "This may expose the server to external networks. "
                "Consider using 127.0.0.1 for local development."
            )
        sse_path = settings.get(
            "sse_path", "/sse"
        )  # Default to FastMCP's typical if not in settings
        settings.get("mount_path", "/mcp")  # From CLI args, defaults to /mcp

        logger.info("\n--- MCP Inspector Connection Details ---")
        logger.info("Praxis MCP Server running on: http://%s:%s", host, port)
        logger.info("MCP Inspector UI is usually at: http://localhost:6274")
        logger.info("Connect to this server from the MCP Inspector using:")

        logger.info("\n  Using SSE (Server-Sent Events):")
        logger.info("    Transport Type: SSE")
        logger.info("    URL: http://%s:%s%s", host, port, sse_path)

        logger.info("\n  Using Streamable HTTP:")
        logger.info("    Transport Type: streamable-http")
        logger.info("    URL: http://%s:%s", host, port)
        logger.info(
            "    (Endpoints like /tools/list, /prompts/call are relative to this base URL)"
        )

        logger.info("\n  Using STDIO (Standard Input/Output):")
        logger.info(
            "    This is typically used when running 'pdm run mcp' directly or with '--transport stdio'."
        )
        logger.info("    Use MCP Inspector's CLI mode with your server command:")
        logger.info(
            "    Example: npx @modelcontextprotocol/inspector --cli pdm run mcp -- --transport stdio"
        )
        logger.info(
            "    If you start with HTTP mode (e.g. pdm run mcp -- --transport sse --port 8080), use those details above."
        )
        logger.info(
            "    (Your server command and its arguments should follow 'npx ... --cli ... --')"
        )
        logger.info("--- End MCP Inspector Connection Details ---\n")

        # Pre-load plugin information to prevent race conditions
        plugin_service = container.get_plugin_service()
        try:
            logger.info("Pre-loading all plugin information...")
            all_plugin_info = (
                plugin_service.get_all_plugin_info()
            )  # This populates the cache
            logger.info(
                "Successfully pre-loaded information for %d plugins.",
                len(all_plugin_info),
            )
        except Exception as e:
            logger.error(
                "Error pre-loading plugin information during MCP server startup: %s",
                e,
            )
            # Depending on severity, you might want to re-raise or handle differently
            # For now, just log it and continue, though it might lead to issues later.

        # Make the container available in the lifespan context
        praxis_pipeline_context = PipelineContext(
            task_id="mcp_server_lifespan",
            artifact_manager=container.get_artifact_manager(),
        )
        praxis_pipeline_context.set_container(container)
        yield {
            "container": container,
            "praxis_pipeline_context": praxis_pipeline_context,
        }
        logger.info("Praxis MCP Server Lifespan: Shutdown")

    # Combine lifespan with other settings passed
    combined_settings: Dict[str, Any] = {
        "lifespan": lifespan,
        "cors": cors_config,
        **settings,
    }

    server = FastMCP(
        name="PraxisMCPServer",
        instructions="This server exposes Praxis pipeline functionalities via MCP.",
        **combined_settings,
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
