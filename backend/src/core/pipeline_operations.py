"""Core operations related to pipeline execution, modification, and reruns."""

import inspect
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, cast

import pytz
from pydantic import BaseModel

from src.plugins.plugin_base import PluginBase

from .context import PipelineContext
from .dag_executor import StepStatus
from .dependency_container import DependencyContainer
from .pipeline_definition import StepConfig

logger = logging.getLogger(__name__)


# Define custom exceptions for rerun errors
class RerunError(Exception):
    """Base class for rerun-specific errors."""


class RerunArtifactFormatMismatchError(RerunError):
    """Raised when the requested artifact format hint doesn't match available artifacts."""

    def __init__(
        self,
        step_name: str,
        field_name: str,
        expected_format: str,
        available_formats: List[str],
    ) -> None:
        message = (
            f"Rerun error for step '{step_name}': Input '{field_name}' requires format "
            f"'{expected_format}', but only found artifacts with formats: {available_formats}"
        )
        super().__init__(message)


class RerunAmbiguityError(RerunError):
    """Raised when multiple artifacts match by name and no format hint is provided."""

    def __init__(
        self, step_name: str, field_name: str, available_formats: List[str]
    ) -> None:
        message = (
            f"Rerun error for step '{step_name}': Multiple artifacts found for input '{field_name}' "
            f"(formats: {available_formats}). Add 'rerun_artifact_format' hint to the "
            f"input model field in '{step_name}' plugin to resolve ambiguity."
        )
        super().__init__(message)


