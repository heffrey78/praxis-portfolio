import asyncio
import inspect  # For inspecting plugin run signatures
import json  # For saving outputs
import logging
from typing import TYPE_CHECKING, Any, Dict, Optional, Type, Union
from unittest.mock import AsyncMock, MagicMock

from pydantic import BaseModel

# from src.core.dependency_container import DependencyContainer # Moved to TYPE_CHECKING block
from src.core.context import PipelineContext
from src.plugins.plugin_base import (
    get_model_fields,
)  # Assuming get_model_fields is still relevant

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer  # Moved import here


class PluginExecutionService:
    """
    Service to run a single plugin as a distinct task, integrating with TaskManager.
    """

    def __init__(
        self, container: "DependencyContainer"
    ) -> None:  # Use forward reference string
        self._container = container
        self._task_manager = container.get_task_manager()
        self._artifact_manager = container.get_artifact_manager()
        self._step_registry = (
            container.get_step_registry()
        )  # Provides access to plugin classes and instances
        # PluginDiscovery might be used if StepRegistry doesn't provide all necessary plugin loading/info directly
        # For now, assume StepRegistry is sufficient or can be augmented.
        # plugins_dir = Path(__file__).parent.parent / "plugins"
        # self._plugin_discovery = PluginDiscovery(plugins_dir)

    async def _execute_plugin_logic(
        self,
        task_id: str,
        plugin_id: str,
        inputs: Dict[str, Any],
        config: Optional[Dict[str, Any]],
        context: PipelineContext,
    ) -> None:
        """The core logic that runs the plugin and handles its lifecycle within a task."""
        try:
            logger.info(f"Task {task_id}: Starting execution for plugin '{plugin_id}'")
            self._task_manager.update_step_progress(
                task_id, plugin_id, "running"
            )  # Use plugin_id as step_name for single plugin task

            plugin_instance = self._step_registry.get_plugin(
                name=plugin_id, config=config or {}
            )

            # --- DEEPER INSPECTION OF PLUGIN INSTANCE AND RUN METHOD ---
            from src.plugins.source.web_scrape.plugin import (
                WebScrapePlugin,
            )  # For comparison

            logger.debug(
                f"Task {task_id}: Type of plugin_instance from StepRegistry: {type(plugin_instance)}"
            )
            logger.debug(
                f"Task {task_id}: MRO of plugin_instance: {plugin_instance.__class__.mro()}"
            )
            logger.debug(
                f"Task {task_id}: Is plugin_instance.run directly from WebScrapePlugin? {plugin_instance.run == WebScrapePlugin.run}"
            )
            logger.debug(
                f"Task {task_id}: __code__ of plugin_instance.run: {getattr(plugin_instance.run, '__code__', 'N/A')}"
            )
            logger.debug(
                f"Task {task_id}: __func__ of plugin_instance.run: {getattr(plugin_instance.run, '__func__', 'N/A')}"
            )
            logger.debug(
                f"Task {task_id}: Object bound to plugin_instance.run: {getattr(plugin_instance.run, '__self__', 'N/A_or_mocked')}"
            )
            # --- END DEEPER INSPECTION ---

            # --- Parameter Processing & Input Model Validation (adapted from PluginExecutor) ---
            original_inputs_dict = inputs  # Keep a reference
            processed_inputs_payload: Union[Dict[str, Any], BaseModel] = (
                original_inputs_dict  # Default to original dict
            )
            input_model_instantiated_successfully = False

            # --- BEGIN MODIFIED INPUT MODEL DISCOVERY ---
            actual_input_model_class: Optional[Type[BaseModel]] = None
            # Ensure BaseModel is defined, typically from pydantic import BaseModel
            # For safety, check if PydanticBaseModel is available if not directly using BaseModel
            try:
                import pydantic  # noqa: F401

                _pydantic_check_available = True
            except ImportError:
                _pydantic_check_available = False

            input_model_on_class = getattr(plugin_instance, "InputModel", None)
            input_attr_on_class = getattr(plugin_instance, "input", None)

            if _pydantic_check_available:
                if (
                    input_model_on_class
                    and isinstance(input_model_on_class, type)
                    and issubclass(input_model_on_class, BaseModel)
                ):
                    actual_input_model_class = input_model_on_class
                elif (
                    input_attr_on_class
                    and isinstance(input_attr_on_class, type)
                    and issubclass(input_attr_on_class, BaseModel)
                ):
                    actual_input_model_class = input_attr_on_class

            input_model_class = (
                actual_input_model_class  # Use this for the rest of the logic
            )
            # --- END MODIFIED INPUT MODEL DISCOVERY ---

            # logger.debug(f"Task {task_id}: Plugin {plugin_id} - Fetched InputModel class: {input_model_class}, type: {type(input_model_class)}") # Reduced verbosity

            if input_model_class:
                logger.info(
                    f"Task {task_id}: Plugin {plugin_id} - InputModel class found: {input_model_class.__name__}. Attempting instantiation."
                )  # Info level, less detail
                try:
                    model_fields = get_model_fields(
                        input_model_class
                    )  # Use input_model_class consistently
                    # --- BEGIN ADDED LOGGING ---
                    logger.info(
                        f"Task {task_id}: Plugin {plugin_id} - InputModel: {input_model_class.__name__}, model_fields keys: {list(model_fields.keys())}, original_inputs_dict keys: {list(original_inputs_dict.keys())}"
                    )
                    # --- END ADDED LOGGING ---
                    relevant_params_for_model = {
                        k: v
                        for k, v in original_inputs_dict.items()
                        if k in model_fields
                    }
                    # logger.debug(f"Task {task_id}: Plugin {plugin_id} - Relevant params for InputModel instantiation: {relevant_params_for_model}") # Reduced verbosity
                    input_model_instance = input_model_class(
                        **relevant_params_for_model
                    )
                    processed_inputs_payload = input_model_instance
                    input_model_instantiated_successfully = True
                    logger.info(
                        f"Task {task_id}: Plugin {plugin_id} - InputModel '{input_model_class.__name__}' instantiated successfully."
                    )  # Info level
                except Exception as e_val:
                    logger.error(
                        f"Task {task_id}: Input validation/model instantiation failed for plugin {plugin_id} with InputModel '{input_model_class.__name__ if input_model_class else 'Unknown'}'. Inputs: {original_inputs_dict}. Error: {e_val}",
                        exc_info=True,
                    )
                    self._task_manager.update_step_progress(
                        task_id,
                        plugin_id,
                        "failed",
                        error=f"Input validation error: {e_val}",
                    )
                    self._task_manager.update_task_status(task_id, "failed")
                    self._task_manager.set_task_error(
                        task_id, f"Input validation error: {e_val}"
                    )
                    return

            context.update(original_inputs_dict)

            # logger.debug(f"Task {task_id}: Plugin {plugin_id} - Right before run call. input_model_instantiated_successfully: {input_model_instantiated_successfully}, type(processed_inputs_payload): {type(processed_inputs_payload)}") # Reduced verbosity

            # --- Plugin Invocation (REVISED LOGIC from previous successful step) ---
            actual_run_method = plugin_instance.run
            if (
                isinstance(actual_run_method, (MagicMock, AsyncMock))
                and hasattr(actual_run_method, "_mock_wraps")
                and actual_run_method._mock_wraps is not None
            ):
                # If 'run' is a mock wrapping another function, inspect the wrapped function's signature.
                # This is common in tests where run is spied on using `wraps=`.
                actual_run_method = actual_run_method._mock_wraps

            run_signature = inspect.signature(actual_run_method)
            sig_params = run_signature.parameters
            has_inputs_param = "inputs" in sig_params
            has_context_param = "context" in sig_params

            plugin_output_model: Optional[Union[BaseModel, Dict[str, Any]]] = None

            call_args: Dict[str, Any] = {}
            if has_context_param:
                call_args["context"] = context

            if has_inputs_param:
                if input_model_instantiated_successfully:
                    # logger.debug(f"Task {task_id}: Preparing to call {plugin_id}.run() with Pydantic InputModel instance.") # Reduced verbosity
                    call_args["inputs"] = processed_inputs_payload
                else:
                    # logger.debug(f"Task {task_id}: Preparing to call {plugin_id}.run() with original inputs dictionary (InputModel not used or instantiation failed).") # Reduced verbosity
                    call_args["inputs"] = original_inputs_dict

            logger.info(
                f"Task {task_id}: Invoking {plugin_id}.run() with arguments keys: {list(call_args.keys())}, input type: {type(call_args.get('inputs'))}"
            )  # Info level

            try:
                # Use **call_args to pass arguments dynamically based on what's in call_args
                # Call plugin_instance.run (which might be the mock wrapper)
                plugin_output_model = await plugin_instance.run(**call_args)
            except Exception as e_plugin_call:  # Renamed from e_direct_call
                logger.error(
                    f"Task {task_id}: Error during plugin {plugin_id}.run() call: {e_plugin_call}",
                    exc_info=True,
                )  # Updated log message
                error_message = f"Plugin execution error: {e_plugin_call}"
                self._task_manager.update_step_progress(
                    task_id, plugin_id, "failed", error=error_message
                )
                self._task_manager.update_task_status(task_id, "failed")
                self._task_manager.set_task_error(task_id, error_message)
                return

            # --- Output Handling (adapted from PluginExecutor) ---
            final_outputs: Dict[str, Any] = {}
            if plugin_output_model is not None:
                if isinstance(plugin_output_model, BaseModel):
                    final_outputs = plugin_output_model.model_dump(mode="json")
                else:  # It must be a dict based on our type annotation
                    final_outputs = plugin_output_model
            # else: Plugin didn't return outputs (None)

            logger.info(
                f"Task {task_id}: Plugin {plugin_id} executed. Outputs: {final_outputs}"
            )
            await context.save_artifact(
                "outputs.json", json.dumps(final_outputs, indent=2)
            )

            # Save individual output fields as artifacts if they were simple types
            for key, value in final_outputs.items():
                if isinstance(value, (str, int, float, bool)):
                    await context.save_artifact(f"{key}.txt", str(value))
                # Could add more complex type handling here if needed (e.g., lists to json files)

            self._task_manager.update_step_progress(task_id, plugin_id, "completed")
            self._task_manager.update_task_status(task_id, "completed")

        except Exception as e:
            logger.error(
                f"Task {task_id}: Error during plugin '{plugin_id}' execution: {e}",
                exc_info=True,
            )
            error_message = f"Plugin execution error: {e}"
            # Corrected error reporting
            self._task_manager.update_step_progress(
                task_id, plugin_id, "failed", error=error_message
            )
            self._task_manager.update_task_status(task_id, "failed")
            self._task_manager.set_task_error(task_id, error_message)
            # No re-raise, error is logged and task status updated.

    async def run_plugin_as_task(
        self, plugin_id: str, inputs: Dict[str, Any], config: Optional[Dict[str, Any]]
    ) -> str:
        """
        Runs a single plugin as a distinct task.
        1. Creates a task_id via TaskManager.
        2. Sets up PipelineContext.
        3. Executes the plugin logic in a background asyncio task.
        4. Returns the task_id immediately.
        """
        # Use a more descriptive task name for TaskManager if desired
        task_name_for_manager = f"plugin_run:{plugin_id}"
        task_params = {"plugin_id": plugin_id, "inputs": inputs, "config": config}

        task_id = self._task_manager.create_task(
            pipeline_id=task_name_for_manager, params=task_params
        )
        logger.info(
            f"Created task {task_id} for running plugin '{plugin_id}' with inputs: {inputs}, config: {config}"
        )

        context = PipelineContext(
            task_id=task_id,
            artifact_manager=self._artifact_manager,
            # Optionally, pass a service_registry if plugins need it directly via context
            # service_registry=self._container.get_service_registry()
        )

        # Add plugin_id to context for potential use within plugin or for logging
        context.update({"current_plugin_id": plugin_id})

        asyncio.create_task(
            self._execute_plugin_logic(
                task_id=task_id,
                plugin_id=plugin_id,
                inputs=inputs,
                config=config,
                context=context,
            ),
            name=f"execute_plugin_{plugin_id}_task_{task_id}",
        )

        return task_id
