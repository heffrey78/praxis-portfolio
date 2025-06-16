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

        # Get the step registry
        step_registry = container.get_step_registry()

        # Get all plugins
        plugin_names = list(step_registry._plugin_info.keys())

        # Format for response
        result = []
        for plugin_name in plugin_names:
            try:
                plugin_class = step_registry.get_plugin_class(plugin_name)
                plugin_info = {
                    "id": plugin_name,
                    "name": getattr(plugin_class, "NAME", plugin_name),
                    "version": getattr(plugin_class, "VERSION", "0.0.0"),
                    "description": getattr(
                        plugin_class, "DESCRIPTION", "No description provided"
                    ),
                }

                # Try to get input/output types
                try:
                    # Modern plugin pattern
                    if hasattr(plugin_class, "input") and hasattr(
                        plugin_class.input, "Config"
                    ):
                        plugin_info["input_types"] = getattr(
                            plugin_class.input.Config, "input_types", []
                        )

                    if hasattr(plugin_class, "output") and hasattr(
                        plugin_class.output, "Config"
                    ):
                        plugin_info["output_types"] = getattr(
                            plugin_class.output.Config, "output_types", []
                        )
                except Exception:
                    # Plugin pattern fallback
                    plugin_info["input_types"] = getattr(
                        plugin_class, "INPUT_TYPES", []
                    )
                    plugin_info["output_types"] = getattr(
                        plugin_class, "OUTPUT_TYPES", []
                    )

                result.append(plugin_info)
            except Exception as e:
                # Skip problematic plugins
                result.append(
                    {
                        "id": plugin_name,
                        "name": plugin_name,
                        "description": f"Error loading plugin: {str(e)}",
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

        # Get the step registry
        step_registry = container.get_step_registry()

        # Check if plugin exists
        try:
            plugin_class = step_registry.get_plugin_class(plugin_id)
        except Exception as e:
            raise ValueError(f"Plugin '{plugin_id}' not found: {str(e)}") from e

        # Build plugin information
        plugin_info: Dict[str, Any] = {
            "id": plugin_id,
            "name": getattr(plugin_class, "NAME", plugin_id),
            "version": getattr(plugin_class, "VERSION", "0.0.0"),
            "description": getattr(
                plugin_class, "DESCRIPTION", "No description provided"
            ),
            "requirements": getattr(plugin_class, "requirements", []),
            "outputs": getattr(plugin_class, "outputs", []),
        }

        # Try to get input/output types and their descriptions
        try:
            # Modern plugin pattern
            if hasattr(plugin_class, "input") and hasattr(plugin_class.input, "Config"):
                plugin_info["input_types"] = getattr(
                    plugin_class.input.Config, "input_types", []
                )
                plugin_info["input_descriptions"] = getattr(
                    plugin_class.input.Config, "input_descriptions", {}
                )

            if hasattr(plugin_class, "output") and hasattr(
                plugin_class.output, "Config"
            ):
                plugin_info["output_types"] = getattr(
                    plugin_class.output.Config, "output_types", []
                )
                plugin_info["output_descriptions"] = getattr(
                    plugin_class.output.Config, "output_descriptions", {}
                )

            # Try to extract parameter information from input model
            if hasattr(plugin_class, "input"):
                plugin_info["parameters"] = {}
                for field_name, field in plugin_class.input.__fields__.items():
                    plugin_info["parameters"][field_name] = {
                        "type": str(field.type_),
                        "description": field.field_info.description
                        or f"Parameter {field_name}",
                        "required": field.required,
                    }
        except Exception:
            # Plugin pattern fallback
            plugin_info["input_types"] = getattr(plugin_class, "INPUT_TYPES", [])
            plugin_info["output_types"] = getattr(plugin_class, "OUTPUT_TYPES", [])
            plugin_info["type_descriptions"] = getattr(
                plugin_class, "TYPE_DESCRIPTIONS", {}
            )

        return json.dumps(plugin_info)
