"""Type definitions for MCP server components."""

from typing import TypedDict

from mcp.server.fastmcp import Context as MCPContext
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer


class PraxisContextData(TypedDict):
    """Type definition for the Praxis context data."""

    container: DependencyContainer
    praxis_pipeline_context: PipelineContext


# For now, just use the base MCPContext type
# The MCP library's Context type doesn't support type parameters as expected
PraxisContext = MCPContext
