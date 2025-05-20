from fastapi import APIRouter, HTTPException, Request, BackgroundTasks, Form, Depends, status
import asyncio
import httpx
import logging
import json
from typing import Optional, Dict, Any, Tuple, List

from .slack import SlackAdapter
from .slack_command_adapter import PraxisCommandAdapter
from .github import GitHubPRAdapter, GitHubPRCommentAdapter
from .email import SendGridAdapter
from .test_echo import TestEchoAdapter
from .base import WebhookAdapter
from src.utils.slack_utils import verify_slack_request
from src.core.dependency_container import DependencyContainer
from src.config import settings
from slack_sdk.web.async_client import AsyncWebClient
from src.core.pipeline_definition import PipelineDefinition, ParamDefinition
from src.core.context import PipelineContext
from src.services.plugin_service import PluginService, PluginInfo, TypeInfo as PluginTypeInfo, ConfigField as PluginConfigField
from src.cli.chat import run_agnostic_agent_for_slack

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])

v1_router = APIRouter(prefix="/api/v1/slack", tags=["Slack V1"])

ADAPTERS: dict[str, WebhookAdapter] = {
    "github_pr_review": GitHubPRAdapter(),
    "github_pr_comment_review": GitHubPRCommentAdapter(),
    "email_ingest": SendGridAdapter(),
    "test_echo": TestEchoAdapter(),
}

@router.post("/slack_thread_summary", summary="Webhook for Slack /analyze command")
async def handle_slack_thread_summary(request: Request, background_tasks: BackgroundTasks):
    logger.info("Received request for /slack_thread_summary (for /analyze command)")
    adapter = SlackAdapter()
    params, meta = await adapter.parse(request)
    
    response_url = meta.get("response_url")
    if response_url:
        try:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": "Received /analyze command. Processing transcript...", "response_type": "ephemeral"})
        except Exception as e:
            logger.error(f"Failed to send immediate acknowledgement for /analyze: {e}")
            
    task_id = await adapter.run_pipeline(params)
    result = {"task_id": task_id}
    background_tasks.add_task(adapter.respond, result, meta)
    return {"text": "Processing your /analyze request...", "response_type": "ephemeral"}

@router.post("/slack_praxis_command", summary="Webhook for Slack /praxis-run command")
async def handle_slack_praxis_command(request: Request, background_tasks: BackgroundTasks):
    logger.info("Received request for /slack_praxis_command")
    adapter = PraxisCommandAdapter()
    params, meta = await adapter.parse(request)
    
    result = await adapter.run_pipeline_async(params, meta)
    
    if result and result.get("task_id"):
        background_tasks.add_task(adapter.respond, result, meta)
    elif not result.get("task_id") and meta.get("response_url") and params.get("message_for_user"):
        logger.info(f"Sending specific message from parse: {params.get('message_for_user')}")
        try:
            async with httpx.AsyncClient() as client:
                await client.post(meta["response_url"], json={"text": params["message_for_user"], "response_type": "ephemeral"})
        except Exception as e:
            logger.error(f"Failed to send message_for_user from failed parse for /praxis-run: {e}")

    return {"text": "Request for /praxis-run received.", "response_type": "ephemeral"}

@router.post("/{source}", status_code=200)
async def handle_generic_webhook(source: str, request: Request, background_tasks: BackgroundTasks):
    logger.info(f"Received request for generic webhook source: {source}")
    adapter = ADAPTERS.get(source)
    if not adapter:
        logger.error(f"Unknown webhook source '{source}' requested.")
        raise HTTPException(404, f"unknown webhook source '{source}'")
    
    params, meta = await adapter.parse(request)
    
    response_url = meta.get("response_url")
    if response_url:
        try:
            async with httpx.AsyncClient() as client:
                await client.post(response_url, json={"text": f"Processing webhook for {source}...", "response_type": "ephemeral"})
        except Exception as e:
            logger.error(f"Failed to send immediate acknowledgement for generic webhook {source}: {e}")

    task_id = await adapter.run_pipeline(params)
    result = {"task_id": task_id}
    background_tasks.add_task(adapter.respond, result, meta) 
    return {"queued": True, "task_id": task_id, "message": f"Request for {source} queued."}

