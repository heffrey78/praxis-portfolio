from typing import Any, Dict, Tuple, Optional
from fastapi import Request
import logging
import shlex # For robust command string parsing
import json # For parsing plugin config
import asyncio
import httpx # Added for direct responses
from pathlib import Path

from .base import WebhookAdapter
from src.core.dependency_container import DependencyContainer
from src.config import settings
from src.core.context import PipelineContext
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition # For HELP_PIPELINE
from src.services.plugin_service import PluginInfo # For HELP_PLUGIN

logger = logging.getLogger(__name__)

# Helper to format help messages
def _format_pipeline_help(pipeline_def: PipelineDefinition) -> str:
    if not pipeline_def:
        return "Pipeline definition not found."
    
    help_text = f"*Pipeline: `{pipeline_def.id}`*\n"
    help_text += f"> {pipeline_def.description}\n\n"
    if pipeline_def.params:
        help_text += "*Parameters:*\n"
        for p_def in pipeline_def.params:
            param_type = p_def.type or "string"
            required_text = " (required)" if p_def.required else " (optional)"
            help_text += f"  - `{p_def.name}` (`{param_type}`){required_text}: {p_def.description}\n"
    else:
        help_text += "This pipeline takes no parameters.\n"
    return help_text

def _format_plugin_help(plugin_info: PluginInfo) -> str:
    if not plugin_info:
        return "Plugin information not found."

    help_text = f"*Plugin: `{plugin_info.id}`*\n"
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
            required_text = " (required in config)" if config_field.required else " (optional in config)"
            default_text = f" (default: `{config_field.default_value}`)" if config_field.default_value is not None else ""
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
        invoked_command = str(form_data.get("command", "")) # Get the invoked command like /praxis-run
        response_url = form_data.get("response_url")
        channel_id = form_data.get("channel_id")
        user_id = form_data.get("user_id") # For potential future use (logging, permissions)
        
        logger.info(f"PraxisCommandAdapter.parse: Received command: {invoked_command} {command_text}")
        logger.debug(f"PraxisCommandAdapter.parse: Form data: {{k: v for k, v in form_data.items()}}")

        params_for_core: Dict[str, Any] = {"raw_command_text": command_text, "invoked_command": invoked_command}
        meta: Dict[str, Any] = {
            "response_url": response_url,
            "channel_id": channel_id,
            "user_id": user_id,
            "action_type": None,
            "target_id": None,
            "execution_params": {},
            "parsed_successfully": False,
            "message_for_user": "Could not parse command. Ensure syntax is correct."
        }

        try:
            parts = shlex.split(command_text)

            if invoked_command == "/praxis-run":
                if not parts or len(parts) < 2:
                    meta["message_for_user"] = "Invalid /praxis-run structure. Must specify 'pipeline <id>' or 'plugin <id>'."
                    return params_for_core, meta
                action_type_str = parts[0].lower()
                target_id = parts[1]
                raw_params = parts[2:]
                meta["target_id"] = target_id # Ensure target_id is set in meta for /praxis-run

                execution_params: Dict[str, Any] = {}
                plugin_inputs: Dict[str, Any] = {}
                plugin_config: Optional[Dict[str, Any]] = None

                if action_type_str == "pipeline":
                    meta["action_type"] = "RUN_PIPELINE"
                    for param_str in raw_params:
                        if "=" not in param_str:
                            meta["message_for_user"] = f"Invalid parameter format for pipeline: '{param_str}'. Expected key=value."
                            return params_for_core, meta
                        key, value = param_str.split("=", 1)
                        execution_params[key.strip()] = value.strip()
                    meta["execution_params"] = execution_params

                elif action_type_str == "plugin":
                    meta["action_type"] = "RUN_PLUGIN"
                    for param_str in raw_params:
                        if "=" not in param_str:
                            meta["message_for_user"] = f"Invalid parameter format for plugin: '{param_str}'. Expected key=value or config='{{...}}'."
                            return params_for_core, meta
                        
                        key, value = param_str.split("=", 1)
                        key = key.strip()
                        value = value.strip()

                        if key == "config":
                            try:
                                plugin_config = json.loads(value)
                            except json.JSONDecodeError as e:
                                logger.error(f"JSONDecodeError for plugin config: {value}, error: {e}")
                                meta["message_for_user"] = f"Invalid JSON in 'config' parameter: {e}. Ensure it's a valid JSON string."
                                return params_for_core, meta
                            except Exception as e_cfg_parse: 
                                logger.error(f"Error parsing plugin config JSON '{value}': {e_cfg_parse}")
                                meta["message_for_user"] = f"Error parsing plugin config JSON. Ensure it is correctly formatted: {e_cfg_parse}"
                                return params_for_core, meta
                        else:
                            plugin_inputs[key] = value
                    
                    meta["execution_params"] = {"inputs": plugin_inputs, "config": plugin_config if plugin_config is not None else {}}
                else:
                    meta["message_for_user"] = f"For /praxis-run, unknown action type '{action_type_str}'. Must be 'pipeline' or 'plugin'."
                    return params_for_core, meta

            elif invoked_command == "/praxis-list":
                if not parts or len(parts) != 1:
                    meta["message_for_user"] = "Invalid /praxis-list usage. Expected '/praxis-list pipelines' or '/praxis-list plugins'."
                    return params_for_core, meta
                list_target = parts[0].lower()
                if list_target == "pipelines":
                    meta["action_type"] = "LIST_PIPELINES"
                elif list_target == "plugins":
                    meta["action_type"] = "LIST_PLUGINS"
                else:
                    meta["message_for_user"] = f"Unknown target for /praxis-list: '{list_target}'. Must be 'pipelines' or 'plugins'."
                    return params_for_core, meta
            
            elif invoked_command == "/praxis-help":
                if not parts or len(parts) != 2:
                    meta["message_for_user"] = "Invalid /praxis-help usage. Expected '/praxis-help pipeline <id>' or '/praxis-help plugin <id>'."
                    return params_for_core, meta
                help_type = parts[0].lower()
                target_id = parts[1]
                meta["target_id"] = target_id
                if help_type == "pipeline":
                    meta["action_type"] = "HELP_PIPELINE"
                elif help_type == "plugin":
                    meta["action_type"] = "HELP_PLUGIN"
                else:
                    meta["message_for_user"] = f"Unknown type for /praxis-help: '{help_type}'. Must be 'pipeline' or 'plugin'."
                    return params_for_core, meta
            
            else:
                meta["message_for_user"] = f"Unknown command: {invoked_command}. Supported commands: /praxis-run, /praxis-list, /praxis-help."
                return params_for_core, meta
            
            meta["parsed_successfully"] = True
            meta["message_for_user"] = f"Command '{invoked_command} {command_text}' parsed successfully."
            logger.info(f"Successfully parsed command: Invoked: {invoked_command}, Action: {meta.get('action_type')}, Target: {meta.get('target_id')}, Params: {meta.get('execution_params')}")

        except Exception as e:
            logger.error(f"Error parsing command '{invoked_command} {command_text}': {e}", exc_info=True)
            meta["message_for_user"] = f"An unexpected error occurred during command parsing: {e}"

        params_for_core.update({
            "action_type": meta.get("action_type"),
            "target_id": meta.get("target_id"),
            "execution_params": meta.get("execution_params") # Ensure this is passed for run actions
        })
        
        return params_for_core, meta

    async def run_pipeline_async(self, params: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
        """
        Initiates the pipeline or plugin execution based on parsed parameters.
        This will eventually call the appropriate orchestrator or plugin execution service.
        """
        action_type = params.get("action_type") 
        target_id = params.get("target_id")
        execution_params = params.get("execution_params") 
        response_url = meta.get("response_url") 
        parsed_successfully = meta.get("parsed_successfully", False)
        message_for_user = meta.get("message_for_user", "Processing your request...")
        invoked_command = params.get("invoked_command", "Unknown command")

        logger.info(f"PraxisCommandAdapter.run_pipeline_async: Invoked: {invoked_command}, Action: {action_type}, Target: {target_id}, Parsed: {parsed_successfully}")

        # For non-execution commands (list, help), send direct response here
        # For execution commands (run), send ack and then background task will use respond()

        container = DependencyContainer()
        direct_response_text = None

        if action_type == "LIST_PIPELINES":
            pipeline_registry = container.get_pipeline_registry()
            pipelines = pipeline_registry.get_all()
            if pipelines:
                output = "*Available Pipelines:*\n"
                for pid, pdef in pipelines.items():
                    output += f"  - `{pid}`: {pdef.description}\n"
                direct_response_text = output
            else:
                direct_response_text = "No pipelines found."
        
        elif action_type == "LIST_PLUGINS":
            plugin_service = container.get_plugin_service()
            plugins_info = plugin_service.get_all_plugin_info()
            if plugins_info:
                output = "*Available Plugins:*\n"
                for pinfo in plugins_info:
                    output += f"  - `{pinfo.id}`: {pinfo.description}\n"
                direct_response_text = output
            else:
                direct_response_text = "No plugins found."

        elif action_type == "HELP_PIPELINE":
            pipeline_registry = container.get_pipeline_registry()
            pipeline_def = pipeline_registry.get(target_id)
            if pipeline_def:
                direct_response_text = _format_pipeline_help(pipeline_def)
            else:
                direct_response_text = f"Pipeline '{target_id}' not found."

        elif action_type == "HELP_PLUGIN":
            plugin_service = container.get_plugin_service()
            plugin_info = plugin_service.get_plugin_info(target_id)
            if plugin_info:
                direct_response_text = _format_plugin_help(plugin_info)
            else:
                direct_response_text = f"Plugin '{target_id}' not found."

        # If it was a list/help command, send the direct response and we are done for this interaction.
        if direct_response_text is not None:
            if response_url:
                try:
                    async with httpx.AsyncClient() as client:
                        await client.post(response_url, json={"text": direct_response_text, "response_type": "ephemeral"})
                    logger.info(f"Sent direct response for {action_type} to {response_url}")
                except Exception as e:
                    logger.error(f"Failed to send direct response for {action_type} to Slack: {e}")
            return {"task_id": None, "status": "completed_direct_response", "message": "Direct response sent."}

        # --- Below is for /praxis-run execution path --- 
        ack_message = message_for_user 
        if parsed_successfully and action_type and (action_type == "RUN_PIPELINE" or action_type == "RUN_PLUGIN"):
             ack_message = f"Received: Running {action_type.replace('RUN_', '').lower()} '{target_id}'. Task ID will follow."
        
        if response_url:
            try:
                async with httpx.AsyncClient() as client:
                    await client.post(response_url, json={"text": ack_message, "response_type": "ephemeral"})
            except Exception as e:
                logger.error(f"Failed to send immediate acknowledgement to Slack: {e}")
        
        if not parsed_successfully:
            logger.warning(f"Parsing failed for command. Meta: {meta}")
            return {"task_id": None, "status": "failed", "error": "Command parsing failed", "message": message_for_user}

        try:
            # Container already initialized for list/help, re-used if execution path
            if action_type == "RUN_PIPELINE":
                logger.info(f"Executing pipeline: {target_id} with params: {execution_params}")
                orchestrator = container.get_orchestrator()
                task_manager = container.get_task_manager()
                
                task_id_val = task_manager.create_task(pipeline_id=target_id, params=execution_params)
                context = PipelineContext(task_id=task_id_val, artifact_manager=container.get_artifact_manager())
                context.update(execution_params) 
                
                asyncio.create_task(orchestrator.run_pipeline(target_id, context))
                
                logger.info(f"Pipeline {target_id} initiated. Task ID: {task_id_val}")
                return {"task_id": task_id_val, "status": "pending", "message": f"Pipeline {target_id} started."}
            
            elif action_type == "RUN_PLUGIN":
                logger.info(f"Executing plugin: {target_id} with params: {execution_params}")
                plugin_executor_service = container.get_plugin_execution_service()
                
                plugin_inputs = {}
                plugin_config = None
                if isinstance(execution_params, dict):
                    plugin_inputs = execution_params.get("inputs", {})
                    plugin_config = execution_params.get("config") 
                else:
                    logger.error(f"RUN_PLUGIN: execution_params is not a dict: {execution_params}. This indicates an issue upstream.")
                    return {"task_id": None, "status": "failed", "error": "Internal error: Invalid execution parameters for plugin."}

                task_id_val = await plugin_executor_service.run_plugin_as_task(
                    plugin_id=target_id, 
                    inputs=plugin_inputs, 
                    config=plugin_config
                )
                logger.info(f"Plugin {target_id} initiated. Task ID: {task_id_val}")
                return {"task_id": task_id_val, "status": "pending", "message": f"Plugin {target_id} execution started."}
            
            else:
                # This should ideally be caught by parsed_successfully or direct_response_text logic
                logger.error(f"Unknown action_type in run_pipeline_async execution path: {action_type}")
                return {"task_id": None, "status": "failed", "error": f"Internal error: Unknown action type {action_type}"}

        except Exception as e:
            logger.error(f"Error during '{action_type}' for target '{target_id}': {e}", exc_info=True)
            return {"task_id": None, "status": "failed", "error": str(e), "message": f"An error occurred while trying to process your command for {target_id}."}

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        task_id = result.get("task_id")
        response_url = extras.get("response_url")

        # If task_id is None, it might have been a direct response command (list/help) or a parse/pre-run error.
        # The run_pipeline_async method would have already sent a message or the router handled it.
        if not task_id:
            logger.debug(f"PraxisCommandAdapter.respond: No task_id provided in result, or was a direct response. Skipping polling. Result: {result}")
            return

        logger.info(f"PraxisCommandAdapter.respond: Attempting to respond for task_id: {task_id} to {response_url}")

        if not response_url: # Should not happen if task_id is present from a run command
            logger.error(f"PraxisCommandAdapter.respond: Missing response_url for task_id: {task_id}. Cannot send final status.")
            return

        container = DependencyContainer()
        task_manager = container.get_task_manager()

        final_slack_message = "An error occurred processing your request."
        max_attempts = 60  
        poll_interval = 0.5

        try:
            for attempt in range(max_attempts):
                logger.debug(f"PraxisCommandAdapter.respond: Polling task {task_id}, attempt {attempt + 1}/{max_attempts}")
                task_details = task_manager.get_task_details(task_id)

                if not task_details:
                    logger.warning(f"PraxisCommandAdapter.respond: Task {task_id} details not found (yet?). Attempt {attempt + 1}")
                    if attempt > 10: 
                        final_slack_message = f"Sorry, could not retrieve status for your task '{task_id}' after several attempts."
                        break
                    await asyncio.sleep(poll_interval)
                    continue

                status = task_details.get("status")
                logger.debug(f"PraxisCommandAdapter.respond: Task {task_id} status: {status}")

                if status == "completed":
                    logger.info(f"PraxisCommandAdapter.respond: Task {task_id} completed.")
                    artifacts = task_details.get("artifacts", {})
                    output_texts = []
                    output_json_names = []
                    total_text_length = 0
                    max_slack_text_length = 2800 # Leave some room for other messages and formatting

                    if not artifacts:
                        output_summary = "Processing complete. No artifacts were generated."
                    else:
                        logger.debug(f"Task {task_id} artifacts: {artifacts}")
                        # Prioritize known summary files first, then generic text/json
                        known_summaries = ["summary.txt", "pipeline_summary.txt", "overall_summary.txt"]
                        primary_summary_content = None

                        for summary_name in known_summaries:
                            if summary_name in artifacts:
                                try:
                                    artifact_info = artifacts[summary_name]
                                    # Determine subdirectory if path includes it
                                    raw_path = artifact_info.get("path", summary_name)
                                    path_obj = Path(raw_path)
                                    path_parts = path_obj.parts
                                    
                                    subdir = str(Path(*path_parts[:-1])) if len(path_parts) > 1 else ""
                                    filename = path_parts[-1] if path_parts else raw_path # Fallback to raw_path if parts is empty
                                    if not filename and raw_path: # if path_parts was just ('.',) filename would be '.', use raw_path
                                        filename = raw_path

                                    content_bytes = task_manager.artifact_manager.read_artifact(task_id, filename, subdir=subdir)
                                    primary_summary_content = content_bytes.decode('utf-8').strip()
                                    if primary_summary_content:
                                        logger.info(f"Read primary summary artifact: {summary_name}")
                                        break # Found a primary summary
                                except Exception as e_art:
                                    logger.error(f"Error reading primary summary artifact {summary_name} for task {task_id}: {e_art}")
                        
                        if primary_summary_content:
                            if len(primary_summary_content) > max_slack_text_length:
                                output_texts.append(primary_summary_content[:max_slack_text_length] + "... (truncated)")
                            else:
                                output_texts.append(primary_summary_content)
                            total_text_length += len(output_texts[0])
                        
                        # Collect other text and json artifacts
                        for name, art_info in artifacts.items():
                            if name in known_summaries and primary_summary_content: # Already processed
                                continue

                            try:
                                raw_path_art = art_info.get("path", name)
                                path_obj_art = Path(raw_path_art)
                                path_parts_art = path_obj_art.parts
                                
                                subdir = str(Path(*path_parts_art[:-1])) if len(path_parts_art) > 1 else ""
                                filename = path_parts_art[-1] if path_parts_art else raw_path_art # Fallback
                                if not filename and raw_path_art:
                                    filename = raw_path_art

                                if name.lower().endswith(".txt") or art_info.get("type") == "text/plain":
                                    if total_text_length < max_slack_text_length:
                                        content_bytes = task_manager.artifact_manager.read_artifact(task_id, filename, subdir=subdir)
                                        text_content = content_bytes.decode('utf-8').strip()
                                        if text_content:
                                            header = f"\n--- Artifact: {name} ---\n"
                                            available_space = max_slack_text_length - total_text_length - len(header)
                                            if available_space > 50: # Min space for some content
                                                output_texts.append(header + text_content[:available_space] + ("... (truncated)" if len(text_content) > available_space else ""))
                                                total_text_length += len(output_texts[-1])
                                            else:
                                                output_json_names.append(f"{name} (text, content too long to display)")
                                        else:
                                            output_json_names.append(f"{name} (text, empty)")
                                    else:
                                         output_json_names.append(f"{name} (text, content too long to display)")
                                elif name.lower().endswith(".json") or art_info.get("type") == "application/json":
                                    output_json_names.append(name)
                            except Exception as e_art_list:
                                logger.error(f"Error processing artifact {name} for task {task_id}: {e_art_list}")
                                output_json_names.append(f"{name} (error reading)")
                        
                        if not output_texts and not output_json_names:
                            output_summary = "Processing complete. Artifacts generated, but no primary text/summary found to display."
                        else:
                            output_summary = "".join(output_texts)
                            if output_json_names:
                                output_summary += "\n\nOther generated artifacts include: `" + "`, `".join(output_json_names) + "`"
                            if not output_summary.strip(): # If only json names were added
                                output_summary = "Processing complete. Artifacts generated: `" + "`, `".join(output_json_names) + "`"
                    
                    final_slack_message = f"Task '{task_id[:8]}' completed successfully.\n{output_summary.strip()}"
                    break

                elif status == "failed":
                    error_detail = task_details.get("error", "Unknown error leading to failure.")
                    logger.error(f"PraxisCommandAdapter.respond: Task {task_id} failed. Error: {error_detail}")
                    final_slack_message = f"Task '{task_id[:8]}' failed.\nError: `{error_detail}`"
                    break
                
                elif status == "cancelled": 
                    logger.warning(f"PraxisCommandAdapter.respond: Task {task_id} was cancelled.")
                    final_slack_message = f"Task '{task_id[:8]}' was cancelled."
                    break

                await asyncio.sleep(poll_interval)
            else: 
                logger.warning(f"PraxisCommandAdapter.respond: Task {task_id} timed out after {max_attempts * poll_interval}s. Last status: {status if 'status' in locals() else 'unknown'}")
                final_slack_message = f"Task '{task_id[:8]}' is taking longer than expected. Please check its status later."

        except Exception as e_poll:
            logger.error(f"PraxisCommandAdapter.respond: Error during task polling for {task_id}: {e_poll}", exc_info=True)
            final_slack_message = f"An server error occurred while checking status for task '{task_id[:8]}'."

        try:
            payload = {"text": final_slack_message, "response_type": "in_channel"} 
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json=payload)
            logger.info(f"PraxisCommandAdapter.respond: Sent final response for task {task_id} to Slack.")
        except Exception as e_slack_send:
            logger.error(f"PraxisCommandAdapter.respond: Failed to send final response to Slack for {task_id}: {e_slack_send}", exc_info=True) 