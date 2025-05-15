"""Plugin-related tools for the MCP server."""

import asyncio
import tempfile
from typing import Any, Dict, List, Optional
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Context

from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext


def register_plugin_tools(server: FastMCP) -> None:
    """Register all plugin-related tools with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.tool()
    async def run_plugin(ctx: Context, plugin_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Run a plugin with the specified parameters.
        
        Args:
            plugin_id: ID of the plugin to run
            params: Parameters for the plugin
            
        Returns:
            Dict[str, Any]: Plugin execution results
            
        Raises:
            ValueError: If the plugin is not found or parameters are invalid
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the step registry
        step_registry = container.get_step_registry()
        
        # Check if plugin exists
        try:
            plugin_class = step_registry.get_plugin_class(plugin_id)
            plugin = await step_registry.getPlugin(plugin_id)
        except Exception as e:
            raise ValueError(f"Plugin '{plugin_id}' not found or could not be instantiated: {str(e)}")
        
        # Create a temporary task ID for this plugin execution
        # This uses the current timestamp + plugin name as a prefix for better identification
        import time
        temp_task_id = f"plugin_{plugin_id}_{int(time.time())}"
        
        # Get the artifact manager
        artifact_manager = container.get_artifact_manager()
        
        # Create a context with the parameters
        context = PipelineContext(
            task_id=temp_task_id,
            artifact_manager=artifact_manager
        )
        
        # Add parameters to context
        for key, value in params.items():
            context[key] = value
            
        # Add provider and model if specified
        if "provider" in params:
            provider_id = params["provider"]
            model = params.get("model")
            service_registry = container.get_service_registry()
            provider = service_registry.get_chat_provider(provider_id)
            context.set_provider(provider, model)
            
        # Set current step
        context.set_current_step(plugin_id)
        
        # Execute the plugin
        await ctx.info(f"Running plugin '{plugin_id}'...")
        try:
            await plugin.run(context)
            
            # Collect results
            result = {"success": True}
            
            # Check if plugin registered output fields
            if hasattr(plugin, "outputs") and plugin.outputs:
                for output_key in plugin.outputs:
                    if output_key in context:
                        result[output_key] = context[output_key]
            
            # Otherwise, collect all context values that weren't in the input params
            else:
                for key in context._data.keys():
                    if key not in params and not key.startswith("_"):
                        result[key] = context[key]
                        
            # Add artifacts information
            artifact_dir = artifact_manager.get_task_dir(temp_task_id)
            if artifact_dir.exists():
                result["artifacts"] = _list_artifacts(artifact_dir)
                
            return result
        except Exception as e:
            raise ValueError(f"Plugin execution failed: {str(e)}")
    
    @server.tool()
    async def get_plugins(ctx: Context) -> List[Dict[str, Any]]:
        """Get all available plugins.
        
        Returns:
            List[Dict[str, Any]]: List of plugin definitions with their input/output types
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the step registry
        step_registry = container.get_step_registry()
        
        # Get all registered plugins
        plugins = []
        registered_plugins = step_registry.getRegisteredPlugins()
        for plugin_id in registered_plugins:
            try:
                plugin_class = step_registry.get_plugin_class(plugin_id)
                plugin_info = {
                    "id": plugin_id,
                    "name": getattr(plugin_class, "name", plugin_id),
                    "description": plugin_class.__doc__ or "No description available"
                }
                
                # Add input/output types if available
                if hasattr(plugin_class, "input_type"):
                    plugin_info["input_type"] = plugin_class.input_type
                
                if hasattr(plugin_class, "output_types"):
                    plugin_info["output_types"] = list(plugin_class.output_types)
                
                plugins.append(plugin_info)
            except Exception as e:
                # Skip plugins that can't be inspected
                continue
                
        return plugins


def _list_artifacts(task_dir: Path) -> Dict[str, Dict[str, Any]]:
    """List artifacts in a task directory.
    
    Args:
        task_dir: Path to the task directory
        
    Returns:
        Dict[str, Dict[str, Any]]: Map of artifact names to info objects
    """
    artifacts = {}
    
    # Check JSON directory
    json_dir = task_dir / "json"
    if json_dir.exists():
        for file in json_dir.glob("*.json"):
            name = file.stem
            artifacts[name] = {
                "path": str(file.relative_to(task_dir)),
                "type": "json",
                "size": file.stat().st_size
            }
    
    # Check text directory
    text_dir = task_dir / "text"
    if text_dir.exists():
        for file in text_dir.glob("*.txt"):
            name = file.stem
            artifacts[name] = {
                "path": str(file.relative_to(task_dir)),
                "type": "text",
                "size": file.stat().st_size
            }
    
    # Check root directory
    for file in task_dir.glob("*.json"):
        name = file.stem
        artifacts[name] = {
            "path": str(file.relative_to(task_dir)),
            "type": "json",
            "size": file.stat().st_size
        }
    
    for file in task_dir.glob("*.txt"):
        name = file.stem
        artifacts[name] = {
            "path": str(file.relative_to(task_dir)),
            "type": "text",
            "size": file.stat().st_size
        }
    
    return artifacts 