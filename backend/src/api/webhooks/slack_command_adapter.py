import asyncio
import json  # For parsing plugin config
import logging
import shlex  # For robust command string parsing
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx  # Added for direct responses
from fastapi import Request
from slack_sdk.web.async_client import AsyncWebClient  # For file uploads

from src.config import settings
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.core.pipeline_definition import PipelineDefinition  # For HELP_PIPELINE
from src.services.plugin_service import PluginInfo  # For HELP_PLUGIN

from .base import WebhookAdapter

logger = logging.getLogger(__name__)


# Helper to format help messages
def _format_pipeline_help(pipeline_def: Optional[PipelineDefinition]) -> str:
    if not pipeline_def:
        return "Pipeline definition not found."

    help_text: str = f"*Pipeline: `{pipeline_def.id}`*\n"
    help_text += f"> {pipeline_def.description}\n\n"
    if pipeline_def.params:
        help_text += "*Parameters:*\n"
        for p_def in pipeline_def.params:
            param_type: str = p_def.type or "string"
            required_text: str = " (required)" if p_def.required else " (optional)"
            help_text += f"  - `{p_def.name}` (`{param_type}`){required_text}: {p_def.description}\n"
    else:
        help_text += "This pipeline takes no parameters.\n"
    return help_text


def _format_plugin_help(plugin_info: Optional[PluginInfo]) -> str:
    if not plugin_info:
        return "Plugin information not found."

    help_text: str = f"*Plugin: `{plugin_info.id}`*\n"
    help_text += f"> {plugin_info.description}\n\n"

    if plugin_info.input_types:
        help_text += "*Input Fields (for `key=value` parameters):*\n"
        for type_info in plugin_info.input_types:
            # For input fields, we assume they are optional unless explicitly marked by plugin logic.
            # The PluginInfo doesn't currently carry a 'required' flag for TypeInfo directly from Pydantic model fields.
            # This might need enhancement in PluginService if strict required checking is needed here.
            # For now, let a simple description suffice.
            description = type_info.description or "No description."
            help_text += f"  - `{type_info.name}` (`{type_info.type}`): {description}\n"
    else:
        help_text += "This plugin takes no direct input fields (or they are not detailed in PluginInfo).\n"

    help_text += "\n*Configuration (for `config='{json_string}'` parameter):*\n"
    if plugin_info.config_fields:
        for config_field in plugin_info.config_fields:
            field_type = config_field.type
            description = config_field.description or "No description."
            required_text = (
                " (required in config)"
                if config_field.required
                else " (optional in config)"
            )
            default_text = (
                f" (default: `{config_field.default_value}`)"
                if config_field.default_value is not None
                else ""
            )
            help_text += f"  - `{config_field.name}` (`{field_type}`){required_text}{default_text}: {description}\n"
    else:
        help_text += "This plugin has no specific configurable fields defined.\n"
    return help_text