async def reconstruct_context(
    task_id: str, step_name: str, container: DependencyContainer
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
        return (
            None,
            None,
            None,
            f"Task '{task_id}' has no step progress history, cannot determine prerequisite state.",
        )

    # 2. Get pipeline definition
    pipeline_id = task_details["pipeline_id"]
    pipeline = pipeline_registry.get(pipeline_id)
    if not pipeline:
        return None, None, None, f"Pipeline '{pipeline_id}' not found."

    # 3. Find the target step config
    target_step_config = next((s for s in pipeline.steps if s.name == step_name), None)
    if not target_step_config:
        return (
            None,
            None,
            None,
            f"Step '{step_name}' not found in pipeline '{pipeline_id}'.",
        )

    # 4. Get the plugin INSTANCE (potentially adapted) using the registry
    plugin_name = target_step_config.plugin
    plugin_config = target_step_config.config or {}
    try:
        plugin_instance = step_registry.get_plugin(plugin_name, plugin_config)
    except ValueError as e:
        return None, None, None, str(e)  # Plugin not found

    # 5. Get the input model from the instance
    input_model = getattr(plugin_instance, "input", None)
    if not input_model or not issubclass(input_model, BaseModel):
        logger.warning(
            f"Plugin instance for '{plugin_name}' does not have expected 'input' model attribute."
        )
        # We can proceed if input_model is None (step has no declared inputs)

    # 6. Determine prerequisite artifacts
    # This will now hold a dict like: { step_name: { artifact_name: {path, type, size} } }
    prerequisite_artifacts_by_step: Dict[str, Dict[str, Dict[str, Any]]] = {}
    if target_step_config.depends_on:
        step_progress_history = task_details.get("step_progress", {})
        for dep in target_step_config.depends_on:
            # Handle both string and ConditionalDependency types
            if isinstance(dep, str):
                dep_name = dep
            elif isinstance(dep, dict):
                # It's a dict-based ConditionalDependency
                dep_name = dep.get("step", "")
            else:
                # It's a ConditionalDependency object
                dep_name = dep.step

            dep_progress = step_progress_history.get(dep_name)
            if not dep_progress or dep_progress.get("status") != "completed":
                return (
                    None,
                    None,
                    None,
                    f"Dependency step '{dep_name}' did not complete successfully in the original run.",
                )
            # Store artifacts from this dependency, keyed by artifact name
            prerequisite_artifacts_by_step[dep_name] = dep_progress.get("artifacts", {})

    # 7. Reconstruct Context
    context = PipelineContext(
        task_id=task_details["task_id"], artifact_manager=artifact_manager
    )

    # Add original parameters
    original_params = task_details.get("params", {})
    context.update(original_params)

    # Configure AI Provider
    provider_id = original_params.get("provider")  # Check if provider was specified
    language_model = original_params.get("language_model")  # Check specific model
    try:
        provider = service_registry.get_chat_provider(provider_id)
        context.set_provider(provider, language_model)
    except Exception as e:
        logger.warning(
            f"Could not set original provider '{provider_id}' for rerun: {e}. Using default."
        )
        try:
            default_provider = service_registry.get_chat_provider(None)
            context.set_provider(default_provider, language_model)
        except Exception as e_default:
            logger.error(f"Could not set default provider for rerun: {e_default}")
            return None, None, None, f"Failed to configure AI provider: {e_default}"

    # 8. Load required inputs from artifacts based on the resolved input model
    if input_model:
        for field_name, field_info in input_model.model_fields.items():
            # Check if the field is already populated (e.g., from original_params)
            if field_name in context:
                logger.debug(
                    f"Context field '{field_name}' already populated (likely from params). Skipping artifact load."
                )
                continue

            # Heuristic mapping: field_name -> artifact name
            artifact_names_to_try = [field_name]
            if field_name == "text":
                artifact_names_to_try.append("transcript")

            # Get the rerun format hint from the field's metadata
            rerun_format_hint: Optional[str] = None
            if hasattr(field_info, "json_schema_extra") and isinstance(
                field_info.json_schema_extra, dict
            ):
                # Cast to Dict[str, Any] since we've confirmed it's a dict
                schema_extra = cast(Dict[str, Any], field_info.json_schema_extra)
                hint_value = schema_extra.get("rerun_artifact_format")
                if isinstance(hint_value, str):
                    rerun_format_hint = hint_value

            found_artifact_info: Optional[Dict[str, Any]] = None
            candidate_artifacts: List[Dict[str, Any]] = []

            # Search across all dependency steps for matching artifacts
            for dep_name in prerequisite_artifacts_by_step:
                dep_artifacts = prerequisite_artifacts_by_step.get(dep_name, {})
                for logical_name_to_try in artifact_names_to_try:
                    if logical_name_to_try in dep_artifacts:
                        # dep_artifacts[logical_name_to_try] should be the dict {path, type, size}
                        candidate_artifacts.append(dep_artifacts[logical_name_to_try])

            if not candidate_artifacts:
                # If still not found and it's required, check original params again (should be redundant now)
                if field_info.is_required() and field_name not in original_params:
                    return (
                        None,
                        None,
                        None,
                        f"Required input '{field_name}' for step '{step_name}' could not be found in prerequisite artifacts or original parameters.",
                    )
                continue  # Skip to next field if not required or found in params

            # --- Apply Hint and Resolve Ambiguity ---
            if rerun_format_hint:
                # Filter candidates by the format hint
                matching_artifacts: List[Dict[str, Any]] = [
                    a for a in candidate_artifacts if a.get("type") == rerun_format_hint
                ]
                if len(matching_artifacts) == 1:
                    found_artifact_info = matching_artifacts[0]
                    logger.debug(
                        f"Found unique artifact for '{field_name}' matching hint '{rerun_format_hint}': {found_artifact_info}"
                    )
                elif len(matching_artifacts) == 0:
                    available_formats: List[str] = list(
                        {a.get("type", "unknown") for a in candidate_artifacts}
                    )
                    error: RerunError = RerunArtifactFormatMismatchError(
                        step_name, field_name, str(rerun_format_hint), available_formats
                    )
                    return None, None, None, str(error)
                else:
                    # Should be rare if names are unique, but possible if multiple deps output same name/type
                    logger.warning(
                        f"Multiple artifacts found for '{field_name}' matching hint '{rerun_format_hint}': {matching_artifacts}. Using the first one."
                    )
                    found_artifact_info = matching_artifacts[0]
            else:
                # No hint provided
                logger.debug(
                    f"No hint for '{field_name}'. Candidates: {candidate_artifacts}"
                )  # DEBUG LOG
                if len(candidate_artifacts) == 1:
                    found_artifact_info = candidate_artifacts[0]
                    logger.debug(
                        f"Found unique artifact for '{field_name}' (no hint needed): {found_artifact_info}"
                    )
                else:
                    # Ambiguous without hint
                    available_formats_no_hint: List[str] = list(
                        {a.get("type", "unknown") for a in candidate_artifacts}
                    )
                    error = RerunAmbiguityError(
                        step_name, field_name, available_formats_no_hint
                    )
                    return None, None, None, str(error)
            # --- End Hint Logic ---

            # Load the selected artifact's data
            if found_artifact_info:
                artifact_path_str: Optional[str] = found_artifact_info.get("path")
                if artifact_path_str:
                    try:
                        # Attempt 1: Read using the path from history
                        try:
                            loaded_data = artifact_manager.read_artifact(
                                task_details["task_id"], artifact_path_str
                            )
                        except FileNotFoundError:
                            logger.warning(
                                f"Artifact not found at path from history: {artifact_path_str}. Trying default subdirs."
                            )
                            # Attempt 2: Try default subdirectories based on type
                            assumed_subdir: Optional[str] = found_artifact_info.get(
                                "type"
                            )  # Use stored type
                            if assumed_subdir and assumed_subdir != "unknown":
                                filename_only = Path(artifact_path_str).name
                                try:
                                    loaded_data = artifact_manager.read_artifact(
                                        task_details["task_id"],
                                        filename_only,
                                        subdir=assumed_subdir,
                                    )
                                except FileNotFoundError:
                                    logger.error(
                                        f"Artifact also not found in assumed subdir: {assumed_subdir}/{filename_only}"
                                    )
                                    raise FileNotFoundError(
                                        f"Artifact file '{artifact_path_str}' (or equivalent in subdir '{assumed_subdir}') for input '{field_name}' not found."
                                    ) from None
                                except Exception as e_subdir:
                                    raise RuntimeError(
                                        f"Error loading artifact '{filename_only}' from subdir '{assumed_subdir}': {e_subdir}"
                                    ) from e_subdir
                            else:
                                raise FileNotFoundError(
                                    f"Artifact file '{artifact_path_str}' for input '{field_name}' not found and no default subdir applicable."
                                ) from None

                        # Store the loaded data under the key the plugin *expects*
                        context[field_name] = loaded_data
                        logger.debug(
                            f"Loaded artifact '{artifact_path_str}' for context key '{field_name}'"
                        )

                    except FileNotFoundError as e:
                        return None, None, None, str(e)
                    except Exception as e:
                        return (
                            None,
                            None,
                            None,
                            f"Error loading artifact '{artifact_path_str}' for input '{field_name}': {e}",
                        )
                else:
                    return (
                        None,
                        None,
                        None,
                        f"History for artifact '{field_name}' is missing the 'path'.",
                    )
            # If we didn't find an artifact info but the field wasn't required, it's okay.
            # If it was required, the check at the beginning of the loop handled it.

    # --- Removed check for remaining required fields - now handled within loop ---

    # Return the INSTANTIATED plugin
    return context, plugin_instance, target_step_config, ""


async def execute_step_rerun(
    task_id: str, step_name: str, container: DependencyContainer
) -> Tuple[bool, str]:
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
    context, plugin_instance, step_config, error = await reconstruct_context(
        task_id, step_name, container
    )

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
            plugin=step_config.plugin,  # Ensure plugin name is recorded
        )
    except ValueError as e:
        # Task might not exist, let reconstruct_context handle it, but log here
        logger.warning(
            f"Could not update initial running status for {task_id}/{step_name}: {e}"
        )
        # Don't stop execution here, reconstruct_context will fail if task truly gone

    # Execute the step using the already instantiated plugin
    status = StepStatus.FAILED.value  # Default to failed
    error_msg = None
    try:
        # Update status before execution
        task_manager.update_step_progress(
            task_id=task_id,
            step_name=step_name,
            status=StepStatus.RUNNING.value,
            start_time=start_time,
            plugin=step_config.plugin,  # Ensure plugin name is recorded
        )

        # Execute the step using the already instantiated plugin
        plugin_name = getattr(plugin_instance, "NAME", "UnknownPlugin")
        logger.info(f"Running plugin {plugin_name} for step '{step_name}'")

        # --- Updated plugin invocation logic ---
        plugin_class = type(plugin_instance)
        input_model_attr = None

        # Check for InputModel class variable
        input_model = getattr(plugin_class, "InputModel", None)
        if (
            input_model is not None
            and isinstance(input_model, type)
            and issubclass(input_model, BaseModel)
        ):
            input_model_attr = input_model
        else:
            # Check for 'input' class variable (alternative naming)
            input_attr = getattr(plugin_class, "input", None)
            if (
                input_attr is not None
                and isinstance(input_attr, type)
                and issubclass(input_attr, BaseModel)
            ):
                input_model_attr = input_attr

        is_modern_by_input_attr = input_model_attr is not None
        expects_modern_signature = False

        if hasattr(plugin_class, "run") and callable(plugin_class.run):
            try:
                # For an *instance* method, inspect.signature() does not include self in parameters
                sig = inspect.signature(plugin_instance.run)
                run_params = list(sig.parameters.values())

                # Modern signature: def run(self, inputs: Model, context: Context) -> OutputModel
                # inspect.signature on BOUND method (plugin_instance.run) gives [inputs, context]
                if len(run_params) >= 2:  # inputs, context
                    inputs_param = run_params[0]
                    context_param = run_params[1]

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
                    f"Could not robustly determine run signature for {plugin_name} during rerun: {e_inspect}"
                )

        if is_modern_by_input_attr and expects_modern_signature:
            logger.debug(
                f"Rerun: Plugin {plugin_name} detected as modern. Instantiating input model."
            )
            # is_modern_by_input_attr is True only when input_model_attr is not None
            assert input_model_attr is not None
            InputModelToUse = input_model_attr
            try:
                input_model_fields = getattr(
                    InputModelToUse,
                    "model_fields",
                    getattr(InputModelToUse, "__fields__", {}),
                )
                # Params for the input model should come from the reconstructed context's data
                context_data = context.get_data()
                relevant_params_for_model = {
                    k: v for k, v in context_data.items() if k in input_model_fields
                }
                # Validate inputs by creating model instance (validation happens in constructor)
                InputModelToUse(**relevant_params_for_model)
                # Modern plugins expect validated inputs to be in the context
                # The plugin's run method will extract from context based on InputModel fields
                await plugin_instance.run(context)
            except Exception as e_modern_call:
                logger.error(
                    f"Rerun: Error preparing inputs or calling modern plugin {plugin_name}: {e_modern_call}",
                    exc_info=True,
                )
                raise
        else:
            # Plugin must have an InputModel or signature that expects inputs
            raise ValueError(
                f"Plugin {plugin_name} does not have a valid InputModel or does not expect inputs parameter. "
                f"Legacy plugins without Pydantic models are no longer supported."
            )
        # --- End of updated plugin invocation logic ---

        status = StepStatus.COMPLETED.value
        error_msg = None
        logger.info(f"Step '{step_name}' completed successfully.")
        success = True

    # Catch specific rerun errors
    except (RerunArtifactFormatMismatchError, RerunAmbiguityError) as rerun_error:
        status = StepStatus.FAILED.value
        error_msg = str(rerun_error)
        logger.error(f"Rerun configuration error for step '{step_name}': {error_msg}")
        success = False  # Indicate failure due to setup issue
    except Exception as e:
        status = StepStatus.FAILED.value
        error_msg = str(e)
        logger.error(
            f"Error during step '{step_name}' rerun execution: {e}", exc_info=True
        )
        success = False  # Indicate failure during execution
    finally:
        # Always update task history with final status and artifacts
        end_time = datetime.now(pytz.utc).timestamp()
        # Retrieve artifacts saved during this *rerun* execution
        rerun_saved_artifacts = []
        if hasattr(context, "get_saved_artifacts"):
            rerun_saved_artifacts = context.get_saved_artifacts()
        rerun_artifacts_dict_list = (
            [a.__dict__ for a in rerun_saved_artifacts]
            if rerun_saved_artifacts
            else None
        )

        try:
            task_manager.update_step_progress(
                task_id=task_id,
                step_name=step_name,
                status=status,
                error=error_msg,
                start_time=start_time,
                end_time=end_time,
                plugin=step_config.plugin,
                artifacts=rerun_artifacts_dict_list,  # Pass artifacts saved during rerun
            )
        except ValueError as e_update:
            logger.error(
                f"Failed to update final step progress for {task_id}/{step_name}: {e_update}"
            )

    # Ensure the second element is always a string
    return (
        success,
        error_msg or "",
    )  # Return error_msg if it's not None/empty, otherwise empty string
