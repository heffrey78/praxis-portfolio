"""Plugin to Tool Adapter for OpenAI Agents Framework."""
import inspect
import json
from typing import Any, Dict, Optional, Type, get_type_hints, get_args
from pathlib import Path
from agents.tool import function_tool, FunctionTool
from agents.run_context import RunContextWrapper
# Import BaseModel from plugin_base to avoid type conflicts
from src.plugins.plugin_base import BaseModel

from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.core.plugin_discovery import PluginDiscovery
from src.core.step_registry import StepRegistry


class PluginToolAdapter:
    """Adapts Praxis plugins to work as OpenAI Agent tools."""
    
    def __init__(self, artifact_manager: Optional[ArtifactManager] = None):
        """Initialize the adapter with optional artifact manager."""
        self.artifact_manager = artifact_manager
        self._plugin_registry: Dict[str, Type[PluginBase]] = {}
        self._discover_plugins()
    
    def _discover_plugins(self) -> None:
        """Discover all available plugins."""
        # Use the existing plugin discovery mechanism
        plugin_root = Path(__file__).parent.parent.parent / "plugins"
        discovery = PluginDiscovery(plugin_root)
        plugins = discovery.discover_plugins()
        
        # Store discovered plugins
        for plugin_name, plugin_class in plugins.items():
            if issubclass(plugin_class, PluginBase):
                self._plugin_registry[plugin_name] = plugin_class
    
    def create_tool_from_plugin(self, plugin_name: str) -> Optional[FunctionTool]:
        """Create an OpenAI FunctionTool from a Praxis plugin.
        
        Args:
            plugin_name: Name of the plugin to convert
            
        Returns:
            FunctionTool instance or None if plugin not found
        """
        plugin_class = self._plugin_registry.get(plugin_name)
        if not plugin_class:
            return None
        
        # Get the input model for the plugin
        input_model = self._get_input_model(plugin_class)
        
        # Create a wrapper function dynamically based on the input model
        wrapper_func = self._create_explicit_wrapper(plugin_class, plugin_name, input_model)
        
        # Generate tool metadata
        tool_name = plugin_name
        tool_description = self._generate_tool_description(plugin_class)
        
        # Create the FunctionTool using the decorator
        # Note: We set strict_mode=False because Pydantic models from plugins
        # may have additionalProperties set, which is not allowed in strict mode
        return function_tool(
            wrapper_func,
            name_override=tool_name,
            description_override=tool_description,
            strict_mode=False
        )
    
    def _get_input_model(self, plugin_class: Type[PluginBase]) -> Optional[Type]:
        """Get the input model for a plugin."""
        # Check for InputModel (PascalCase)
        if hasattr(plugin_class, 'InputModel') and plugin_class.InputModel:
            return plugin_class.InputModel
        # Check for input (lowercase)
        elif hasattr(plugin_class, 'input') and getattr(plugin_class, 'input', None):
            return getattr(plugin_class, 'input')
        return None
    
    def _create_explicit_wrapper(self, plugin_class: Type[PluginBase], plugin_name: str, input_model: Optional[Type]):
        """Create a wrapper function with explicit parameters using exec."""
        
        if input_model:
            # Get field information from the Pydantic model
            fields = input_model.__fields__
            
            # Build parameter list for the function signature
            params = ["ctx: RunContextWrapper[Any]"]
            param_names = []
            
            for field_name, field_info in fields.items():
                # Determine if field is required
                is_required = True
                default_value = None
                
                # Check if field has a default value
                # Handle Pydantic's special undefined values
                try:
                    if hasattr(field_info, 'default'):
                        default = field_info.default
                        # Check for Pydantic's undefined markers
                        if (default is not ... and 
                            str(default) != 'PydanticUndefined' and
                            not str(type(default)).endswith('UndefinedType')):
                            is_required = False
                            default_value = default
                    elif hasattr(field_info, 'default_factory') and field_info.default_factory is not None:
                        is_required = False
                        default_value = None  # Will use None for factory defaults
                except:
                    # If we can't determine the default, assume it's required
                    pass
                
                # Get field type for annotation
                field_type = "str"  # Default to str for simplicity
                if hasattr(field_info, 'annotation'):
                    if field_info.annotation == str:
                        field_type = "str"
                    elif field_info.annotation == int:
                        field_type = "int"
                    elif field_info.annotation == float:
                        field_type = "float"
                    elif field_info.annotation == bool:
                        field_type = "bool"
                
                # Build parameter string
                if is_required:
                    params.append(f"{field_name}: {field_type}")
                else:
                    if default_value is None:
                        params.append(f"{field_name}: Optional[{field_type}] = None")
                    elif isinstance(default_value, str):
                        params.append(f"{field_name}: {field_type} = '{default_value}'")
                    else:
                        params.append(f"{field_name}: {field_type} = {default_value}")
                
                param_names.append(field_name)
            
            # Create the function code
            param_str = ", ".join(params)
            param_dict_str = ", ".join([f"'{name}': {name}" for name in param_names])
            
            # Get field descriptions for docstring
            param_docs = []
            for field_name, field_info in fields.items():
                description = ""
                if hasattr(field_info, 'description') and field_info.description:
                    description = field_info.description
                else:
                    description = f"Parameter for {plugin_name}"
                param_docs.append(f"        {field_name}: {description}")
            
            docstring_params = "\n".join(param_docs) if param_docs else "        No parameters"
            
            func_code = f'''
async def {plugin_name}_wrapper({param_str}) -> Dict[str, Any]:
    """Execute {plugin_name} plugin.
    
    Args:
        ctx: The run context
{docstring_params}
        
    Returns:
        Dictionary containing plugin outputs
    """
    kwargs = {{{param_dict_str}}}
    # Remove None values for optional parameters
    kwargs = {{k: v for k, v in kwargs.items() if v is not None}}
    return await adapter._execute_plugin(plugin_class, plugin_name, kwargs)
'''
            
            # Create a namespace for exec
            namespace = {
                'adapter': self,
                'plugin_class': plugin_class,
                'plugin_name': plugin_name,
                'RunContextWrapper': RunContextWrapper,
                'Any': Any,
                'Dict': Dict,
                'Optional': Optional,
            }
            
            # Execute the function definition
            exec(func_code, namespace)
            
            # Return the created function
            return namespace[f'{plugin_name}_wrapper']
        
        else:
            # Fallback for plugins without input models
            async def generic_wrapper(ctx: RunContextWrapper[Any], **kwargs) -> Dict[str, Any]:
                """Generic wrapper for legacy plugin execution."""
                return await self._execute_plugin(plugin_class, plugin_name, kwargs)
            
            return generic_wrapper
    
    async def _execute_plugin(self, plugin_class: Type[PluginBase], plugin_name: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a plugin with the given arguments."""
        # Create a minimal PipelineContext for the plugin
        pipeline_context = PipelineContext(
            task_id=f"agent_tool_{plugin_name}",
            artifact_manager=self.artifact_manager
        )
        
        # Initialize the plugin
        plugin_instance = plugin_class(
            artifact_manager=self.artifact_manager,
            config=kwargs.get('config', {})
        )
        
        # Get the input model
        input_model = self._get_input_model(plugin_class)
        
        if input_model:
            # Modern Pydantic plugin
            try:
                # Create input model instance
                inputs = input_model(**kwargs)
                # Call the modern plugin's run method with inputs
                result = await plugin_instance.run(inputs, pipeline_context)
                
                # Convert output model to dict if it's a Pydantic model
                if hasattr(result, 'model_dump'):
                    return result.model_dump()
                elif hasattr(result, 'dict'):
                    return result.dict()
                else:
                    return {"result": result}
            except Exception as e:
                return {"error": str(e)}
        else:
            # Handle legacy plugins that use context directly
            # Add kwargs to context
            for key, value in kwargs.items():
                if key != 'config':
                    pipeline_context[key] = value
            
            # Run the plugin
            try:
                await plugin_instance.run(pipeline_context)
                
                # Extract outputs from context
                output_data = {}
                for output_key in plugin_class.outputs:
                    if output_key in pipeline_context:
                        output_data[output_key] = pipeline_context[output_key]
                
                return output_data
            except Exception as e:
                return {"error": str(e)}
    
    def _generate_tool_description(self, plugin_class: Type[PluginBase]) -> str:
        """Generate a description for the tool based on plugin metadata."""
        description_parts = []
        
        # Use plugin docstring if available
        if plugin_class.__doc__:
            description_parts.append(plugin_class.__doc__.strip())
        
        # Add input/output information
        if hasattr(plugin_class, 'InputModel') and plugin_class.InputModel:
            description_parts.append(f"Inputs: {', '.join(plugin_class.InputModel.__fields__.keys())}")
        elif hasattr(plugin_class, 'input') and getattr(plugin_class, 'input', None):
            input_model = getattr(plugin_class, 'input')
            description_parts.append(f"Inputs: {', '.join(input_model.__fields__.keys())}")
        elif plugin_class.requirements:
            description_parts.append(f"Requires: {', '.join(plugin_class.requirements)}")
        
        if hasattr(plugin_class, 'OutputModel') and plugin_class.OutputModel:
            description_parts.append(f"Outputs: {', '.join(plugin_class.OutputModel.__fields__.keys())}")
        elif hasattr(plugin_class, 'output') and getattr(plugin_class, 'output', None):
            output_model = getattr(plugin_class, 'output')
            description_parts.append(f"Outputs: {', '.join(output_model.__fields__.keys())}")
        elif plugin_class.outputs:
            description_parts.append(f"Produces: {', '.join(plugin_class.outputs)}")
        
        return " | ".join(description_parts) if description_parts else f"Plugin: {plugin_class.__name__}"
    
    def register_plugin_as_tool(self, plugin_name: str, tool_registry: Any) -> bool:
        """Register a plugin as a tool in the provided registry.
        
        Args:
            plugin_name: Name of the plugin to register
            tool_registry: The tool registry to register the tool in
            
        Returns:
            True if successful, False otherwise
        """
        tool = self.create_tool_from_plugin(plugin_name)
        if tool:
            tool_registry.register(plugin_name, tool)
            return True
        return False 