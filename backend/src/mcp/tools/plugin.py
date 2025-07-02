"""Plugin-related tools for the MCP server."""

import inspect
import logging
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, cast

from mcp.server.fastmcp import Context, FastMCP
from src.core.context import PipelineContext

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer
    from src.services.plugin_service import PluginService

logger = logging.getLogger(__name__)


def register_plugin_tools(server: FastMCP) -> None:
    """Register all plugin-related tools with the MCP server.

    Args:
        server: The MCP server instance
    """

    @server.tool()
    async def run_plugin(
        ctx: Context, plugin_id: str, params: Dict[str, Any]
    ) -> Dict[str, Any]:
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
        container = praxis_ctx["container"]

        # Get the step registry
        step_registry = container.get_step_registry()

        # Check if plugin exists
        try:
            plugin_class = step_registry.get_plugin_class(plugin_id)
            plugin = step_registry.getPlugin(plugin_id)
        except Exception as e:
            raise ValueError(
                f"Plugin '{plugin_id}' not found or could not be instantiated: {str(e)}"
            ) from e

        # Create a temporary task ID for this plugin execution
        # This uses the current timestamp + plugin name as a prefix for better identification
        import time

        temp_task_id = f"plugin_{plugin_id}_{int(time.time())}"

        # Get the artifact manager
        artifact_manager = container.get_artifact_manager()

        # Create a context with the parameters
        context = PipelineContext(
            task_id=temp_task_id, artifact_manager=artifact_manager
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

        # Log the context data before running the plugin
        logger.debug(
            f"Context data before running plugin {plugin_id}: {context.get_data() if hasattr(context, 'get_data') else 'N/A'}"
        )

        # Execute the plugin
        await ctx.info(f"Running plugin '{plugin_id}'...")
        try:
            # Import BaseModel for isinstance check
            from pydantic import BaseModel

            # --- Logic to handle modern Pydantic plugins ---
            input_model_attr = None
            if (
                hasattr(plugin_class, "InputModel")
                and isinstance(getattr(plugin_class, "InputModel", None), type)
                and issubclass(plugin_class.InputModel, BaseModel)
            ):
                input_model_attr = plugin_class.InputModel
            elif (
                hasattr(plugin_class, "input")
                and isinstance(getattr(plugin_class, "input", None), type)
                and issubclass(plugin_class.input, BaseModel)
            ):
                input_model_attr = plugin_class.input

            is_modern_by_input_attr = input_model_attr is not None
            expects_modern_signature = False
            run_signature_details = "unknown"

            if hasattr(plugin_class, "run") and callable(plugin_class.run):
                try:
                    sig = inspect.signature(plugin_class.run)
                    run_params = list(sig.parameters.values())
                    run_signature_details = str(sig)

                    # Modern signature: def run(self, inputs: Model, context: Context) -> OutputModel
                    # inspect.signature on unbound method (plugin_class.run) includes 'self'
                    if len(run_params) >= 3:  # self, inputs, context
                        inputs_param = run_params[1]
                        context_param = run_params[2]

                        inputs_annotated_correctly = False
                        if (
                            inputs_param.annotation != inspect.Parameter.empty
                            and isinstance(inputs_param.annotation, type)
                            and issubclass(inputs_param.annotation, BaseModel)
                        ):
                            inputs_annotated_correctly = True

                        context_annotated_correctly = False
                        if (
                            context_param.annotation != inspect.Parameter.empty
                            and isinstance(context_param.annotation, type)
                            and issubclass(context_param.annotation, PipelineContext)
                        ):
                            context_annotated_correctly = True

                        if inputs_annotated_correctly and context_annotated_correctly:
                            expects_modern_signature = True
                except Exception as e_inspect:
                    logger.debug(
                        f"Could not robustly determine run signature for {plugin_id} via MCP: {e_inspect}"
                    )
                    run_signature_details = f"Error inspecting: {e_inspect}"

            logger.debug(
                f"MCP run_plugin decision for {plugin_id}: "
                f"is_modern_by_input_attr={is_modern_by_input_attr}, "
                f"expects_modern_signature={expects_modern_signature}, "
                f"run_signature='{run_signature_details}'"
            )

            if is_modern_by_input_attr and expects_modern_signature:
                logger.debug(
                    f"MCP tool: Plugin {plugin_id} detected as modern. Instantiating input model."
                )
                InputModel = input_model_attr
                # InputModel cannot be None here because is_modern_by_input_attr is True
                assert InputModel is not None  # Type assertion for mypy
                try:
                    # Pydantic v2 uses model_fields, v1 used __fields__
                    input_model_fields = getattr(
                        InputModel,
                        "model_fields",
                        getattr(InputModel, "__fields__", {}),
                    )
                    relevant_params_for_model = {
                        k: v for k, v in params.items() if k in input_model_fields
                    }
                    logger.debug(
                        f"MCP tool: Relevant params for {InputModel.__name__}: {relevant_params_for_model}"
                    )
                    input_model_instance = InputModel(**relevant_params_for_model)
                    logger.debug(f"MCP tool: Calling {plugin_id}.run(inputs, context)")
                    plugin_output_model = await plugin.run(
                        inputs=input_model_instance, context=context
                    )
                except Exception as e_modern_call:
                    logger.error(
                        f"MCP tool: Error preparing inputs or calling modern plugin {plugin_id}: {e_modern_call}",
                        exc_info=True,
                    )
                    raise
            else:
                # Plugin must have an InputModel or signature that expects inputs
                raise ValueError(
                    f"Plugin {plugin_id} does not have a valid InputModel or does not expect inputs parameter. "
                    f"Legacy plugins without Pydantic models are no longer supported."
                )
            # --- End of modern plugin handling ---

            # Initialize result
            result: Dict[str, Any] = {"success": True}

            # Data from the plugin's execution
            plugin_data = {}

            if isinstance(plugin_output_model, BaseModel):
                logger.debug(
                    f"MCP tool: Plugin {plugin_id} returned a Pydantic model. Using model_dump()."
                )
                plugin_data = plugin_output_model.model_dump()
            else:  # Fallback: try to get everything from context not in original params
                logger.debug(
                    f"MCP tool: Plugin {plugin_id} did not return a Pydantic model. Collecting non-input context items."
                )
                context_data = (
                    context.get_data()
                    if hasattr(context, "get_data")
                    else context._data
                )
                for key in context_data:
                    if key not in params and not key.startswith(
                        "_"
                    ):  # Ensure not to re-include input params or internal context vars
                        plugin_data[key] = context[key]

            result.update(
                plugin_data
            )  # Add the collected plugin data to the main result

            # Add artifacts information
            artifact_dir = artifact_manager.get_task_dir(temp_task_id)
            if artifact_dir.exists():
                artifacts_data = _list_artifacts(artifact_dir)
                result["artifacts"] = cast(Any, artifacts_data)

            return result
        except Exception as e:
            # Adding exc_info=True for better debugging in MCP logs
            logger.error(f"Plugin execution failed for {plugin_id}", exc_info=True)
            raise ValueError(
                f"Plugin execution failed for {plugin_id}: {str(e)}"
            ) from e

    @server.tool()
    async def get_plugins(ctx: Context) -> List[Dict[str, Any]]:
        """Get all available plugins.

        Returns:
            List[Dict[str, Any]]: List of plugin definitions with their input/output types,
                                 config fields, and other details.
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container: DependencyContainer = praxis_ctx["container"]

        # Get the plugin service
        plugin_service: PluginService = container.get_plugin_service()

        # Get all plugin info from the service
        all_plugin_info_objects = plugin_service.get_all_plugin_info()

        # Convert PluginInfo dataclass objects to dictionaries for JSON serialization
        return [asdict(plugin_info) for plugin_info in all_plugin_info_objects]

    @server.tool()
    async def get_plugin_by_id(
        ctx: Context, plugin_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get detailed information for a specific plugin by its ID.

        Args:
            plugin_id: The ID (name) of the plugin to retrieve.

        Returns:
            A dictionary containing the plugin's details, or None if not found.
        """
        praxis_ctx = ctx.request_context.lifespan_context
        container: DependencyContainer = praxis_ctx["container"]
        plugin_service: PluginService = container.get_plugin_service()

        plugin_info = plugin_service.get_plugin_info_by_id(plugin_id)

        if plugin_info:
            return asdict(plugin_info)  # Convert PluginInfo dataclass to dict
        return None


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
                "size": file.stat().st_size,
            }

    # Check text directory
    text_dir = task_dir / "text"
    if text_dir.exists():
        for file in text_dir.glob("*.txt"):
            name = file.stem
            artifacts[name] = {
                "path": str(file.relative_to(task_dir)),
                "type": "text",
                "size": file.stat().st_size,
            }

    # Check root directory
    for file in task_dir.glob("*.json"):
        name = file.stem
        artifacts[name] = {
            "path": str(file.relative_to(task_dir)),
            "type": "json",
            "size": file.stat().st_size,
        }

    for file in task_dir.glob("*.txt"):
        name = file.stem
        artifacts[name] = {
            "path": str(file.relative_to(task_dir)),
            "type": "text",
            "size": file.stat().st_size,
        }

    return artifacts