@v1_router.post("/interactivity")
async def handle_slack_interactivity(request: Request, background_tasks: BackgroundTasks):
    """Handles Slack slash commands and interactivity payloads (e.g., modal submissions, button clicks)."""
    await verify_slack_request(request) # Verify signature

    form_data = await request.form()
    payload_json_str = form_data.get("payload") 

    payload: Dict[str, Any] = {}

    if payload_json_str:
        logger.info("Processing Slack interactivity event (payload found).")
        if not isinstance(payload_json_str, str):
             logger.error(f"Slack interactivity: 'payload' field is not a string. Type: {type(payload_json_str)}")
             raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload field type")
        try:
            payload = json.loads(payload_json_str)
        except json.JSONDecodeError:
            logger.error(f"Slack interactivity: Invalid JSON in payload: {payload_json_str[:200]}...")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")
    else:
        raw_command_field = form_data.get("command")
        if raw_command_field:
            command_str = str(raw_command_field) # Ensure string
            
            # Handle 'text' field carefully
            raw_text_field = form_data.get("text")
            text_str = ""
            if isinstance(raw_text_field, str):
                text_str = raw_text_field
            elif raw_text_field is not None: # If it's not a string but not None, convert to string
                text_str = str(raw_text_field)
            # else, it remains ""
                
            # For other fields, direct str casting is usually fine for command metadata
            response_url_str = str(form_data.get("response_url", "")) 
            trigger_id_str = str(form_data.get("trigger_id", ""))
            channel_id_str = str(form_data.get("channel_id", ""))
            user_id_str = str(form_data.get("user_id", ""))

            logger.info(f"Processing Slack slash command invocation: {command_str}")
            payload = {
                "type": "slash_command_direct", 
                "command": command_str,
                "text": text_str.strip(), # Now text_str is guaranteed to be a Python string
                "response_url": response_url_str,
                "trigger_id": trigger_id_str,
                "channel_id": channel_id_str,
                "user_id": user_id_str,
            }
        else:
            logger.error("Slack interactivity: Missing 'payload' for interactivity or 'command' for slash command.")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing payload or command field")

    payload_type = payload.get("type")
    logger.info(f"Effective Slack payload type for handler: {payload_type}")
    # logger.debug(f"Effective Slack payload for handler: {json.dumps(payload, indent=2)}") # Can be verbose

    command_to_process = payload.get("command")
    trigger_id = payload.get("trigger_id")
    response_url = payload.get("response_url")

    if payload_type == "slash_command_direct":
        user_prompt_for_agent = payload.get("text", "") 
        logger.info(f"Processing direct slash command: {command_to_process} with text: '{user_prompt_for_agent}'")

        if command_to_process == "/praxis-pipeline":
            pipeline_registry = DependencyContainer.get_pipeline_registry()
            pipelines = pipeline_registry.get_all_pipeline_definitions()
            options = []
            for p_id, p_def in pipelines.items():
                options.append({
                    "text": {"type": "plain_text", "text": f"{p_def.name or p_id} - {p_def.description or 'No description'}"[:75]},
                    "value": p_id
                })
            if len(options) > 100: options = options[:100]
            initial_modal_view = {
                "type": "modal", "callback_id": "praxis_pipeline_select_modal",
                "title": {"type": "plain_text", "text": "Select a Pipeline"},
                "blocks": [{
                    "type": "input", "block_id": "pipeline_select_block",
                    "label": {"type": "plain_text", "text": "Choose a pipeline"},
                    "element": {
                        "type": "static_select", "action_id": "pipeline_select_action",
                        "placeholder": {"type": "plain_text", "text": "Select a pipeline"},
                        "options": options, "dispatch_action": True
                    }
                }],
                "private_metadata": json.dumps({
                    "flow_type": "pipeline_selection", 
                    "response_url": response_url, 
                    "channel_id": payload.get("channel_id"), 
                    "user_id": payload.get("user_id")
                })
            }
            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN: logger.error("SLACK_BOT_TOKEN not set for /praxis-pipeline"); return
                if not trigger_id: logger.error("trigger_id is missing for /praxis-pipeline modal."); return
                await client.views_open(trigger_id=trigger_id, view=initial_modal_view)
                logger.info(f"Opened pipeline selection modal for /praxis-pipeline, trigger_id: {trigger_id}")
            except Exception as e: logger.error(f"Error opening modal for /praxis-pipeline: {e}")
            return # Empty 200 OK for slash command

        elif command_to_process == "/praxis-plugin":
            plugin_service: PluginService = DependencyContainer.get_plugin_service()
            plugins: List[PluginInfo] = plugin_service.get_all_plugin_info()
            options = []
            for plugin in plugins:
                options.append({
                    "text": {"type": "plain_text", "text": f"{plugin.name or plugin.id} - {plugin.description or 'No description'}"[:75]},
                    "value": plugin.id
                })
            if len(options) > 100: options = options[:100]
            initial_modal_view = {
                "type": "modal", "callback_id": "praxis_plugin_select_modal",
                "title": {"type": "plain_text", "text": "Select a Plugin"},
                "blocks": [{
                    "type": "input", "block_id": "plugin_select_block",
                    "label": {"type": "plain_text", "text": "Choose a plugin"},
                    "element": {
                        "type": "static_select", "action_id": "plugin_select_action",
                        "placeholder": {"type": "plain_text", "text": "Select a plugin"},
                        "options": options, "dispatch_action": True
                    }
                }],
                "private_metadata": json.dumps({
                    "flow_type": "plugin_selection", 
                    "response_url": response_url,
                    "channel_id": payload.get("channel_id"), 
                    "user_id": payload.get("user_id")
                })
            }
            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN: logger.error("SLACK_BOT_TOKEN not set for /praxis-plugin"); return
                if not trigger_id: logger.error("trigger_id is missing for /praxis-plugin modal."); return
                await client.views_open(trigger_id=trigger_id, view=initial_modal_view)
                logger.info(f"Opened plugin selection modal for /praxis-plugin, trigger_id: {trigger_id}")
            except Exception as e: logger.error(f"Error opening modal for /praxis-plugin: {e}")
            return # Empty 200 OK
        
        elif command_to_process == "/praxis-agent":
            user_prompt = user_prompt_for_agent 
            if not user_prompt:
                async def send_empty_prompt_message(url_to_respond):
                    try:
                        async with httpx.AsyncClient() as client_http:
                            await client_http.post(url_to_respond, json={"text": "Please provide a prompt after `/praxis-agent`.", "response_type": "ephemeral"})
                    except Exception as e_resp: logger.error(f"Failed to send empty prompt message to Slack: {e_resp}")
                if response_url: background_tasks.add_task(send_empty_prompt_message, response_url)
                return # Empty 200 OK
            
            async def send_ack_and_run_agent_direct():
                if response_url:
                    try:
                        async with httpx.AsyncClient() as client_http:
                            await client_http.post(response_url, json={"text": f"Got your request: '{user_prompt[:50]}...'. Processing with Praxis Agent...", "response_type": "ephemeral"})
                    except Exception as e_ack: logger.error(f"Failed to send agent ack to Slack: {e_ack}")
                
                agent_response, error_message = await run_agnostic_agent_for_slack(
                    prompt=user_prompt,
                    mcp_url=settings.MCP_URL,
                    mcp_transport_arg=settings.MCP_TRANSPORT
                )
                final_message_text = ""
                if error_message: final_message_text = f"Sorry, there was an error processing your request: {error_message}"
                elif not agent_response: final_message_text = "The Praxis Agent returned an empty response."
                else: final_message_text = agent_response
                
                if response_url:
                    try:
                        async with httpx.AsyncClient() as client_http:
                            if len(final_message_text) > 2900: final_message_text = final_message_text[:2900] + "... (truncated)"
                            await client_http.post(response_url, json={"text": final_message_text, "response_type": "in_channel"})
                    except Exception as e_resp_final: logger.error(f"Failed to send final agent response to Slack: {e_resp_final}")
            
            background_tasks.add_task(send_ack_and_run_agent_direct)
            return # Empty 200 OK
        
        else:
            logger.warning(f"Unhandled direct slash command: {command_to_process}")
            if response_url:
                async def send_unknown_command_message(url_to_respond, cmd_text):
                    try: 
                        async with httpx.AsyncClient() as client_http: 
                            await client_http.post(url_to_respond, json={"text": f"Command '{cmd_text}' is not recognized by this endpoint.", "response_type": "ephemeral"})
                    except Exception as e_unknown: logger.error(f"Failed to send unknown cmd message: {e_unknown}")
                background_tasks.add_task(send_unknown_command_message, response_url, command_to_process)
            return # Empty 200 OK

    # Interactivity events (modals, buttons) are identified by payload_type from the JSON payload
    elif payload_type == "block_actions":
        logger.info("Received block_actions payload.")
        
        actions = payload.get("actions", [])
        if not actions:
            logger.warning("block_actions payload missing 'actions' array.")
            return

        action = actions[0]
        action_id = action.get("action_id")
        view_data = payload.get("view", {})
        view_id = view_data.get("id")
        original_private_metadata_str = view_data.get("private_metadata", "{}")
        
        try:
            private_metadata = json.loads(original_private_metadata_str)
        except json.JSONDecodeError:
            logger.error(f"Failed to parse private_metadata in block_actions: {original_private_metadata_str}")
            return

        if action_id == "pipeline_select_action":
            selected_pipeline_id = action.get("selected_option", {}).get("value")
            if not selected_pipeline_id:
                logger.warning("pipeline_select_action did not contain a selected_option value.")
                return

            logger.info(f"Pipeline selected: {selected_pipeline_id}, view_id: {view_id}")

            pipeline_registry = DependencyContainer.get_pipeline_registry()
            pipeline_def: Optional[PipelineDefinition] = pipeline_registry.get(selected_pipeline_id)

            if not pipeline_def:
                logger.error(f"Could not find pipeline definition for ID: {selected_pipeline_id}")
                return

            parameter_blocks = []
            if not pipeline_def.params:
                parameter_blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "This pipeline has no configurable parameters. Ready to run!"
                    }
                })
            else:
                for param_def in pipeline_def.params:
                    block_id = f"param_input_{param_def.name}"
                    label = f"{param_def.name}{'*' if param_def.required else ''} (`{param_def.type}`)"
                    hint = param_def.description or f"Enter a {param_def.type} value."
                    if param_def.default is not None:
                        hint += f" Default: `{param_def.default}`"

                    input_element: Dict[str, Any] = {
                        "type": "plain_text_input",
                        "action_id": block_id,
                        "placeholder": {"type": "plain_text", "text": hint[:150]},
                    }
                    if param_def.type == "string" and len(hint) > 50:
                        input_element["multiline"] = True
                    elif param_def.type == "boolean":
                        input_element = {
                            "type": "static_select",
                            "action_id": block_id,
                            "placeholder": {"type": "plain_text", "text": "Select True or False"},
                            "options": [
                                {"text": {"type": "plain_text", "text": "True"}, "value": "true"},
                                {"text": {"type": "plain_text", "text": "False"}, "value": "false"},
                            ]
                        }
                        if param_def.default is not None:
                            initial_bool_value = "true" if param_def.default else "false"
                            input_element["initial_option"] = {
                                "text": {"type": "plain_text", "text": initial_bool_value.capitalize()},
                                "value": initial_bool_value
                            }
                    elif param_def.default is not None and isinstance(param_def.default, (str, int, float)):
                         input_element["initial_value"] = str(param_def.default)
                    
                    if param_def.type in ["list", "dict"]:
                         input_element["multiline"] = True

                    parameter_blocks.append({
                        "type": "input",
                        "block_id": block_id,
                        "label": {"type": "plain_text", "text": label[:45]},
                        "element": input_element,
                        "optional": not param_def.required,
                        "hint": {"type": "plain_text", "text": hint[:2000]}
                    })
            
            updated_private_metadata = private_metadata.copy()
            updated_private_metadata["flow_type"] = "pipeline_parameter_submission"
            updated_private_metadata["pipeline_id"] = selected_pipeline_id

            parameter_modal_view = {
                "type": "modal",
                "callback_id": "praxis_pipeline_params_modal",
                "title": {"type": "plain_text", "text": f"Configure: {pipeline_def.name}"[:24]},
                "blocks": parameter_blocks,
                "submit": {"type": "plain_text", "text": "Run Pipeline"},
                "private_metadata": json.dumps(updated_private_metadata)
            }

            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN:
                    logger.error("SLACK_BOT_TOKEN is not set. Cannot update modal.")
                    return
                
                await client.views_update(
                    view_id=view_id,
                    view=parameter_modal_view
                )
                logger.info(f"Updated modal with parameters for pipeline: {selected_pipeline_id}")
            except Exception as e:
                logger.error(f"Error updating Slack modal for pipeline parameters: {e}")
            return
        elif action_id == "plugin_select_action":
            selected_plugin_id = action.get("selected_option", {}).get("value")
            if not selected_plugin_id:
                logger.warning("plugin_select_action did not contain a selected_option value.")
                return

            logger.info(f"Plugin selected: {selected_plugin_id}, view_id: {view_id}")
            plugin_service: PluginService = DependencyContainer.get_plugin_service()
            plugin_info: Optional[PluginInfo] = plugin_service.get_plugin_info_by_id(selected_plugin_id)

            if not plugin_info:
                logger.error(f"Could not find plugin info for ID: {selected_plugin_id}")
                return

            parameter_blocks = []
            if not plugin_info.input_types:
                parameter_blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "This plugin has no direct inputs."}
                })
            else:
                parameter_blocks.append({
                    "type": "header", 
                    "text": {"type": "plain_text", "text": "Plugin Inputs"}
                })
                for i_type in plugin_info.input_types:
                    block_id = f"plugin_input_{i_type.name}"
                    label = f"{i_type.name} (`{i_type.type}`)"
                    hint = i_type.description or f"Enter a {i_type.type} value."

                    input_element: Dict[str, Any] = {
                        "type": "plain_text_input",
                        "action_id": block_id,
                        "placeholder": {"type": "plain_text", "text": hint[:150]},
                    }
                    if i_type.type == "string" and len(hint) > 50: input_element["multiline"] = True
                    elif i_type.type == "boolean":
                        input_element = {
                            "type": "static_select", "action_id": block_id,
                            "placeholder": {"type": "plain_text", "text": "Select True or False"},
                            "options": [
                                {"text": {"type": "plain_text", "text": "True"}, "value": "true"},
                                {"text": {"type": "plain_text", "text": "False"}, "value": "false"},
                            ]
                        }
                    
                    parameter_blocks.append({
                        "type": "input", "block_id": block_id,
                        "label": {"type": "plain_text", "text": label[:45]},
                        "element": input_element,
                        "optional": False,
                        "hint": {"type": "plain_text", "text": hint[:2000]}
                    })

            parameter_blocks.append({"type": "divider"})
            parameter_blocks.append({
                "type": "header", 
                "text": {"type": "plain_text", "text": "Plugin Configuration"}
            })
            if not plugin_info.config_fields:
                parameter_blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "This plugin has no specific configuration fields. If it accepts a config, provide it as JSON below."}
                })
            else:
                config_desc_text = "This plugin has the following configuration fields (provide as JSON below):\n"
                for cfg_field in plugin_info.config_fields:
                    default_info = f", Default: `{cfg_field.default_value}`" if cfg_field.default_value else ""
                    req_info = " (required)" if cfg_field.required else ""
                    config_desc_text += f"- `{cfg_field.name}` (`{cfg_field.type}`){req_info}{default_info}: {cfg_field.description}\n"
                parameter_blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": config_desc_text[:2900]}
                })

            parameter_blocks.append({
                "type": "input",
                "block_id": "plugin_config_json_block",
                "label": {"type": "plain_text", "text": "Plugin Config (JSON string)"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "plugin_config_json_input",
                    "multiline": True,
                    "placeholder": {"type": "plain_text", "text": "Enter plugin configuration as a JSON string, e.g., {\"key\": \"value\"}"}
                },
                "optional": True
            })
            
            updated_private_metadata = private_metadata.copy()
            updated_private_metadata["flow_type"] = "plugin_parameter_submission"
            updated_private_metadata["plugin_id"] = selected_plugin_id

            parameter_modal_view = {
                "type": "modal",
                "callback_id": "praxis_plugin_params_modal",
                "title": {"type": "plain_text", "text": f"Configure: {plugin_info.name}"[:24]},
                "blocks": parameter_blocks,
                "submit": {"type": "plain_text", "text": "Run Plugin"},
                "private_metadata": json.dumps(updated_private_metadata)
            }

            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN: return
                await client.views_update(view_id=view_id, view=parameter_modal_view)
                logger.info(f"Updated modal with parameters for plugin: {selected_plugin_id}")
            except Exception as e:
                logger.error(f"Error updating Slack modal for plugin parameters: {e}")
            return
        else:
            logger.warning(f"Unhandled block_action action_id: {action_id}")
            return
        
    elif payload_type == "view_submission":
        logger.info("Received view_submission payload.")
        view_data = payload.get("view", {})
        original_private_metadata_str = view_data.get("private_metadata", "{}")
        view_callback_id = view_data.get("callback_id")
        
        try:
            private_metadata = json.loads(original_private_metadata_str)
        except json.JSONDecodeError:
            logger.error(f"Failed to parse private_metadata in view_submission: {original_private_metadata_str}")
            return {"response_action": "errors", "errors": {"_all": "Internal error processing request."}}

        flow_type = private_metadata.get("flow_type")

        if flow_type == "pipeline_parameter_submission" and view_callback_id == "praxis_pipeline_params_modal":
            pipeline_id = private_metadata.get("pipeline_id")
            response_url = private_metadata.get("response_url")

            if not pipeline_id:
                logger.error("pipeline_id missing in private_metadata for pipeline_parameter_submission")
                return {"response_action": "errors", "errors": {"_all": "Internal error: Pipeline ID missing."}}

            pipeline_registry = DependencyContainer.get_pipeline_registry()
            pipeline_def: Optional[PipelineDefinition] = pipeline_registry.get(pipeline_id)

            if not pipeline_def:
                logger.error(f"Could not find pipeline definition for ID: {pipeline_id} during submission")
                return {"response_action": "errors", "errors": {"_all": f"Internal error: Pipeline {pipeline_id} not found."}}

            submitted_values = view_data.get("state", {}).get("values", {})
            parsed_params: Dict[str, Any] = {}
            errors: Dict[str, str] = {}

            for param_def in pipeline_def.params:
                block_id = f"param_input_{param_def.name}"
                action_id = block_id
                
                value_entry = submitted_values.get(block_id, {}).get(action_id, {})
                raw_value: Optional[str] = None

                if param_def.type == "boolean":
                    raw_value = value_entry.get("selected_option", {}).get("value") 
                else:
                    raw_value = value_entry.get("value")

                if raw_value is None or raw_value == "":
                    if param_def.required:
                        errors[block_id] = f"Parameter '{param_def.name}' is required."
                        continue
                    else:
                        parsed_params[param_def.name] = param_def.default if raw_value is None else None 
                        continue
                
                try:
                    if param_def.type == "string":
                        parsed_params[param_def.name] = str(raw_value)
                    elif param_def.type == "integer":
                        parsed_params[param_def.name] = int(raw_value)
                    elif param_def.type == "float":
                        parsed_params[param_def.name] = float(raw_value)
                    elif param_def.type == "boolean":
                        parsed_params[param_def.name] = raw_value.lower() == "true"
                    elif param_def.type == "list" or param_def.type == "dict":
                        try:
                            parsed_params[param_def.name] = json.loads(raw_value)
                        except json.JSONDecodeError:
                            errors[block_id] = f"Invalid JSON format for '{param_def.name}'."
                            continue
                    else:
                        logger.warning(f"Unknown parameter type '{param_def.type}' for '{param_def.name}'. Treating as string.")
                        parsed_params[param_def.name] = str(raw_value)
                except ValueError:
                    errors[block_id] = f"Invalid value for '{param_def.name}'. Expected {param_def.type}."
            
            if errors:
                logger.warning(f"Validation errors for pipeline {pipeline_id} submission: {errors}")
                return {"response_action": "errors", "errors": errors}

            logger.info(f"Parameters validated successfully for pipeline {pipeline_id}: {parsed_params}")

            praxis_command_adapter = PraxisCommandAdapter()
            
            execution_params = { "params": parsed_params }
            
            adapter_meta = {
                "action_type": "RUN_PIPELINE",
                "target_id": pipeline_id,
                "execution_params": execution_params,
                "response_url": response_url,
                "channel_id": private_metadata.get("channel_id"),
                "user_id": private_metadata.get("user_id"),
                "command_text": f"/praxis-pipeline (modal submission for {pipeline_id})"
            }

            if response_url:
                try:
                    async with httpx.AsyncClient() as http_client:
                        await http_client.post(response_url, json={
                            "text": f"✅ Pipeline '{pipeline_def.name}' accepted. Processing started...", 
                            "response_type": "ephemeral"
                        })
                except Exception as e:
                    logger.error(f"Failed to send initial acceptance message: {e}")

            background_tasks.add_task(praxis_command_adapter.run_pipeline_async, execution_params, adapter_meta)
            
            return {"response_action": "clear"}
        elif flow_type == "plugin_parameter_submission" and view_callback_id == "praxis_plugin_params_modal":
            plugin_id = private_metadata.get("plugin_id")
            response_url = private_metadata.get("response_url")

            if not plugin_id:
                logger.error("plugin_id missing in private_metadata for plugin_parameter_submission")
                return {"response_action": "errors", "errors": {"_all": "Internal error: Plugin ID missing."}}

            plugin_service: PluginService = DependencyContainer.get_plugin_service()
            plugin_info: Optional[PluginInfo] = plugin_service.get_plugin_info_by_id(plugin_id)

            if not plugin_info:
                logger.error(f"Could not find plugin info for ID: {plugin_id} during submission")
                return {"response_action": "errors", "errors": {"_all": f"Internal error: Plugin {plugin_id} not found."}}

            submitted_values = view_data.get("state", {}).get("values", {})
            parsed_inputs: Dict[str, Any] = {}
            parsed_config: Optional[Dict[str, Any]] = None
            errors: Dict[str, str] = {}

            # Parse plugin inputs
            for i_type in plugin_info.input_types:
                block_id = f"plugin_input_{i_type.name}"
                action_id = block_id 
                value_entry = submitted_values.get(block_id, {}).get(action_id, {})
                raw_value: Optional[str] = None

                if i_type.type == "boolean":
                    raw_value = value_entry.get("selected_option", {}).get("value")
                else:
                    raw_value = value_entry.get("value")
                
                # For plugins, let's assume all defined inputs are required unless plugin logic handles optionality
                if raw_value is None or raw_value == "":
                    errors[block_id] = f"Input '{i_type.name}' is required."
                    continue
                
                try:
                    if i_type.type == "string": parsed_inputs[i_type.name] = str(raw_value)
                    elif i_type.type == "integer": parsed_inputs[i_type.name] = int(raw_value)
                    elif i_type.type == "number": parsed_inputs[i_type.name] = float(raw_value) # Assuming 'number' from TypeInfo maps to float
                    elif i_type.type == "boolean": parsed_inputs[i_type.name] = raw_value.lower() == "true"
                    elif i_type.type == "array" or i_type.type == "object": # JSON string expected
                        try: parsed_inputs[i_type.name] = json.loads(raw_value)
                        except json.JSONDecodeError: errors[block_id] = f"Invalid JSON for '{i_type.name}'."
                    else: parsed_inputs[i_type.name] = str(raw_value) # Default to string
                except ValueError:
                    errors[block_id] = f"Invalid value for '{i_type.name}'. Expected {i_type.type}."

            # Parse plugin config
            config_block_id = "plugin_config_json_block"
            config_action_id = "plugin_config_json_input"
            config_json_str = submitted_values.get(config_block_id, {}).get(config_action_id, {}).get("value")

            if config_json_str:
                try:
                    parsed_config = json.loads(config_json_str)
                    if not isinstance(parsed_config, dict):
                        errors[config_block_id] = "Plugin config must be a valid JSON object (e.g., {\"key\": \"value\"})."
                        parsed_config = None # Ensure it's None if not a dict
                except json.JSONDecodeError:
                    errors[config_block_id] = "Invalid JSON format for Plugin Config."
            
            if errors:
                logger.warning(f"Validation errors for plugin {plugin_id} submission: {errors}")
                return {"response_action": "errors", "errors": errors}

            logger.info(f"Inputs/Config validated for plugin {plugin_id}. Inputs: {parsed_inputs}, Config: {parsed_config}")

            praxis_command_adapter = PraxisCommandAdapter()
            execution_params = {"inputs": parsed_inputs, "config": parsed_config if parsed_config is not None else {}}
            adapter_meta = {
                "action_type": "RUN_PLUGIN",
                "target_id": plugin_id,
                "execution_params": execution_params,
                "response_url": response_url,
                "channel_id": private_metadata.get("channel_id"),
                "user_id": private_metadata.get("user_id"),
                "command_text": f"/praxis-plugin (modal submission for {plugin_id})"
            }

            if response_url:
                try:
                    async with httpx.AsyncClient() as http_client:
                        await http_client.post(response_url, json={
                            "text": f"✅ Plugin '{plugin_info.name}' accepted. Processing started...", 
                            "response_type": "ephemeral"
                        })
                except Exception as e:
                    logger.error(f"Failed to send initial acceptance message for plugin run: {e}")

            background_tasks.add_task(praxis_command_adapter.run_pipeline_async, execution_params, adapter_meta)
            return {"response_action": "clear"}
        else:
            logger.warning(f"Unhandled view_submission flow_type: {flow_type} or callback_id: {view_callback_id}")
            return {"response_action": "clear"}

    logger.warning(f"Unhandled Slack interactivity payload type: {payload_type}")
    return {"text": f"Received unhandled payload type: {payload_type}"}