class PraxisCommandAdapter(WebhookAdapter):
    # This adapter will not be tied to a single pipeline_id like the SlackAdapter for /analyze
    # It will dynamically determine if it's a pipeline or plugin run.

    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Parses the incoming Slack slash command for /praxis-run.
        Determines if it's a pipeline or plugin execution.
        Extracts target_id (pipeline_id or plugin_id) and parameters.
        """
        form_data = await request.form()
        command_text = str(form_data.get("text", "")).strip()
        invoked_command = str(
            form_data.get("command", "")
        )  # Get the invoked command like /praxis-run
        response_url = form_data.get("response_url")
        channel_id = form_data.get("channel_id")
        user_id = form_data.get(
            "user_id"
        )  # For potential future use (logging, permissions)

        logger.info(
            f"PraxisCommandAdapter.parse: Received command: {invoked_command} {command_text}"
        )
        logger.debug(
            "PraxisCommandAdapter.parse: Form data: {k: v for k, v in form_data.items()}"
        )

        params_for_core: Dict[str, Any] = {
            "raw_command_text": command_text,
            "invoked_command": invoked_command,
        }
        meta: Dict[str, Any] = {
            "response_url": response_url,
            "channel_id": channel_id,
            "user_id": user_id,
            "action_type": None,
            "target_id": None,
            "execution_params": {},
            "parsed_successfully": False,
            "message_for_user": "Could not parse command. Ensure syntax is correct.",
        }

        try:
            parts = shlex.split(command_text)

            if invoked_command == "/praxis-run":
                if not parts or len(parts) < 2:
                    meta["message_for_user"] = (
                        "Invalid /praxis-run structure. Must specify 'pipeline <id>' or 'plugin <id>'."
                    )
                    return params_for_core, meta
                action_type_str = parts[0].lower()
                target_id = parts[1]
                raw_params = parts[2:]
                meta["target_id"] = (
                    target_id  # Ensure target_id is set in meta for /praxis-run
                )

                execution_params: Dict[str, Any] = {}
                plugin_inputs: Dict[str, Any] = {}
                plugin_config: Optional[Dict[str, Any]] = None

                if action_type_str == "pipeline":
                    meta["action_type"] = "RUN_PIPELINE"
                    for param_str in raw_params:
                        if "=" not in param_str:
                            meta["message_for_user"] = (
                                f"Invalid parameter format for pipeline: '{param_str}'. Expected key=value."
                            )
                            return params_for_core, meta
                        key, value = param_str.split("=", 1)
                        execution_params[key.strip()] = value.strip()
                    meta["execution_params"] = execution_params

                elif action_type_str == "plugin":
                    meta["action_type"] = "RUN_PLUGIN"
                    for param_str in raw_params:
                        if "=" not in param_str:
                            meta["message_for_user"] = (
                                f"Invalid parameter format for plugin: '{param_str}'. Expected key=value or config='{{...}}'."
                            )
                            return params_for_core, meta

                        key, value = param_str.split("=", 1)
                        key = key.strip()
                        value = value.strip()

                        if key == "config":
                            try:
                                plugin_config = json.loads(value)
                            except json.JSONDecodeError as e:
                                logger.error(
                                    f"JSONDecodeError for plugin config: {value}, error: {e}"
                                )
                                meta["message_for_user"] = (
                                    f"Invalid JSON in 'config' parameter: {e}. Ensure it's a valid JSON string."
                                )
                                return params_for_core, meta
                            except Exception as e_cfg_parse:
                                logger.error(
                                    f"Error parsing plugin config JSON '{value}': {e_cfg_parse}"
                                )
                                meta["message_for_user"] = (
                                    f"Error parsing plugin config JSON. Ensure it is correctly formatted: {e_cfg_parse}"
                                )
                                return params_for_core, meta
                        else:
                            plugin_inputs[key] = value

                    meta["execution_params"] = {
                        "inputs": plugin_inputs,
                        "config": plugin_config if plugin_config is not None else {},
                    }
                else:
                    meta["message_for_user"] = (
                        f"For /praxis-run, unknown action type '{action_type_str}'. Must be 'pipeline' or 'plugin'."
                    )
                    return params_for_core, meta

            elif invoked_command == "/praxis-list":
                if not parts or len(parts) != 1:
                    meta["message_for_user"] = (
                        "Invalid /praxis-list usage. Expected '/praxis-list pipelines' or '/praxis-list plugins'."
                    )
                    return params_for_core, meta
                list_target: str = parts[0].lower()
                if list_target == "pipelines":
                    meta["action_type"] = "LIST_PIPELINES"
                elif list_target == "plugins":
                    meta["action_type"] = "LIST_PLUGINS"
                else:
                    meta["message_for_user"] = (
                        f"Unknown target for /praxis-list: '{list_target}'. Must be 'pipelines' or 'plugins'."
                    )
                    return params_for_core, meta

            elif invoked_command == "/praxis-help":
                if not parts or len(parts) != 2:
                    meta["message_for_user"] = (
                        "Invalid /praxis-help usage. Expected '/praxis-help pipeline <id>' or '/praxis-help plugin <id>'."
                    )
                    return params_for_core, meta
                help_type: str = parts[0].lower()
                target_id = parts[1]
                meta["target_id"] = target_id
                if help_type == "pipeline":
                    meta["action_type"] = "HELP_PIPELINE"
                elif help_type == "plugin":
                    meta["action_type"] = "HELP_PLUGIN"
                else:
                    meta["message_for_user"] = (
                        f"Unknown type for /praxis-help: '{help_type}'. Must be 'pipeline' or 'plugin'."
                    )
                    return params_for_core, meta

            else:
                meta["message_for_user"] = (
                    f"Unknown command: {invoked_command}. Supported commands: /praxis-run, /praxis-list, /praxis-help."
                )
                return params_for_core, meta

            meta["parsed_successfully"] = True
            meta["message_for_user"] = (
                f"Command '{invoked_command} {command_text}' parsed successfully."
            )
            logger.info(
                f"Successfully parsed command: Invoked: {invoked_command}, Action: {meta.get('action_type')}, Target: {meta.get('target_id')}, Params: {meta.get('execution_params')}"
            )

        except Exception as e:
            logger.error(
                f"Error parsing command '{invoked_command} {command_text}': {e}",
                exc_info=True,
            )
            meta["message_for_user"] = (
                f"An unexpected error occurred during command parsing: {e}"
            )

        params_for_core.update(
            {
                "action_type": meta.get("action_type"),
                "target_id": meta.get("target_id"),
                "execution_params": meta.get(
                    "execution_params"
                ),  # Ensure this is passed for run actions
            }
        )

        return params_for_core, meta

    async def run_pipeline_async(
        self, params: Dict[str, Any], meta: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Initiates the pipeline or plugin execution based on parsed parameters.

        For modal flows:
        - `params` (1st arg from background_tasks.add_task) is the `execution_params` dict from the router (e.g., {"params": {"url": "..."}}).
        - `meta` (2nd arg from background_tasks.add_task) is the `adapter_meta` dict from the router, which contains
          the true `action_type`, `target_id`, and the same `execution_params` under its "execution_params" key.

        For direct slash command flows (e.g., /praxis-run pipeline my_pipeline foo=bar):
        - `params` (1st arg) is the output of `self.parse()` when called by the router for /slack_praxis_command.
        - `meta` (2nd arg) is also the output of `self.parse()` (the second element of the tuple).
        """
        logger.info("PraxisCommandAdapter.run_pipeline_async: ---- START ----")
        logger.info(f"  Initial raw 'params' (1st arg to func): {json.dumps(params)}")
        logger.info(f"  Initial raw 'meta' (2nd arg to func): {json.dumps(meta)}")

        final_action_type: Optional[str] = None
        final_target_id: Optional[str] = None
        final_execution_args: Dict[str, Any] = {}
        parsed_successfully: bool = False
        message_for_user: str = "Processing your request..."
        response_url = meta.get("response_url")  # Common for both flows

        # Try to determine if this is from the modal flow (pre-parsed in meta)
        action_type_from_modal_meta = meta.get("action_type")
        target_id_from_modal_meta = meta.get("target_id")
        execution_args_from_modal_meta = meta.get("execution_params")

        if (
            action_type_from_modal_meta
            and target_id_from_modal_meta
            and execution_args_from_modal_meta is not None
            and action_type_from_modal_meta in ["RUN_PIPELINE", "RUN_PLUGIN"]
        ):
            logger.info(
                "  Source: Modal/Interactive flow (identified by 'meta' containing execution details)."
            )
            final_action_type = action_type_from_modal_meta
            final_target_id = target_id_from_modal_meta
            final_execution_args = execution_args_from_modal_meta
            parsed_successfully = True
            command_text_for_log = meta.get("command_text", "N/A in modal flow")
            logger.info(
                f"    Modal Flow Data: Action: {final_action_type}, Target: {final_target_id}, CmdText: '{command_text_for_log}'"
            )
            # Ack message for modal flow is handled by the view_submission response itself.
        else:
            # Source: Direct slash command. 'params' and 'meta' are direct outputs from self.parse()
            logger.info(
                "  Source: Direct slash command (identified by 'meta' not matching modal flow structure)."
            )
            final_action_type = params.get("action_type")
            final_target_id = params.get("target_id")
            final_execution_args = params.get("execution_params", {})
            parsed_successfully = meta.get("parsed_successfully", False)
            message_for_user = meta.get("message_for_user", "Could not parse command.")
            invoked_command_for_log = params.get(
                "invoked_command", "Unknown direct command"
            )
            raw_text_for_log = params.get("raw_command_text", "")
            command_text_for_log = (
                f"{invoked_command_for_log} {raw_text_for_log}".strip()
            )
            logger.info(
                f"    Direct Command Data: Action: {final_action_type}, Target: {final_target_id}, ParsedOK: {parsed_successfully}, Msg: '{message_for_user}'"
            )

        container: DependencyContainer = DependencyContainer()
        direct_response_text: Optional[str] = None

        # Handle LIST/HELP commands (which don't create tasks, respond directly)
        if final_action_type == "LIST_PIPELINES":
            pipeline_registry = container.get_pipeline_registry()
            pipelines: Dict[str, PipelineDefinition] = pipeline_registry.get_all()
            if pipelines:
                output: str = "*Available Pipelines:*\\n"
                for pid, pdef in pipelines.items():
                    output += f"  - `{pid}`: {pdef.description}\\n"
                direct_response_text = output
            else:
                direct_response_text = "No pipelines found."
        elif final_action_type == "LIST_PLUGINS":
            plugin_service = container.get_plugin_service()
            plugins_info: list[PluginInfo] = plugin_service.get_all_plugin_info()
            if plugins_info:
                output = "*Available Plugins:*\\n"
                for pinfo in plugins_info:
                    output += f"  - `{pinfo.id}`: {pinfo.description}\\n"
                direct_response_text = output
            else:
                direct_response_text = "No plugins found."
        elif final_action_type == "HELP_PIPELINE":
            pipeline_registry = container.get_pipeline_registry()
            pipeline_def: Optional[PipelineDefinition] = (
                pipeline_registry.get(final_target_id) if final_target_id else None
            )
            if pipeline_def:
                direct_response_text = _format_pipeline_help(pipeline_def)
            else:
                direct_response_text = f"Pipeline '{final_target_id}' not found."
        elif final_action_type == "HELP_PLUGIN":
            plugin_service = container.get_plugin_service()
            plugin_info_obj: Optional[PluginInfo] = None
            display_target_id = "(unknown id)"
            if final_target_id:
                plugin_info_obj = plugin_service.get_plugin_info_by_id(final_target_id)
                display_target_id = final_target_id

            if plugin_info_obj:
                direct_response_text = _format_plugin_help(plugin_info_obj)
            else:
                direct_response_text = f"Plugin '{display_target_id}' not found."

        if direct_response_text is not None:
            logger.info(
                f"  Action is List/Help. Sending direct response for {final_action_type}."
            )
            if response_url:
                try:
                    async with httpx.AsyncClient(timeout=1800.0) as client:
                        await client.post(
                            response_url,
                            json={
                                "text": direct_response_text,
                                "response_type": "ephemeral",
                            },
                        )
                    logger.info(
                        f"    Sent direct response for {final_action_type} to {response_url}"
                    )
                except Exception as e:
                    logger.error(
                        f"    Failed to send direct response for {final_action_type} to Slack: {e}"
                    )
            logger.info(
                "PraxisCommandAdapter.run_pipeline_async: ---- END (Direct List/Help Response) ----"
            )
            return {
                "task_id": None,
                "status": "completed_direct_response",
                "message": "Direct response sent.",
            }

        # For RUN_PIPELINE or RUN_PLUGIN from direct command, send initial ack.
        # Modal flow acks are part of the modal update/clear response.
        # i.e. if it was a direct command (not coming from a modal)
        if response_url and not (
            action_type_from_modal_meta
            and target_id_from_modal_meta
            and execution_args_from_modal_meta is not None
            and action_type_from_modal_meta in ["RUN_PIPELINE", "RUN_PLUGIN"]
        ):
            # This is from self.parse()
            ack_message_text: str = message_for_user

            if (
                parsed_successfully
                and final_action_type in ["RUN_PIPELINE", "RUN_PLUGIN"]
                and final_target_id
            ):
                ack_message_text = f"Received: Running {final_action_type.replace('RUN_', '').lower()} '{final_target_id}'. Task ID will follow."

            logger.info(
                f"  Sending ephemeral ack for direct command: '{ack_message_text}'"
            )
            try:
                async with httpx.AsyncClient(timeout=1800.0) as client:
                    await client.post(
                        response_url,
                        json={
                            "text": ack_message_text,
                            "response_type": "ephemeral",
                        },
                    )
            except Exception as e_ack:
                logger.error(
                    f"    Failed to send immediate ack for direct command: {e_ack}"
                )

        logger.info(
            "PraxisCommandAdapter.run_pipeline_async: Proceeding to execution logic."
        )
        logger.info(
            f"  Final Action: {final_action_type}, Final Target: {final_target_id}, Parsed OK: {parsed_successfully}"
        )
        logger.debug(f"  Final Execution Args: {json.dumps(final_execution_args)}")

        if not parsed_successfully:
            logger.error(
                "  Final determination: Parsing failed or required info missing. Cannot proceed with execution."
            )
            logger.info(
                "PraxisCommandAdapter.run_pipeline_async: ---- END (Parsing Failed) ----"
            )
            return {
                "task_id": None,
                "status": "failed",
                "error": "Command parsing failed",
                "message": message_for_user,
            }

        # At this point, only RUN_PIPELINE or RUN_PLUGIN should proceed.
        if (
            final_action_type not in ["RUN_PIPELINE", "RUN_PLUGIN"]
            or not final_target_id
        ):
            logger.error(
                f"  Execution logic reached with invalid action/target. Action: {final_action_type}, Target: {final_target_id}"
            )
            logger.info(
                "PraxisCommandAdapter.run_pipeline_async: ---- END (Invalid Action for Execution) ----"
            )
            return {
                "task_id": None,
                "status": "failed",
                "error": "Internal error: Invalid action for execution.",
            }

        try:
            if final_action_type == "RUN_PIPELINE":
                pipeline_params_dict: Dict[str, Any] = final_execution_args.get(
                    "params", {}
                )
                logger.info(
                    f"  Executing pipeline: {final_target_id} with params: {pipeline_params_dict}"
                )
                orchestrator = container.get_orchestrator()
                task_manager = container.get_task_manager()

                task_id_val: str = task_manager.create_task(
                    pipeline_id=final_target_id, params=pipeline_params_dict
                )
                context: PipelineContext = PipelineContext(
                    task_id=task_id_val,
                    artifact_manager=container.get_artifact_manager(),
                )
                context.update(pipeline_params_dict)

                asyncio.create_task(orchestrator.run_pipeline(final_target_id, context))

                logger.info(
                    f"  Pipeline {final_target_id} initiated. Task ID: {task_id_val}"
                )
                logger.info(
                    "PraxisCommandAdapter.run_pipeline_async: ---- END (Pipeline Task Created) ----"
                )
                return {
                    "task_id": task_id_val,
                    "status": "pending",
                    "message": f"Pipeline {final_target_id} started.",
                }

            if final_action_type == "RUN_PLUGIN":
                plugin_inputs: Dict[str, Any] = final_execution_args.get("inputs", {})
                plugin_config: Optional[Dict[str, Any]] = final_execution_args.get(
                    "config"
                )
                logger.info(
                    f"  Executing plugin: {final_target_id} with inputs: {plugin_inputs}, config: {plugin_config}"
                )
                plugin_executor_service = container.get_plugin_execution_service()

                # plugin_inputs is already typed as Dict[str, Any]

                task_id_val = await plugin_executor_service.run_plugin_as_task(
                    plugin_id=final_target_id,
                    inputs=plugin_inputs,
                    config=plugin_config,
                )
                logger.info(
                    f"  Plugin {final_target_id} initiated. Task ID: {task_id_val}"
                )
                logger.info(
                    "PraxisCommandAdapter.run_pipeline_async: ---- END (Plugin Task Created) ----"
                )
                return {
                    "task_id": task_id_val,
                    "status": "pending",
                    "message": f"Plugin {final_target_id} execution started.",
                }

            # This else should not be reached if logic above is correct
            logger.error(
                f"  Reached unexpected point in execution logic with action: {final_action_type}"
            )
            return {
                "task_id": None,
                "status": "failed",
                "error": "Internal error: Unexpected execution state.",
            }

        except Exception as e:
            logger.error(
                f"  Error during '{final_action_type}' for target '{final_target_id}': {e}",
                exc_info=True,
            )
            logger.info(
                "PraxisCommandAdapter.run_pipeline_async: ---- END (Execution Exception) ----"
            )
            return {
                "task_id": None,
                "status": "failed",
                "error": str(e),
                "message": f"An error occurred while trying to process your command for {final_target_id if final_target_id else 'unknown target'}.",
            }

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        # Ensure this is the very first line for entry logging
        logger.info("PraxisCommandAdapter.respond: ---- METHOD ENTRY ----")
        try:
            # Log raw arguments immediately
            logger.info(
                f"PraxisCommandAdapter.respond: Received result arg: {json.dumps(result, default=str)}"
            )
            logger.info(
                f"PraxisCommandAdapter.respond: Received extras arg: {json.dumps(extras, default=str)}"
            )
        except Exception as e_log_args:
            logger.error(
                f"PraxisCommandAdapter.respond: Error logging initial args: {e_log_args}"
            )

        task_id: Optional[str] = result.get("task_id")
        response_url: Optional[str] = extras.get("response_url")
        channel_id: Optional[str] = extras.get("channel_id")
        user_id: Optional[str] = extras.get("user_id")
        # Get thread_ts if available, for replying in thread
        thread_ts: Optional[str] = extras.get("thread_ts")

        if not task_id:
            logger.debug(
                f"PraxisCommandAdapter.respond: No task_id in result or direct response. Skipping. Result: {result}"
            )
            return

        logger.info(
            f"PraxisCommandAdapter.respond: Task {task_id} processing. Extras received: {json.dumps(extras)}"
        )

        if not channel_id:
            logger.error(
                f"PraxisCommandAdapter.respond: Missing channel_id for task {task_id}. Cannot upload files or send final status to channel."
            )
            if response_url:
                try:
                    async with httpx.AsyncClient(timeout=1800.0) as client:
                        # Use a more informative ephemeral message via response_url
                        await client.post(
                            response_url,
                            json={
                                "text": f"Task {task_id[:8]} processing complete. Channel ID was missing, so detailed results/files could not be posted to the channel.",
                                "response_type": "ephemeral",
                            },
                        )
                    logger.info(
                        f"Sent fallback ephemeral message to response_url for task {task_id} due to missing channel_id."
                    )
                except Exception as e_resp_url:
                    logger.error(
                        f"Failed to send fallback ephemeral message to response_url: {e_resp_url}"
                    )
            return

        container: DependencyContainer = DependencyContainer()
        task_manager = container.get_task_manager()
        slack_client: AsyncWebClient = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)

        final_summary_message: str = f"Task '{task_id[:8]}' processing finished."
        uploaded_files_info: list[str] = []
        failed_uploads_info: list[str] = []
        max_attempts: int = 120  # Increased from 60 to 120
        poll_interval: float = 0.5

        # Initialize these variables outside the try block so they're always defined
        task_status: Optional[str] = None
        task_error_detail: Optional[str] = None
        task_artifacts: Dict[str, Any] = {}

        try:
            for attempt in range(max_attempts):
                logger.debug(
                    f"Polling task {task_id}, attempt {attempt + 1}/{max_attempts}"
                )
                task_details: Optional[Dict[str, Any]] = task_manager.get_task_details(
                    task_id
                )

                if not task_details:
                    logger.warning(
                        f"Task {task_id} details not found (yet?). Attempt {attempt + 1}"
                    )
                    if attempt > 10:
                        final_summary_message = f"Sorry, could not retrieve status for task '{task_id}' after several attempts."
                        break
                    await asyncio.sleep(poll_interval)
                    continue

                task_status = task_details.get("status")
                logger.debug(f"Task {task_id} status: {task_status}")

                if task_status == "completed":
                    logger.info(f"Task {task_id} completed.")
                    task_artifacts = task_details.get("artifacts", {})
                    logger.info(
                        f"PraxisCommandAdapter.respond: Task {task_id} - Artifacts found in task_details: {json.dumps(task_artifacts, indent=2)}"
                    )
                    final_summary_message = (
                        f"✅ Task '{task_id[:8]}' completed successfully."
                    )
                    break
                if task_status == "failed":
                    task_error_detail = task_details.get(
                        "error", "Unknown error leading to failure."
                    )
                    logger.error(f"Task {task_id} failed. Error: {task_error_detail}")
                    final_summary_message = (
                        f"❌ Task '{task_id[:8]}' failed.\nError: `{task_error_detail}`"
                    )
                    break
                if task_status == "cancelled":
                    logger.warning(f"Task {task_id} was cancelled.")
                    final_summary_message = f" Task '{task_id[:8]}' was cancelled."
                    break

                await asyncio.sleep(poll_interval)
            else:  # Loop finished without break (timeout)
                logger.warning(f"Task {task_id} timed out. Last status: {task_status}")
                final_summary_message = f" Task '{task_id[:8]}' is taking longer than expected. Current status: {task_status}. Please check its details later."

            # --- Artifact Uploading (if completed and artifacts exist) ---
            if task_status == "completed" and task_artifacts:
                logger.info(
                    f"Task {task_id} completed with {len(task_artifacts)} artifacts. Attempting to upload key artifacts."
                )
                logger.debug(
                    f"Task {task_id} artifacts dictionary: {json.dumps(task_artifacts, indent=2)}"
                )

                # Prioritize specific text/json artifacts to upload
                # You can expand this list or make it more dynamic
                key_artifact_names = [
                    "summary.txt",
                    "summary.json",
                    "chapters.txt",
                    "chapters.json",
                    "overview.txt",
                    "overview.json",
                    "qa.txt",
                    "qa.json",
                    "text.txt",
                    "metadata.json",
                ]  # From web_scrape

                artifacts_to_upload_explicitly = []
                for kname in key_artifact_names:
                    if kname in task_artifacts:
                        artifacts_to_upload_explicitly.append(kname)

                # Fallback: if no key artifacts found, try to upload first few generic .txt/.json if any
                if not artifacts_to_upload_explicitly:
                    generic_found = 0
                    for name, _ in task_artifacts.items():
                        if name.lower().endswith((".txt", ".json", ".log", ".md")):
                            artifacts_to_upload_explicitly.append(name)
                            generic_found += 1
                            if (
                                generic_found >= 3
                            ):  # Limit to uploading a few generic ones
                                break

                if not artifacts_to_upload_explicitly:
                    final_summary_message += (
                        "\nNo specific artifacts prioritized for direct upload."
                    )
                else:
                    final_summary_message += f"\nAttempting to upload {len(artifacts_to_upload_explicitly)} artifact(s)..."

                for art_name in artifacts_to_upload_explicitly:
                    art_info = task_artifacts.get(art_name)
                    if not art_info:
                        continue

                    try:
                        raw_path: str = art_info.get("path", art_name)
                        path_obj: Path = Path(raw_path)
                        path_parts: tuple[str, ...] = path_obj.parts

                        subdir: str = (
                            str(Path(*path_parts[:-1])) if len(path_parts) > 1 else ""
                        )
                        filename_to_read: str = (
                            path_parts[-1] if path_parts else raw_path
                        )
                        if not filename_to_read and raw_path:
                            filename_to_read = raw_path

                        logger.info(
                            f"Attempting to read artifact: task_id='{task_id}', filename='{filename_to_read}', subdir='{subdir}'"
                        )
                        # Rename to reflect it might not be bytes
                        content_from_artifact: Any = (
                            task_manager.artifact_manager.read_artifact(
                                task_id, filename_to_read, subdir=subdir
                            )
                        )

                        if content_from_artifact is None:
                            logger.warning(
                                f"Read artifact returned None for task_id='{task_id}', filename='{filename_to_read}', subdir='{subdir}'"
                            )
                            failed_uploads_info.append(f"`{art_name}` (read as None)")
                            continue
                        # Allow empty string or empty list/dict to proceed for type checking
                        # if not content_from_artifact: # This check is problematic for empty lists/dicts that are valid
                        #     logger.warning(f"Read artifact returned empty content for task_id='{task_id}', filename='{filename_to_read}', subdir='{subdir}'")
                        #     failed_uploads_info.append(f"`{art_name}` (read as empty)")
                        #     continue
                        logger.info(
                            f"Successfully read artifact: task_id='{task_id}', filename='{filename_to_read}', subdir='{subdir}'. Type: {type(content_from_artifact)}."
                        )

                        upload_filename: str = (
                            art_name  # Use the artifact key name as the Slack filename
                        )
                        initial_comment_text = f"Artifact '{upload_filename}' from task {task_id[:8]} executed by <@{user_id}>."

                        content_for_upload: Optional[str] = None
                        binary_content_for_upload: Optional[bytes] = None

                        if art_name.lower().endswith((".txt", ".log", ".md")):
                            if isinstance(content_from_artifact, str):
                                content_for_upload = content_from_artifact
                            elif isinstance(content_from_artifact, bytes):
                                content_for_upload = content_from_artifact.decode(
                                    "utf-8", errors="replace"
                                )
                            else:
                                logger.warning(
                                    f"Unexpected type {type(content_from_artifact)} for text artifact {art_name}. Skipping."
                                )
                                failed_uploads_info.append(
                                    f"`{art_name}` (unexpected type: {type(content_from_artifact)})"
                                )
                                continue

                            if not content_for_upload.strip():
                                logger.info(
                                    f"Skipping upload of empty text artifact: {art_name}"
                                )
                                failed_uploads_info.append(f"`{art_name}` (empty)")
                                continue

                            upload_params_text = {
                                "channel": channel_id,
                                "content": content_for_upload,
                                "filename": upload_filename,
                                "initial_comment": initial_comment_text,
                                "title": upload_filename,
                            }
                            logger.info(
                                f"Attempting to upload TEXT artifact {upload_filename} to channel {channel_id}. Params: {json.dumps(upload_params_text, default=lambda _: '<content_omitted>')}"
                            )
                            upload_response = await slack_client.files_upload_v2(
                                channel=channel_id,
                                content=content_for_upload,
                                filename=upload_filename,
                                initial_comment=initial_comment_text,
                                title=upload_filename,
                            )

                        elif art_name.lower().endswith(".json"):
                            temp_content_str: Optional[str] = None
                            if isinstance(content_from_artifact, (dict, list)):
                                temp_content_str = json.dumps(
                                    content_from_artifact, indent=2
                                )
                            elif isinstance(content_from_artifact, str):
                                temp_content_str = content_from_artifact  # Assume it's already a JSON string
                            elif isinstance(content_from_artifact, bytes):
                                temp_content_str = content_from_artifact.decode(
                                    "utf-8", errors="replace"
                                )
                            else:
                                logger.warning(
                                    f"Unexpected type {type(content_from_artifact)} for JSON artifact {art_name}. Skipping."
                                )
                                failed_uploads_info.append(
                                    f"`{art_name}` (unexpected type: {type(content_from_artifact)})"
                                )
                                continue

                            if not temp_content_str.strip():
                                logger.info(
                                    f"Skipping upload of empty JSON artifact: {art_name}"
                                )
                                failed_uploads_info.append(f"`{art_name}` (empty)")
                                continue

                            # Validate JSON before uploading to avoid Slack errors with malformed JSON files
                            try:
                                json.loads(temp_content_str)  # Test if it's valid JSON
                                content_for_upload = temp_content_str
                            except json.JSONDecodeError:
                                logger.warning(
                                    f"Artifact {art_name} is not valid JSON after processing. Uploading as plain text snippet. Original type: {type(content_from_artifact)}"
                                )
                                content_for_upload = f"--- Content of {art_name} (was not valid JSON) ---\n{temp_content_str}"
                                upload_filename = f"{art_name}.txt"  # Upload as .txt if not valid JSON

                            upload_params_json = {
                                "channel": channel_id,
                                "content": content_for_upload,
                                "filename": upload_filename,
                                "initial_comment": initial_comment_text,
                                "title": upload_filename,
                            }
                            logger.info(
                                f"Attempting to upload JSON (or .txt fallback) artifact {upload_filename} to channel {channel_id}. Params: {json.dumps(upload_params_json, default=lambda _: '<content_omitted>')}"
                            )
                            upload_response = await slack_client.files_upload_v2(
                                channel=channel_id,
                                content=content_for_upload,
                                filename=upload_filename,
                                initial_comment=initial_comment_text,
                                title=upload_filename,
                            )
                        else:  # For other binary types, if any are prioritized
                            if isinstance(content_from_artifact, bytes):
                                binary_content_for_upload = content_from_artifact
                            else:
                                logger.warning(
                                    f"Unexpected type {type(content_from_artifact)} for binary artifact {art_name}. Expected bytes. Skipping."
                                )
                                failed_uploads_info.append(
                                    f"`{art_name}` (unexpected type for binary: {type(content_from_artifact)})"
                                )
                                continue

                            if not binary_content_for_upload:
                                logger.info(
                                    f"Skipping upload of empty binary artifact: {art_name}"
                                )
                                failed_uploads_info.append(
                                    f"`{art_name}` (empty binary)"
                                )
                                continue

                            upload_params_binary = {
                                "channel": channel_id,
                                "file": binary_content_for_upload,  # Pass bytes directly for `file` param
                                "filename": upload_filename,
                                "initial_comment": initial_comment_text,
                                "title": upload_filename,
                            }
                            logger.info(
                                f"Attempting to upload BINARY artifact {upload_filename} to channel {channel_id}. Params: {{'channel': '{channel_id}', 'filename': '{upload_filename}', 'initial_comment': '{initial_comment_text}', 'title': '{upload_filename}', 'file_content_length': len(binary_content_for_upload)}}"
                            )
                            upload_response = await slack_client.files_upload_v2(
                                channel=channel_id,
                                file=binary_content_for_upload,
                                filename=upload_filename,
                                initial_comment=initial_comment_text,
                                title=upload_filename,
                            )

                        logger.info(
                            f"Slack API response for uploading {upload_filename}: {upload_response}"
                        )
                        if upload_response.get("ok"):
                            uploaded_files_info.append(f"`{upload_filename}`")
                            logger.info(
                                f"Successfully uploaded artifact: {upload_filename} to channel {channel_id}"
                            )
                        else:
                            logger.error(
                                f"Failed to upload artifact {upload_filename}: {upload_response.get('error')}"
                            )
                            failed_uploads_info.append(
                                f"`{upload_filename}` (error: {upload_response.get('error')})"
                            )
                    except Exception as e_upload:
                        logger.error(
                            f"Error preparing/uploading artifact {art_name} for task {task_id}: {e_upload}",
                            exc_info=True,
                        )
                        failed_uploads_info.append(
                            f"`{art_name}` (server error during prep/upload)"
                        )

        except Exception as e_poll:
            logger.error(
                f"Error during task polling/artifact processing for {task_id}: {e_poll}",
                exc_info=True,
            )
            final_summary_message = f"An server error occurred while checking status or processing artifacts for task '{task_id[:8]}'."

        # --- Final Summary Message Construction ---
        if uploaded_files_info:
            final_summary_message += (
                "\nUploaded files: " + ", ".join(uploaded_files_info) + "."
            )
        if failed_uploads_info:
            final_summary_message += (
                "\nFailed/skipped uploads: " + ", ".join(failed_uploads_info) + "."
            )
        if (
            task_status == "completed"
            and not task_artifacts
            and not uploaded_files_info
            and not failed_uploads_info
        ):
            final_summary_message += "\nNo artifacts were generated by this task."
        elif (
            task_status == "completed"
            and task_artifacts
            and not uploaded_files_info
            and not failed_uploads_info
        ):
            final_summary_message += "\nArtifacts were generated but none were prioritized for direct upload."

        logger.info(
            f"Final summary message for task {task_id} to channel {channel_id}: {final_summary_message}"
        )

        try:
            # Send the final textual summary to the channel
            await slack_client.chat_postMessage(
                channel=channel_id, text=final_summary_message, thread_ts=thread_ts
            )
            logger.info(
                f"Sent final summary message for task {task_id} to channel {channel_id}."
            )
        except Exception as e_slack_send:
            logger.error(
                f"Failed to send final summary message to Slack channel {channel_id} for task {task_id}: {e_slack_send}",
                exc_info=True,
            )
            # Fallback to response_url if channel post fails and response_url is different or available
            if response_url and (
                not channel_id
                or extras.get("original_response_url_type") == "ephemeral"
            ):  # Avoid double posting if response_url was for the channel already
                try:
                    async with httpx.AsyncClient(timeout=1800.0) as client_http:
                        await client_http.post(
                            response_url,
                            json={
                                "text": final_summary_message,
                                "response_type": "ephemeral",
                            },
                        )
                    logger.info(
                        f"Successfully sent final summary via fallback response_url for task {task_id}."
                    )
                except Exception as e_fallback:
                    logger.error(
                        f"Failed to send final summary via fallback response_url for task {task_id}: {e_fallback}"
                    )
