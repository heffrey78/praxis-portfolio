import asyncio
from typing import Dict, Any, Optional, Type, TYPE_CHECKING
import logging
from pathlib import Path

# from src.core.dependency_container import DependencyContainer # Moved to TYPE_CHECKING block
from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase, get_model_fields # Assuming get_model_fields is still relevant
from src.core.plugin_discovery import PluginDiscovery # For discovering plugins
from pydantic import BaseModel
import inspect # For inspecting plugin run signatures
import json # For saving outputs

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from src.core.dependency_container import DependencyContainer # Moved import here

class PluginExecutionService:
    """
    Service to run a single plugin as a distinct task, integrating with TaskManager.
    """
    def __init__(self, container: "DependencyContainer"): # Use forward reference string
        self._container = container
        self._task_manager = container.get_task_manager()
        self._artifact_manager = container.get_artifact_manager()
        self._step_registry = container.get_step_registry() # Provides access to plugin classes and instances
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
        context: PipelineContext
    ):
        """The core logic that runs the plugin and handles its lifecycle within a task."""
        try:
            logger.info(f"Task {task_id}: Starting execution for plugin '{plugin_id}'")
            self._task_manager.update_step_progress(task_id, plugin_id, "running") # Use plugin_id as step_name for single plugin task

            plugin_instance = self._step_registry.get_plugin(name=plugin_id, config=config or {})
            
            # --- Parameter Processing & Input Model Validation (adapted from PluginExecutor) ---
            processed_inputs = inputs # Start with raw inputs
            input_model_pydantic: Optional[Type[BaseModel]] = getattr(plugin_instance, 'InputModel', None)
            
            if input_model_pydantic:
                try:
                    # Validate/coerce inputs against the plugin's InputModel
                    # This assumes 'inputs' dict contains all necessary fields.
                    # More sophisticated mapping or alias handling from PluginExecutor._process_parameters could be added here if needed.
                    model_fields = get_model_fields(input_model_pydantic)
                    relevant_params_for_model = { 
                        k: v for k, v in inputs.items() if k in model_fields
                    }
                    input_model_instance = input_model_pydantic(**relevant_params_for_model)
                    processed_inputs = input_model_instance # This is now a Pydantic model instance
                    logger.debug(f"Task {task_id}: Plugin {plugin_id} inputs successfully validated against InputModel.")
                except Exception as e_val:
                    logger.error(f"Task {task_id}: Input validation failed for plugin {plugin_id} with InputModel. Inputs: {inputs}. Error: {e_val}", exc_info=True)
                    # Corrected error reporting
                    self._task_manager.update_step_progress(task_id, plugin_id, "failed", error=f"Input validation error: {e_val}")
                    self._task_manager.update_task_status(task_id, "failed")
                    self._task_manager.set_task_error(task_id, f"Input validation error: {e_val}")
                    return

            # Populate context with processed inputs (if they are dict) or handle Pydantic model
            if isinstance(processed_inputs, dict):
                context.update(processed_inputs)
            # If processed_inputs is a Pydantic model, the plugin's run method should expect that.

            # --- Plugin Invocation (adapted from PluginExecutor & PluginInvoker) ---
            run_signature = inspect.signature(plugin_instance.run)
            sig_params = run_signature.parameters

            # Check for modern signature (accepts 'inputs' and 'context')
            # or slightly less modern (accepts 'inputs' but maybe not 'context' explicitly, or vice-versa)
            # or legacy (accepts only 'context')
            has_inputs_param = 'inputs' in sig_params
            has_context_param = 'context' in sig_params

            plugin_output_model: Optional[BaseModel] = None
            
            # Prioritize calling with 'inputs' if the plugin expects it and we have a validated Pydantic model instance
            if has_inputs_param and isinstance(processed_inputs, BaseModel):
                logger.debug(f"Task {task_id}: Calling {plugin_id}.run(inputs, context) with Pydantic input model.")
                if has_context_param:
                    plugin_output_model = await plugin_instance.run(inputs=processed_inputs, context=context)
                else:
                    plugin_output_model = await plugin_instance.run(inputs=processed_inputs) # Assumes context is managed internally if not in sig
            elif has_inputs_param: # Expects 'inputs' but processed_inputs might be a dict (no InputModel or validation failed to produce one)
                logger.debug(f"Task {task_id}: Calling {plugin_id}.run(inputs, context) with inputs as dict.")
                current_inputs_for_plugin = processed_inputs if isinstance(processed_inputs, dict) else inputs
                if has_context_param:
                    plugin_output_model = await plugin_instance.run(inputs=current_inputs_for_plugin, context=context)
                else:
                    plugin_output_model = await plugin_instance.run(inputs=current_inputs_for_plugin)
            elif has_context_param: # Only context, assume legacy or inputs are already in context
                logger.debug(f"Task {task_id}: Calling {plugin_id}.run(context).")
                # Ensure context has the inputs if they were dict and not yet updated
                if isinstance(inputs, dict) and not all(key in context for key in inputs):
                     context.update(inputs)
                plugin_output_model = await plugin_instance.run(context=context)
            else: # No known parameters, try a direct call (might fail, but best effort)
                logger.warning(f"Task {task_id}: Plugin {plugin_id}.run() has an unexpected signature. Attempting direct call.")
                plugin_output_model = await plugin_instance.run()

            # --- Output Handling (adapted from PluginExecutor) ---
            final_outputs = {}
            if isinstance(plugin_output_model, BaseModel):
                final_outputs = plugin_output_model.model_dump(mode='json')
            elif hasattr(plugin_instance, 'outputs') and plugin_instance.outputs: # Fallback for legacy
                final_outputs = {key: context.get(key) for key in plugin_instance.outputs if key in context}
            
            logger.info(f"Task {task_id}: Plugin {plugin_id} executed. Outputs: {final_outputs}")
            await context.save_artifact("outputs.json", json.dumps(final_outputs, indent=2))
            
            # Save individual output fields as artifacts if they were simple types
            for key, value in final_outputs.items():
                if isinstance(value, (str, int, float, bool)):
                    await context.save_artifact(f"{key}.txt", str(value))
                # Could add more complex type handling here if needed (e.g., lists to json files)

            self._task_manager.update_step_progress(task_id, plugin_id, "completed")
            self._task_manager.update_task_status(task_id, "completed")

        except Exception as e:
            logger.error(f"Task {task_id}: Error during plugin '{plugin_id}' execution: {e}", exc_info=True)
            error_message = f"Plugin execution error: {e}"
            # Corrected error reporting
            self._task_manager.update_step_progress(task_id, plugin_id, "failed", error=error_message)
            self._task_manager.update_task_status(task_id, "failed")
            self._task_manager.set_task_error(task_id, error_message)
            # No re-raise, error is logged and task status updated.

    async def run_plugin_as_task(
        self, 
        plugin_id: str, 
        inputs: Dict[str, Any], 
        config: Optional[Dict[str, Any]]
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
        
        task_id = self._task_manager.create_task(pipeline_id=task_name_for_manager, params=task_params)
        logger.info(f"Created task {task_id} for running plugin '{plugin_id}' with inputs: {inputs}, config: {config}")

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
                context=context
            ),
            name=f"execute_plugin_{plugin_id}_task_{task_id}" 
        )
        
        return task_id 