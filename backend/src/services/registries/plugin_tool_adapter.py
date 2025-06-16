"""Plugin to Tool Adapter for OpenAI Agents Framework."""

import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional, Type

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.plugin_discovery import PluginDiscovery

# Import BaseModel from plugin_base to avoid type conflicts
from src.plugins.plugin_base import PluginBase, get_model_fields

# Handle agents imports similar to conversation_runner.py
original_path = sys.path[:]
current_dir = str(Path(__file__).parent.parent.parent)
if current_dir in sys.path:
    sys.path.remove(current_dir)

if TYPE_CHECKING:
    from typing_extensions import Protocol

    class RunContextWrapper(Protocol):
        pass

    class FunctionTool(Protocol):
        pass

    def function_tool(*args: Any, **kwargs: Any) -> Any: ...
else:
    try:
        import agents as _agents_module  # type: ignore

        RunContextWrapper = _agents_module.run_context.RunContextWrapper  # type: ignore
        FunctionTool = _agents_module.tool.FunctionTool  # type: ignore
        function_tool = _agents_module.tool.function_tool  # type: ignore
    except (ImportError, AttributeError):
        # Create stubs if not available
        class RunContextWrapper:  # type: ignore[no-redef]
            pass

        class FunctionTool:  # type: ignore[no-redef]
            pass

        def function_tool(*_args: Any, **_kwargs: Any) -> Any:  # type: ignore[no-redef]
            raise RuntimeError("Agents module not available")


# Restore original path
sys.path[:] = original_path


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
        wrapper_func = self._create_explicit_wrapper(
            plugin_class, plugin_name, input_model
        )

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
            strict_mode=False,
        )

    def _get_input_model(self, plugin_class: Type[PluginBase]) -> Optional[Type]:
        """Get the input model for a plugin."""
        # Check for InputModel (PascalCase)
        if hasattr(plugin_class, "InputModel") and plugin_class.InputModel:
            return plugin_class.InputModel
        # Check for input (lowercase)
        if hasattr(plugin_class, "input"):
            input_attr = getattr(plugin_class, "input", None)
            if input_attr:
                return input_attr
        return None

    def _create_explicit_wrapper(
        self,
        plugin_class: Type[PluginBase],
        plugin_name: str,
        input_model: Optional[Type],
    ):
        """Create a wrapper function with explicit parameters using exec."""

        if input_model:
            # Get field information from the Pydantic model
            fields = get_model_fields(input_model)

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
                    if hasattr(field_info, "default"):
                        default = field_info.default
                        # Check for Pydantic's undefined markers
                        if (
                            default is not ...
                            and str(default) != "PydanticUndefined"
                            and not str(type(default)).endswith("UndefinedType")
                        ):
                            is_required = False
                            default_value = default
                    elif (
                        hasattr(field_info, "default_factory")
                        and field_info.default_factory is not None
                    ):
                        is_required = False
                        default_value = None  # Will use None for factory defaults
                except AttributeError:
                    # If we can't determine the default, assume it's required
                    pass

                # Get field type for annotation
                field_type = "str"  # Default to str for simplicity
                if hasattr(field_info, "annotation"):
                    if field_info.annotation is str:
                        field_type = "str"
                    elif field_info.annotation is int:
                        field_type = "int"
                    elif field_info.annotation is float:
                        field_type = "float"
                    elif field_info.annotation is bool:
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
                if hasattr(field_info, "description") and field_info.description:
                    description = field_info.description
                else:
                    description = f"Parameter for {plugin_name}"
                param_docs.append(f"        {field_name}: {description}")

            docstring_params = (
                "\n".join(param_docs) if param_docs else "        No parameters"
            )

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
                "adapter": self,
                "plugin_class": plugin_class,
                "plugin_name": plugin_name,
                "RunContextWrapper": RunContextWrapper,
                "Any": Any,
                "Dict": Dict,
                "Optional": Optional,
            }

            # Execute the function definition in a dedicated namespace.
            # NOTE: This use of ``exec`` is intentional and limited to
            # constructing a dynamic wrapper whose signature matches the
            # pydantic input model. The executed code is built from validated
            # model field names (not user-supplied input) and therefore does
            # not pose a code-injection risk. We mark it as ``# nosec`` so
            # that Bandit does not report B102 for this safe, controlled
            # usage.
            exec(func_code, namespace)  # nosec B102

            # Return the created function
            return namespace[f"{plugin_name}_wrapper"]

        # Fallback for plugins without input models
        async def generic_wrapper(
            _ctx: RunContextWrapper,
            **kwargs,  # noqa: ARG001
        ) -> Dict[str, Any]:
            """Generic wrapper for plugin execution."""
            return await self._execute_plugin(plugin_class, plugin_name, kwargs)

        return generic_wrapper

    async def _execute_plugin(
        self, plugin_class: Type[PluginBase], plugin_name: str, kwargs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a plugin with the given arguments."""
        # Create a minimal PipelineContext for the plugin
        pipeline_context = PipelineContext(
            task_id=f"agent_tool_{plugin_name}",
            artifact_manager=self.artifact_manager,  # type: ignore[arg-type]
        )

        # Initialize the plugin
        plugin_instance = plugin_class(
            artifact_manager=self.artifact_manager, config=kwargs.get("config", {})
        )

        # Get the input model
        input_model = self._get_input_model(plugin_class)

        if input_model:
            # Modern Pydantic plugin
            try:
                # Create input model instance
                inputs = input_model(**kwargs)
                # Add inputs to context for the plugin
                for key, value in inputs.model_dump().items():
                    pipeline_context[key] = value
                # Call the plugin's run method with context
                result = await plugin_instance.run(pipeline_context)

                # Convert output model to dict if it's a Pydantic model
                if result and hasattr(result, "model_dump"):
                    return result.model_dump()
                if result and hasattr(result, "dict"):
                    return result.dict()
                return {"result": result}
            except Exception as e:
                return {"error": str(e)}
        else:
            # This should not happen as all plugins must have input models
            raise ValueError(
                f"Plugin '{plugin_name}' does not have a valid InputModel. "
                f"All plugins must define InputModel with Pydantic models."
            )

    def _generate_tool_description(self, plugin_class: Type[PluginBase]) -> str:
        """Generate a description for the tool based on plugin metadata."""
        description_parts = []

        # Use plugin docstring if available
        if plugin_class.__doc__:
            description_parts.append(plugin_class.__doc__.strip())

        # Add input/output information
        if hasattr(plugin_class, "InputModel") and plugin_class.InputModel:
            model_fields = get_model_fields(plugin_class.InputModel)
            description_parts.append(f"Inputs: {', '.join(model_fields.keys())}")
        elif hasattr(plugin_class, "input"):
            input_model = getattr(plugin_class, "input", None)
            if input_model:
                model_fields = get_model_fields(input_model)
                description_parts.append(f"Inputs: {', '.join(model_fields.keys())}")

        if hasattr(plugin_class, "OutputModel") and plugin_class.OutputModel:
            model_fields = get_model_fields(plugin_class.OutputModel)
            description_parts.append(f"Outputs: {', '.join(model_fields.keys())}")
        elif hasattr(plugin_class, "output"):
            output_model = getattr(plugin_class, "output", None)
            if output_model and hasattr(output_model, "__fields__"):
                model_fields = get_model_fields(output_model)
                description_parts.append(f"Outputs: {', '.join(model_fields.keys())}")

        return (
            " | ".join(description_parts)
            if description_parts
            else f"Plugin: {plugin_class.__name__}"
        )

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
