import asyncio
import inspect
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Type

from pydantic import BaseModel
from pydantic_core import PydanticUndefined

from src.plugins.plugin_base import PluginBase, get_model_fields

from .artifact_manager import ArtifactManager
from .context import PipelineContext
from .plugin_discovery import PluginDiscovery
from .plugin_loader_base import SecurityContext, PluginSource
from .plugin_local_folder_loader import LocalFolderPluginLoader
from .plugin_manager import PluginManager
from .providers.base import ServiceRegistry
# Import delayed to avoid circular dependency

logger = logging.getLogger(__name__)


class PluginExecutor:
    """Executes individual plugins with CLI parameters.

    This class leverages existing components:
    - PluginManager for unified plugin management
    - PluginDiscovery for internal plugin management
    - LocalFolderPluginLoader for external plugins
    - PipelineContext for data and artifact handling
    - ArtifactManager for artifact storage
    - ServiceRegistry for AI providers

    It provides a simplified interface for running individual plugins
    from the CLI, handling parameter validation, file loading, and
    artifact management.
    """

    def __init__(self, use_plugin_manager: bool = True, enable_sandbox: bool = True):
        """Initialize the executor with plugin discovery.

        Args:
            use_plugin_manager: If True, use PluginManager for external plugin support
            enable_sandbox: If True, enable security sandbox for external plugins
        """
        self.use_plugin_manager = use_plugin_manager
        self.enable_sandbox = enable_sandbox

        if use_plugin_manager:
            # Initialize plugin manager for external plugin support
            self.plugin_manager = PluginManager()
            self._setup_plugin_loaders()

            # Run async initialization synchronously
            self._sync_initialize_plugin_manager()

            # Get plugins from manager
            self.plugins = self._get_plugins_from_manager()
        else:
            # Legacy: Use direct plugin discovery
            plugins_dir = Path(__file__).parent.parent / "plugins"
            self.discovery = PluginDiscovery(plugins_dir)
            self.plugins = self.discovery.discover_plugins()

        # Initialize service registry
        self.service_registry = ServiceRegistry()
        config_path = Path(__file__).parent.parent / "config" / "providers.yaml"
        if config_path.exists():
            self.service_registry.load_config(config_path)
            
        # Initialize sandboxed executor for external plugins
        if enable_sandbox:
            # Delayed import to avoid circular dependency
            from .sandboxed_plugin_executor import SandboxedPluginExecutor
            self.sandboxed_executor = SandboxedPluginExecutor()
            # Share the same plugin registry and service registry
            self.sandboxed_executor.plugins = self.plugins
            self.sandboxed_executor.service_registry = self.service_registry

    def _setup_plugin_loaders(self):
        """Set up plugin loaders for the manager."""
        # Add internal plugin discovery loader (wrapped)
        from .plugin_internal_loader import InternalPluginLoader

        plugins_dir = Path(__file__).parent.parent / "plugins"
        internal_loader = InternalPluginLoader(plugins_dir)
        self.plugin_manager.register_loader(internal_loader)

        # Add external plugin loader if paths are configured
        external_paths = self._get_external_plugin_paths()
        for path in external_paths:
            if path.exists():
                loader = LocalFolderPluginLoader(
                    root_path=path, security_context=SecurityContext()
                )
                self.plugin_manager.register_loader(loader)
                logger.info(f"Registered external plugin path: {path}")

    def _get_external_plugin_paths(self) -> List[Path]:
        """Get configured external plugin paths."""
        paths = []

        # Check environment variable
        env_paths = os.environ.get("PRAXIS_PLUGIN_PATHS", "")
        if env_paths:
            for path_str in env_paths.split(":"):
                path = Path(path_str).expanduser().resolve()
                if path.exists():
                    paths.append(path)

        # Check default user plugin directory
        user_plugins = Path.home() / ".praxis" / "plugins"
        if user_plugins.exists():
            paths.append(user_plugins)

        # Check project-local plugins
        project_plugins = Path.cwd() / "praxis_plugins"
        if project_plugins.exists():
            paths.append(project_plugins)

        return paths

    def _sync_initialize_plugin_manager(self):
        """Initialize plugin manager synchronously."""
        try:
            # Try to use existing event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Can't run sync in running loop, defer initialization
                logger.warning(
                    "Event loop already running, deferring plugin manager initialization"
                )
                return
        except RuntimeError:
            loop = None

        # Create new event loop if needed
        if not loop:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        try:
            loop.run_until_complete(self.plugin_manager.initialize(lazy=False))
        finally:
            # Don't close the loop if we didn't create it
            pass

    def _get_plugins_from_manager(self) -> Dict[str, Type[PluginBase]]:
        """Get plugin classes from the plugin manager."""
        # get_all_plugins() already returns Dict[str, Type[PluginBase]]
        return self.plugin_manager.get_all_plugins()
        
    def _is_external_plugin(self, plugin_name: str) -> bool:
        """Check if a plugin is external (not built-in).
        
        Args:
            plugin_name: Name of the plugin
            
        Returns:
            True if plugin is external, False if built-in
        """
        if not self.use_plugin_manager:
            return False
            
        metadata = self.plugin_manager.get_plugin_metadata(plugin_name)
        if metadata:
            # External plugins come from LOCAL_FOLDER or PACKAGE sources
            return metadata.source in (PluginSource.LOCAL_FOLDER, PluginSource.PACKAGE)
        
        return False

    def _get_pydantic_model_attr(
        self, plugin_class: Type[PluginBase], preferred_name: str, fallback_name: str
    ) -> Optional[Type[BaseModel]]:
        """Helper to get a Pydantic model attribute, checking preferred then fallback name."""
        # Check preferred name first
        model_attr_val = getattr(plugin_class, preferred_name, None)
        if (
            model_attr_val
            and isinstance(model_attr_val, type)
            and issubclass(model_attr_val, BaseModel)
        ):
            return model_attr_val

        # Check fallback name
        model_attr_val = getattr(plugin_class, fallback_name, None)
        if (
            model_attr_val
            and isinstance(model_attr_val, type)
            and issubclass(model_attr_val, BaseModel)
        ):
            return model_attr_val

        return None

    def _extract_plugin_info(
        self, plugin_name: str, plugin_class: Type[PluginBase]
    ) -> Dict[str, Any]:
        """Extracts detailed information from a plugin class."""
        requirements: List[str] = []
        input_schema_properties: Dict[str, Any] = {}
        input_schema_required: List[str] = []
        config_schema_properties: Dict[str, Any] = {}
        config_schema_required: List[str] = []
        type_descriptions: Dict[str, str] = getattr(
            plugin_class, "TYPE_DESCRIPTIONS", {}
        )

        input_model_to_inspect = self._get_pydantic_model_attr(
            plugin_class, "InputModel", "input"
        )
        config_model_to_inspect = self._get_pydantic_model_attr(
            plugin_class, "ConfigModel", "config"
        )

        if input_model_to_inspect:
            input_fields = get_model_fields(input_model_to_inspect)
            requirements.extend(input_fields.keys())
            for (
                field_name,
                field_info_obj,
            ) in input_fields.items():
                field_details: Dict[str, Any] = {
                    "type": str(field_info_obj.annotation),
                    "description": field_info_obj.description or "",
                }
                if (
                    field_info_obj.default is not PydanticUndefined
                    and field_info_obj.default is not Ellipsis
                ):
                    field_details["default"] = field_info_obj.default
                if field_info_obj.is_required():
                    input_schema_required.append(field_name)
                input_schema_properties[field_name] = field_details

        if config_model_to_inspect:
            config_fields = get_model_fields(config_model_to_inspect)
            for (
                field_name,
                field_info_obj,
            ) in config_fields.items():
                field_details = {
                    "type": str(field_info_obj.annotation),
                    "description": field_info_obj.description or "",
                }
                if (
                    field_info_obj.default is not PydanticUndefined
                    and field_info_obj.default is not Ellipsis
                ):
                    field_details["default"] = field_info_obj.default
                if field_info_obj.is_required():
                    config_schema_required.append(field_name)
                config_schema_properties[field_name] = field_details

        final_requirements = sorted(set(requirements))
        # Ensure 'outputs' is also a list, even if getattr returns None or something else
        plugin_outputs_attr = getattr(plugin_class, "outputs", [])
        if not isinstance(plugin_outputs_attr, list):
            plugin_outputs_attr = []

        outputs_list: List[str] = plugin_outputs_attr

        return {
            "name": plugin_name,
            "requirements": final_requirements,
            "outputs": sorted(set(outputs_list)),
            "input_types": final_requirements,
            "output_types": sorted(set(outputs_list)),
            "type_descriptions": type_descriptions,
            "input_schema": {
                "type": "object",
                "properties": input_schema_properties,
                "required": sorted(set(input_schema_required)),
            },
            "config_schema": {
                "type": "object",
                "properties": config_schema_properties,
                "required": sorted(set(config_schema_required)),
            },
        }

    def get_plugin_info(self, plugin_name: str) -> Dict[str, Any]:
        """Get information about a plugin's requirements and outputs."""
        if plugin_name not in self.plugins:
            raise ValueError(f"Plugin '{plugin_name}' not found")

        plugin_class = self.plugins[plugin_name]
        return self._extract_plugin_info(plugin_name, plugin_class)

    def _create_context(
        self, params: Dict[str, Any], artifacts_dir: str
    ) -> PipelineContext:
        """Create a PipelineContext with the provided parameters."""
        # Create artifacts directory and convert to Path
        artifacts_dir_path = Path(artifacts_dir)
        artifacts_dir_path.mkdir(parents=True, exist_ok=True)

        # Initialize context with artifact manager
        artifact_manager = ArtifactManager(str(artifacts_dir_path))
        context = PipelineContext(
            task_id="plugin_run",  # Use a fixed task_id for plugin runs
            artifact_manager=artifact_manager,
        )

        # Update context with parameters
        context.update(params)

        # Configure AI provider if available
        try:
            provider = self.service_registry.get_chat_provider()
            context.set_provider(provider)
        except Exception as e:
            logger.warning(f"Failed to configure AI provider: {e}")

        return context

    def _load_file_content(self, file_path: str) -> str:
        """Load content from a file path."""
        try:
            with Path(file_path).open("r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            raise ValueError(f"Failed to read file {file_path}: {e}") from e

    def _process_parameters(
        self, plugin_class: Type[PluginBase], params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Process and validate input parameters for the plugin.

        Checks Pydantic input model for required fields instead of only plugin_class.requirements.
        """
        processed: Dict[str, Any] = {}
        input_model_type = self._get_pydantic_model_attr(
            plugin_class, "InputModel", "input"
        )

        # Use Pydantic model fields for requirement checking if available
        required_params: Set[str] = set()
        all_input_fields: Set[str] = set()
        if input_model_type and hasattr(
            input_model_type, "model_fields"
        ):  # Pydantic v2
            model_fields = get_model_fields(input_model_type)
            all_input_fields = set(model_fields.keys())
            required_params = {k for k, v in model_fields.items() if v.is_required()}
        elif input_model_type and hasattr(
            input_model_type, "model_fields"
        ):  # Pydantic v1
            all_input_fields = set(input_model_type.model_fields.keys())
            required_params = set(input_model_type.model_fields)
        else:
            # No input model found - plugin must have Pydantic models
            raise ValueError(
                f"Plugin {plugin_class.__name__} does not have a valid InputModel. "
                f"All plugins must define InputModel with Pydantic models."
            )

        # Handle plugins with alternative input requirements (map aliases)
        self._handle_alternative_requirements(plugin_class, params, all_input_fields)

        # Check all *truly required* parameters are present in the input params
        for req in required_params:
            if req not in params:
                raise ValueError(
                    f"Missing required parameter defined in input model: {req}"
                )

        # Process all parameters provided, whether required or optional
        for param_name, value in params.items():
            if param_name not in all_input_fields:
                logger.warning(
                    f"Parameter '{param_name}' provided but not defined in plugin input model/requirements. Skipping."
                )
                continue

            processed_value = value  # Start with original value

            # Handle file loading or JSON parsing
            if isinstance(value, str):
                if value.startswith("@"):
                    file_path = value[1:]
                    if param_name in ("text", "transcript", "content", "file_content"):
                        processed_value = self._load_file_content(file_path)
                    else:
                        processed_value = Path(file_path)
                elif param_name.endswith(("_path", "_dir")):
                    processed_value = Path(value)
                # Attempt to parse as JSON if it looks like an object or array
                elif value.strip().startswith(("{", "[")):
                    try:
                        maybe_json = json.loads(value)
                        # If parsing succeeds, use the parsed object/list
                        processed_value = maybe_json
                        logger.debug(f"Parsed parameter '{param_name}' as JSON.")
                    except json.JSONDecodeError:
                        # Not valid JSON, treat as a regular string
                        logger.debug(
                            f"Parameter '{param_name}' looked like JSON but failed to parse. Treating as string."
                        )
                        processed_value = value
                else:
                    # Regular string value
                    processed_value = value
            else:
                # Non-string value (e.g., already parsed by Typer/CLI framework)
                processed_value = value

            processed[param_name] = processed_value

        return processed

    def _handle_alternative_requirements(
        self,
        plugin_class: Type[PluginBase],
        params: Dict[str, Any],
        all_input_fields: Set[str],
    ) -> None:
        """(Simplified) Handle plugins that accept alternative input parameter names.

        Currently a placeholder as PluginBase does not define get_requirements or _accepted_inputs.
        The primary input fields from the Pydantic model are prioritized.
        """
        # logger.debug("Skipping alternative requirement handling (methods not defined on PluginBase).")
        # Existing logic removed as it relied on non-existent attributes/methods
        # Does nothing for now

    async def execute_plugin(
        self,
        plugin_name: str,
        params: Dict[str, Any],
        artifacts_dir: str,
        config: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a single plugin with the provided parameters.

        Args:
            plugin_name: Name of the plugin to execute
            params: Dictionary of input parameters
            artifacts_dir: Directory for plugin artifacts
            config: Optional plugin configuration

        Returns:
            Dictionary containing plugin outputs
        """
        if plugin_name not in self.plugins:
            raise ValueError(f"Plugin '{plugin_name}' not found")

        # Check if this is an external plugin that should be sandboxed
        if self.enable_sandbox and self._is_external_plugin(plugin_name):
            logger.info(f"Executing external plugin '{plugin_name}' in sandbox")
            return await self.sandboxed_executor.execute_plugin_sandboxed(
                plugin_name=plugin_name,
                params=params,
                artifacts_dir=artifacts_dir,
                config=config,
            )

        # Execute internal plugin without sandbox
        plugin_class = self.plugins[plugin_name]

        try:
            # Process and validate parameters based on plugin_class.input model if available
            processed_params = self._process_parameters(plugin_class, params)

            # Create context
            context = self._create_context(processed_params, artifacts_dir)

            # Initialize plugin instance
            plugin = plugin_class(
                artifact_manager=context.artifact_manager,
                config=config,
                # provider_manager=self.service_registry # Pass service_registry if plugin expects it
            )

            logger.info(f"Executing plugin {plugin_name}")

            # Determine if the plugin is modern and if its signature matches the modern pattern

            # Check for InputModel or input attribute that is a Pydantic BaseModel
            input_model_attr = self._get_pydantic_model_attr(
                plugin_class, "InputModel", "input"
            )

            is_modern_by_input_attr = input_model_attr is not None

            expects_modern_signature = False
            run_signature_details = "unknown"
            try:
                class_run_method = plugin_class.run
                sig = inspect.signature(class_run_method)
                run_params = list(sig.parameters.values())
                run_signature_details = str(sig)

                if len(run_params) >= 3:  # Expects self, inputs, context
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
                    f"Could not robustly determine run signature for {plugin_name}: {e_inspect}"
                )
                run_signature_details = f"Error inspecting: {e_inspect}"

            # Log the decision factors
            logger.debug(
                f"PluginExecutor decision for {plugin_name}: "
                f"is_modern_by_input_attr={is_modern_by_input_attr}, "
                f"expects_modern_signature={expects_modern_signature}, "
                f"run_signature='{run_signature_details}'"
            )

            if is_modern_by_input_attr and expects_modern_signature:
                logger.debug(
                    f"Plugin {plugin_name} detected as modern with input model and matching signature."
                )
                # is_modern_by_input_attr guarantees input_model_attr is not None
                assert input_model_attr is not None
                InputModel = input_model_attr
                try:
                    input_model_fields = get_model_fields(InputModel)
                    relevant_params_for_model = {
                        k: v
                        for k, v in processed_params.items()
                        if k in input_model_fields
                    }
                    # Validate inputs by creating model instance (validation happens in constructor)
                    InputModel(**relevant_params_for_model)
                    logger.debug(f"Calling {plugin_name}.run(inputs, context)")
                    # Modern plugins expect validated inputs to be in the context
                    # The plugin's run method will extract from context based on InputModel fields
                    plugin_output_model = await plugin.run(context)
                except Exception as e:
                    logger.error(
                        f"Error preparing inputs or calling modern plugin {plugin_name}: {e}",
                        exc_info=True,
                    )
                    raise
            else:
                # Plugin must have an InputModel or signature that expects inputs
                raise ValueError(
                    f"Plugin {plugin_name} does not have a valid InputModel or does not expect inputs parameter. "
                    f"Legacy plugins without Pydantic models are no longer supported."
                )

            final_outputs = {}
            if isinstance(plugin_output_model, BaseModel):
                logger.debug(
                    f"Plugin {plugin_name} returned a Pydantic model. Using model_dump(mode='json')."
                )
                final_outputs = plugin_output_model.model_dump(mode="json")
            else:
                logger.debug(
                    f"Plugin {plugin_name} did not return a Pydantic model. Output will be empty."
                )
                final_outputs = {}

            # Save outputs summary
            await context.save_artifact(
                "outputs.json", json.dumps(final_outputs, indent=2)
            )

            return final_outputs

        except Exception as e:
            # Add exc_info=True to log the full traceback
            logger.error(f"Failed to execute plugin {plugin_name}: {e}", exc_info=True)
            raise
