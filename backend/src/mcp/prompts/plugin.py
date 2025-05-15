"""Plugin-related prompts for the MCP server."""

from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP, Context
from mcp.server.fastmcp.prompts import base

from src.core.dependency_container import DependencyContainer


def register_plugin_prompts(server: FastMCP) -> None:
    """Register all plugin-related prompts with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.prompt()
    async def plugin_parameters(ctx: Context, plugin_id: str) -> List[base.Message]:
        """Generate a prompt to guide providing parameters for a plugin.
        
        Args:
            plugin_id: ID of the plugin
            
        Returns:
            List[base.Message]: List of prompt messages
            
        Raises:
            ValueError: If the plugin is not found
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx.container
        
        # Get the step registry
        step_registry = container.get_step_registry()
        
        # Get the plugin
        try:
            plugin_class = step_registry.get_plugin_class(plugin_id)
        except Exception as e:
            raise ValueError(f"Plugin '{plugin_id}' not found: {str(e)}")
        
        # Get plugin name and description
        plugin_name = getattr(plugin_class, "NAME", plugin_id)
        plugin_description = getattr(plugin_class, "DESCRIPTION", "No description provided")
        
        # Build parameter information
        param_info = []
        
        try:
            # Try modern plugin pattern first
            if hasattr(plugin_class, "input") and hasattr(plugin_class.input, "__fields__"):
                for field_name, field in plugin_class.input.__fields__.items():
                    required_str = " (Required)" if field.required else " (Optional)"
                    description = field.field_info.description or f"Parameter {field_name}"
                    param_info.append(f"- {field_name}{required_str}: {description}")
            # Then try legacy pattern
            elif hasattr(plugin_class, "requirements"):
                for req in plugin_class.requirements:
                    param_info.append(f"- {req} (Required): Required input parameter")
        except Exception:
            # Fallback to basic information
            param_info.append("Parameters could not be determined automatically.")
            param_info.append("Please check the plugin documentation or provide standard parameters.")
        
        # Get input/output types
        input_types = []
        output_types = []
        
        try:
            # Try modern plugin pattern
            if hasattr(plugin_class, "input") and hasattr(plugin_class.input, "Config"):
                input_types = getattr(plugin_class.input.Config, "input_types", [])
            
            if hasattr(plugin_class, "output") and hasattr(plugin_class.output, "Config"):
                output_types = getattr(plugin_class.output.Config, "output_types", [])
        except Exception:
            # Try legacy plugin pattern
            input_types = getattr(plugin_class, "INPUT_TYPES", [])
            output_types = getattr(plugin_class, "OUTPUT_TYPES", [])
        
        # Build messages
        system_message = base.UserMessage(
            f"You are assisting with running the '{plugin_name}' plugin. "
            f"Please provide the required parameters to execute this plugin successfully."
        )
        
        user_message = base.UserMessage(
            f"# {plugin_name}\n"
            f"\n"
            f"{plugin_description}\n"
            f"\n"
            f"## Input Types\n"
            f"\n"
            f"{', '.join(input_types) if input_types else 'No specific input types specified'}\n"
            f"\n"
            f"## Parameters\n"
            f"\n"
            f"{''.join(param_info)}\n"
            f"\n"
            f"## Output Types\n"
            f"\n"
            f"{', '.join(output_types) if output_types else 'No specific output types specified'}\n"
            f"\n"
            f"Please provide values for the required parameters to run this plugin."
        )
        
        assistant_message = base.AssistantMessage(
            "I'll help you run this plugin. Let's provide the necessary parameters:"
        )
        
        return [system_message, user_message, assistant_message] 