"""Plugin-related resources for the MCP server."""

import json
from typing import TYPE_CHECKING, Any, Dict

from mcp.server.fastmcp import FastMCP

if TYPE_CHECKING:
    from mcp.server.fastmcp import Context


def register_plugin_resources(server: FastMCP) -> None:
    """Register all plugin-related resources with the MCP server.

    Args:
        server: The MCP server instance
    """

    @server.resource("plugins://list")
    def list_plugins() -> str:
        """List all available plugins.

        Returns:
            str: JSON string containing plugin information
        """
        ctx: Context = server.get_context()
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx["container"]

        # Get the plugin service (which includes both internal and external plugins)
        plugin_service = container.get_plugin_service()

        # Get all plugin info using the same method as GraphQL
        plugin_infos = plugin_service.get_all_plugin_info()

        # Format for response, filtering out pipeline plugins to match CLI behavior
        result = []
        for plugin_info in plugin_infos:
            # Skip pipeline plugins (they start with "pipeline_")
            if plugin_info.id.startswith("pipeline_"):
                continue

            result.append(
                {
                    "id": plugin_info.id,
                    "name": plugin_info.name,
                    "version": plugin_info.version,
                    "description": plugin_info.description,
                    "type": plugin_info.type,
                    "input_types": [
                        {
                            "name": t.name,
                            "type": t.type,
                            "description": t.description,
                        }
                        for t in plugin_info.input_types
                    ],
                    "output_types": [
                        {
                            "name": t.name,
                            "type": t.type,
                            "description": t.description,
                        }
                        for t in plugin_info.output_types
                    ],
                }
            )

        return json.dumps(result)

    @server.resource("plugin://{plugin_id}")
    def get_plugin(plugin_id: str) -> str:
        """Get detailed information about a specific plugin.

        Args:
            plugin_id: ID of the plugin to retrieve

        Returns:
            str: JSON string containing plugin details

        Raises:
            ValueError: If the plugin is not found
        """
        ctx: Context = server.get_context()
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx["container"]

        # Get the plugin service (which includes both internal and external plugins)
        plugin_service = container.get_plugin_service()

        # Get plugin info using the same method as GraphQL
        plugin_info = plugin_service.get_plugin_info_by_id(plugin_id)
        if plugin_info is None:
            raise ValueError(f"Plugin '{plugin_id}' not found")

        # Build plugin information
        result: Dict[str, Any] = {
            "id": plugin_info.id,
            "name": plugin_info.name,
            "version": plugin_info.version,
            "description": plugin_info.description,
            "type": plugin_info.type,
            "input_types": [
                {
                    "name": t.name,
                    "type": t.type,
                    "description": t.description,
                    "json_schema": json.loads(t.json_schema) if t.json_schema else None,
                }
                for t in plugin_info.input_types
            ],
            "output_types": [
                {
                    "name": t.name,
                    "type": t.type,
                    "description": t.description,
                    "json_schema": json.loads(t.json_schema) if t.json_schema else None,
                }
                for t in plugin_info.output_types
            ],
            "config_fields": [
                {
                    "name": f.name,
                    "type": f.type,
                    "required": f.required,
                    "description": f.description,
                    "default_value": f.default_value,
                }
                for f in plugin_info.config_fields
            ],
        }

        return json.dumps(result)
