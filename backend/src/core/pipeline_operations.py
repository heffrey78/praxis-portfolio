"""Core operations related to pipeline execution, modification, and reruns."""

import asyncio
import logging
from typing import Dict, Any, Optional, Tuple
from pathlib import Path
from pydantic import BaseModel
from datetime import datetime
import pytz

from .dependency_container import DependencyContainer
from .context import PipelineContext
from .pipeline_definition import PipelineDefinition, StepConfig
from .dag_executor import StepStatus
from ..plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)

async def reconstruct_context(
    task_id: str,
    step_name: str,
    container: DependencyContainer
) -> Tuple[Optional[PipelineContext], Optional[PluginBase], Optional[StepConfig], str]:
    """
    Reconstruct the PipelineContext required to run a specific step from a past task.

    Args:
        task_id: The ID of the task to reconstruct from.
        step_name: The name of the step to reconstruct the context for.
        container: The dependency container.

    Returns:
        A tuple containing:
        - The reconstructed PipelineContext (or None on error).
        - The instantiated PluginBase (potentially adapted) for the step (or None on error).
        - The StepConfig for the step (or None on error).
        - An error message string (empty on success).
    """
    task_manager = container.get_task_manager()
    pipeline_registry = container.get_pipeline_registry()
    step_registry = container.get_step_registry()
    artifact_manager = container.get_artifact_manager()
    service_registry = container.get_service_registry()

    # 1. Get task details
    task_details = task_manager.get_task_details(task_id)
    if not task_details:
        return None, None, None, f"Task '{task_id}' not found."

    # Check if step_progress exists
    if "step_progress" not in task_details:
         return None, None, None, f"Task '{task_id}' has no step progress history, cannot determine prerequisite state."

    # 2. Get pipeline definition
    pipeline_id = task_details["pipeline_id"]
    pipeline = pipeline_registry.get(pipeline_id)
    if not pipeline:
        return None, None, None, f"Pipeline '{pipeline_id}' not found."

    # 3. Find the target step config
    target_step_config = next((s for s in pipeline.steps if s.name == step_name), None)
    if not target_step_config:
        return None, None, None, f"Step '{step_name}' not found in pipeline '{pipeline_id}'."

    # 4. Get the plugin INSTANCE (potentially adapted) using the registry
    plugin_name = target_step_config.plugin
    plugin_config = target_step_config.config or {}
    try:
        plugin_instance = step_registry.get_plugin(plugin_name, plugin_config)
    except ValueError as e:
        return None, None, None, str(e) # Plugin not found
        
    # 5. Get the input model from the instance (could be dynamic for legacy)
    input_model = getattr(plugin_instance, 'input', None)
    if not input_model or not issubclass(input_model, BaseModel):
         # This check might be redundant now if registry guarantees a model, but keep for safety?
         # Or rely on StepRegistry to always provide a model for legacy?
         # Let's assume registry handles it and remove this check or log a warning if None.
         logger.warning(f"Plugin instance for '{plugin_name}' does not have expected 'input' model attribute.")
         # We can proceed if input_model is None (step has no declared inputs)

    # 6. Determine prerequisite artifacts
    prerequisite_artifacts: Dict[str, Dict[str, Any]] = {}
    if target_step_config.depends_on:
        step_progress_history = task_details.get("step_progress", {})
        for dep_name in target_step_config.depends_on:
            dep_progress = step_progress_history.get(dep_name)
            if not dep_progress or dep_progress.get("status") != "completed":
                return None, None, None, f"Dependency step '{dep_name}' did not complete successfully in the original run."
            # Merge artifacts from this dependency
            prerequisite_artifacts.update(dep_progress.get("artifacts", {}))

    # 7. Reconstruct Context
    context = PipelineContext(task_id=task_details["task_id"], artifact_manager=artifact_manager)

    # Add original parameters
    original_params = task_details.get("params", {})
    context.update(original_params)

    # Configure AI Provider
    provider_id = original_params.get("provider") # Check if provider was specified
    language_model = original_params.get("language_model") # Check specific model
    try:
        provider = service_registry.get_chat_provider(provider_id)
        context.set_provider(provider, language_model)
    except Exception as e:
        logger.warning(f"Could not set original provider '{provider_id}' for rerun: {e}. Using default.")
        try:
            default_provider = service_registry.get_chat_provider(None)
            context.set_provider(default_provider, language_model)
        except Exception as e_default:
            logger.error(f"Could not set default provider for rerun: {e_default}")
            return None, None, None, f"Failed to configure AI provider: {e_default}"

    # 8. Load required inputs from artifacts based on the resolved input model
    if input_model:
        for field_name, field_info in input_model.model_fields.items():
            # Heuristic mapping: field_name -> artifact name
            # Add specific check for text/transcript common mismatch
            artifact_names_to_try = [field_name]
            if field_name == "text":
                artifact_names_to_try.append("transcript")

            found_artifact = False
            for artifact_name_to_try in artifact_names_to_try:
                if artifact_name_to_try not in prerequisite_artifacts:
                    continue

                artifact_info = prerequisite_artifacts[artifact_name_to_try]
                artifact_path_str = artifact_info.get("path")
                if artifact_path_str:
                    try:
                        # Attempt 1: Read using the path from history
                        try:
                            loaded_data = artifact_manager.read_artifact(task_details["task_id"], artifact_path_str)
                        except FileNotFoundError:
                            logger.warning(f"Artifact not found at path from history: {artifact_path_str}. Trying default subdirs.")
                            # Attempt 2: Try default subdirectories based on type
                            assumed_subdir = None
                            if artifact_path_str.endswith(".txt") or artifact_path_str.endswith(".md"):
                                assumed_subdir = "text"
                            elif artifact_path_str.endswith(".json"):
                                assumed_subdir = "json"

                            if assumed_subdir:
                                try:
                                    # Pass filename only, let read_artifact use subdir
                                    filename_only = Path(artifact_path_str).name
                                    loaded_data = artifact_manager.read_artifact(task_details["task_id"], filename_only, subdir=assumed_subdir)
                                except FileNotFoundError:
                                    logger.error(f"Artifact also not found in assumed subdir: {assumed_subdir}/{filename_only}")
                                    # If both attempts fail, re-raise the initial FileNotFoundError
                                    raise FileNotFoundError(f"Artifact file '{artifact_path_str}' (or equivalent in subdir) for input '{field_name}' not found.") from None
                                except Exception as e_subdir:
                                    raise RuntimeError(f"Error loading artifact '{filename_only}' from subdir '{assumed_subdir}': {e_subdir}") from e_subdir
                            else:
                                 # If no assumed subdir, re-raise the original FileNotFoundError
                                 raise FileNotFoundError(f"Artifact file '{artifact_path_str}' for input '{field_name}' not found and no default subdir applicable.") from None

                        # Basic type check/coercion (can be expanded)
                        # Pydantic handles coercion later, but good to check basic types
                        expected_type = field_info.annotation
                        # Simple check for now, Pydantic will do heavy lifting
                        # Add more complex checks if needed (e.g., List[Dict])

                        # Store the loaded data under the key the plugin *expects*
                        context[field_name] = loaded_data
                        found_artifact = True
                        logger.debug(f"Loaded artifact '{artifact_path_str}' for context key '{field_name}'")
                        break # Found artifact for this field, move to next field
                    except FileNotFoundError as e:
                        # Error already logged, propagate specific message
                        return None, None, None, str(e)
                    except Exception as e:
                        return None, None, None, f"Error loading artifact '{artifact_path_str}' for input '{field_name}': {e}"

            if not found_artifact and field_info.is_required():
                # Check if the required field might be in the original params instead of artifacts
                if field_name in original_params:
                    logger.debug(f"Using original parameter '{field_name}' for context.")
                    # Context already updated with original params
                    pass
                else:
                     return None, None, None, f"Required input '{field_name}' for step '{step_name}' could not be found in prerequisite artifacts or original parameters."
    else:
         logger.info(f"Step '{step_name}' has no declared inputs according to its resolved model.")

    # --- Return the INSTANTIATED plugin --- 
    return context, plugin_instance, target_step_config, ""


async def execute_step_rerun(task_id: str, step_name: str, container: DependencyContainer) -> Tuple[bool, str]:
    """
    Executes a rerun for a specific step of a task.

    Args:
        task_id: The ID of the task.
        step_name: The name of the step to rerun.
        container: The dependency container.

    Returns:
        A tuple containing:
        - Boolean indicating success.
        - An error message string (empty on success).
    """
    logger.info(f"Executing rerun for step '{step_name}' in task '{task_id}'")
    task_manager = container.get_task_manager()

    # Reconstruct context and get plugin INSTANCE
    context, plugin_instance, step_config, error = await reconstruct_context(task_id, step_name, container)

    if error:
        logger.error(f"Error preparing rerun for {task_id}/{step_name}: {error}")
        return False, f"Error preparing rerun: {error}"

    if not context or not plugin_instance or not step_config:
         err_msg = f"Internal error: Failed to get necessary components for rerun of {task_id}/{step_name}."
         logger.error(err_msg)
         return False, err_msg

    # Update step status to running in history
    start_time = datetime.now(pytz.utc).timestamp()
    try:
        task_manager.update_step_progress(
            task_id=task_id,
            step_name=step_name,
            status=StepStatus.RUNNING.value,
            start_time=start_time,
            plugin=step_config.plugin # Ensure plugin name is recorded
        )
    except ValueError as e:
         # Task might not exist, let reconstruct_context handle it, but log here
         logger.warning(f"Could not update initial running status for {task_id}/{step_name}: {e}")
         # Don't stop execution here, reconstruct_context will fail if task truly gone

    # Execute the step using the already instantiated plugin
    status = StepStatus.FAILED.value # Default to failed
    error_msg = None
    try:
        plugin_name = getattr(plugin_instance, 'NAME', 'UnknownPlugin')
        logger.info(f"Running plugin {plugin_name} for step '{step_name}'")
        # Run the plugin instance obtained from reconstruct_context
        await plugin_instance.run(context) 
        status = StepStatus.COMPLETED.value
        logger.info(f"Step '{step_name}' completed successfully.")
        return True, "" # Success
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error during step '{step_name}' rerun: {e}", exc_info=True)
        return False, f"Step '{step_name}' failed: {error_msg}" # Failure
    finally:
        # Always update task history with final status
        end_time = datetime.now(pytz.utc).timestamp()
        try:
            task_manager.update_step_progress(
                task_id=task_id,
                step_name=step_name,
                status=status,
                error=error_msg,
                start_time=start_time, # Record start time from above
                end_time=end_time,
                plugin=step_config.plugin # Ensure plugin name is recorded
            )
        except ValueError as e:
             logger.error(f"Failed to update final step progress for {task_id}/{step_name}: {e}")
             # Don't return False here as the step itself might have succeeded