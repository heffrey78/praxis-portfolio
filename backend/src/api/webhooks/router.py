import json
import logging
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from slack_sdk.web.async_client import AsyncWebClient

from src.api.webhooks.slack_agent import run_agent_for_slack
from src.config import settings
from src.core.dependency_container import DependencyContainer
from src.utils.slack_utils import verify_slack_request

from .base import WebhookAdapter
from .email import SendGridAdapter
from .github import GitHubPRAdapter, GitHubPRCommentAdapter
from .slack import SlackAdapter
from .slack_command_adapter import PraxisCommandAdapter
from .test_echo import TestEchoAdapter

if TYPE_CHECKING:
    from src.core.pipeline_definition import PipelineDefinition
    from src.services.plugin_service import PluginInfo, PluginService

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
async def handle_slack_thread_summary(
    request: Request, background_tasks: BackgroundTasks
) -> Dict[str, str]:
    logger.info("Received request for /slack_thread_summary (for /analyze command)")
    adapter = SlackAdapter()
    params, meta = await adapter.parse(request)

    response_url = meta.get("response_url")
    if response_url:
        try:
            async with httpx.AsyncClient(timeout=1800.0) as client:
                await client.post(
                    response_url,
                    json={
                        "text": "Received /analyze command. Processing transcript...",
                        "response_type": "ephemeral",
                    },
                )
        except Exception as e:
            logger.error(f"Failed to send immediate acknowledgement for /analyze: {e}")

    task_id = await adapter.run_pipeline(params)
    result = {"task_id": task_id}
    background_tasks.add_task(adapter.respond, result, meta)
    return {"text": "Processing your /analyze request...", "response_type": "ephemeral"}


@router.post("/slack_praxis_command", summary="Webhook for Slack /praxis-run command")
async def handle_slack_praxis_command(
    request: Request, background_tasks: BackgroundTasks
) -> Dict[str, str]:
    logger.info("Received request for /slack_praxis_command")
    adapter = PraxisCommandAdapter()
    params, meta = await adapter.parse(request)

    result = await adapter.run_pipeline_async(params, meta)

    if result and result.get("task_id"):
        background_tasks.add_task(adapter.respond, result, meta)
    elif (
        not result.get("task_id")
        and meta.get("response_url")
        and params.get("message_for_user")
    ):
        logger.info(
            f"Sending specific message from parse: {params.get('message_for_user')}"
        )
        try:
            async with httpx.AsyncClient(timeout=1800.0) as client:
                await client.post(
                    meta["response_url"],
                    json={
                        "text": params["message_for_user"],
                        "response_type": "ephemeral",
                    },
                )
        except Exception as e:
            logger.error(
                f"Failed to send message_for_user from failed parse for /praxis-run: {e}"
            )

    return {"text": "Request for /praxis-run received.", "response_type": "ephemeral"}


@router.post("/{source}", status_code=200)
async def handle_generic_webhook(
    source: str, request: Request, background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    logger.info(f"Received request for generic webhook source: {source}")
    adapter = ADAPTERS.get(source)
    if not adapter:
        logger.error(f"Unknown webhook source '{source}' requested.")
        raise HTTPException(404, f"unknown webhook source '{source}'")

    params, meta = await adapter.parse(request)

    response_url = meta.get("response_url")
    if response_url:
        try:
            async with httpx.AsyncClient(timeout=1800.0) as client:
                await client.post(
                    response_url,
                    json={
                        "text": f"Processing webhook for {source}...",
                        "response_type": "ephemeral",
                    },
                )
        except Exception as e:
            logger.error(
                f"Failed to send immediate acknowledgement for generic webhook {source}: {e}"
            )

    task_id = await adapter.run_pipeline(params)
    result = {"task_id": task_id}
    background_tasks.add_task(adapter.respond, result, meta)
    return {
        "queued": True,
        "task_id": task_id,
        "message": f"Request for {source} queued.",
    }


@v1_router.post("/interactivity")
async def handle_slack_interactivity(
    request: Request, background_tasks: BackgroundTasks
) -> Optional[Dict[str, Any]]:
    """Handles Slack slash commands and interactivity payloads (e.g., modal submissions, button clicks)."""
    await verify_slack_request(request)  # Verify signature

    # Instantiate DependencyContainer
    container = DependencyContainer()

    form_data = await request.form()
    payload_json_str = form_data.get("payload")

    payload: Dict[str, Any] = {}

    if payload_json_str:
        logger.info("Processing Slack interactivity event (payload found).")
        if not isinstance(payload_json_str, str):
            logger.error(
                f"Slack interactivity: 'payload' field is not a string. Type: {type(payload_json_str)}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid payload field type",
            )
        try:
            payload = json.loads(payload_json_str)
        except json.JSONDecodeError:
            logger.error(
                f"Slack interactivity: Invalid JSON in payload: {payload_json_str[:200]}..."
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload"
            ) from None
    else:
        raw_command_field = form_data.get("command")
        if raw_command_field:
            command_str = str(raw_command_field)  # Ensure string

            # Handle 'text' field carefully
            raw_text_field = form_data.get("text")
            text_str = ""
            if isinstance(raw_text_field, str):
                text_str = raw_text_field
            elif (
                raw_text_field is not None
            ):  # If it's not a string but not None, convert to string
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
                "text": text_str.strip(),  # Now text_str is guaranteed to be a Python string
                "response_url": response_url_str,
                "trigger_id": trigger_id_str,
                "channel_id": channel_id_str,
                "user_id": user_id_str,
            }
        else:
            # Convert form_data to a dictionary for comprehensive logging
            form_data_dict = dict(form_data.items())
            logger.warning(
                f"Slack interactivity: Received request missing 'payload' for interactivity and 'command' for slash command. Form data received: {form_data_dict}. Responding with 200 OK."
            )
            return None

    payload_type = payload.get("type")
    logger.info(f"Effective Slack payload type for handler: {payload_type}")
    # logger.debug(f"Effective Slack payload for handler: {json.dumps(payload, indent=2)}") # Can be verbose

    command_to_process = payload.get("command")
    trigger_id = payload.get("trigger_id")
    response_url = payload.get("response_url")

    if payload_type == "slash_command_direct":
        user_prompt_for_agent = payload.get("text", "")
        logger.info(
            f"Processing direct slash command: {command_to_process} with text: '{user_prompt_for_agent}'"
        )

        if command_to_process == "/praxis-pipeline":
            logger.info(
                f"Constructing initial pipeline selection modal for /praxis-pipeline. Trigger ID: {trigger_id}"
            )
            pipeline_registry = container.get_pipeline_registry()
            pipelines = pipeline_registry.get_all()
            options: List[Dict[str, Any]] = []
            for p_id, p_def in pipelines.items():
                options.append(
                    {
                        "text": {
                            "type": "plain_text",
                            "text": f"{p_def.name or p_id} - {p_def.description or 'No description'}"[
                                :75
                            ],
                        },
                        "value": p_id,
                    }
                )
            if len(options) > 100:
                options = options[:100]

            initial_modal_view_blocks: List[Dict[str, Any]] = [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "Please select a pipeline to run from the list below.",
                    },
                },
                {
                    "type": "actions",
                    "block_id": "pipeline_select_action_block",
                    "elements": [
                        {
                            "type": "static_select",
                            "action_id": "pipeline_select_action",
                            "placeholder": {
                                "type": "plain_text",
                                "text": "Select a pipeline",
                            },
                            "options": options,
                        }
                    ],
                },
            ]

            initial_modal_view: Dict[str, Any] = {
                "type": "modal",
                "callback_id": "praxis_pipeline_select_modal",
                "title": {"type": "plain_text", "text": "Select a Pipeline"},
                "submit": {"type": "plain_text", "text": "Next"},
                "blocks": initial_modal_view_blocks,
                "private_metadata": json.dumps(
                    {
                        "flow_type": "pipeline_selection_initial",  # Changed to be more specific
                        "response_url": response_url,
                        "channel_id": payload.get("channel_id"),
                        "user_id": payload.get("user_id"),
                    }
                ),
            }
            logger.info(
                f"Constructed initial_modal_view for /praxis-pipeline: {json.dumps(initial_modal_view, indent=2)}"
            )
            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN:
                    logger.error("SLACK_BOT_TOKEN not set for /praxis-pipeline")
                    return None
                if not trigger_id:
                    logger.error("trigger_id is missing for /praxis-pipeline modal.")
                    return None
                await client.views_open(trigger_id=trigger_id, view=initial_modal_view)
                logger.info(
                    f"Opened pipeline selection modal for /praxis-pipeline, trigger_id: {trigger_id}"
                )
            except Exception as e:
                logger.error(f"Error opening modal for /praxis-pipeline: {e}")
            return None  # Empty 200 OK for slash command

        if command_to_process == "/praxis-plugin":
            logger.info(
                f"Constructing initial plugin selection modal for /praxis-plugin. Trigger ID: {trigger_id}"
            )
            plugin_service: PluginService = container.get_plugin_service()
            plugins: List[PluginInfo] = plugin_service.get_all_plugin_info()
            plugin_options: List[Dict[str, Any]] = []
            for plugin in plugins:
                plugin_options.append(
                    {
                        "text": {
                            "type": "plain_text",
                            "text": f"{plugin.name or plugin.id} - {plugin.description or 'No description'}"[
                                :75
                            ],
                        },
                        "value": plugin.id,
                    }
                )
            if len(plugin_options) > 100:
                plugin_options = plugin_options[:100]
            plugin_modal_view: Dict[str, Any] = {
                "type": "modal",
                "callback_id": "praxis_plugin_select_modal",
                "title": {"type": "plain_text", "text": "Select a Plugin"},
                "blocks": [
                    {
                        "type": "input",
                        "block_id": "plugin_select_block",
                        "label": {"type": "plain_text", "text": "Choose a plugin"},
                        "element": {
                            "type": "static_select",
                            "action_id": "plugin_select_action",
                            "placeholder": {
                                "type": "plain_text",
                                "text": "Select a plugin",
                            },
                            "options": plugin_options,
                        },
                    }
                ],
                "submit": {"type": "plain_text", "text": "Next"},
                "private_metadata": json.dumps(
                    {
                        "flow_type": "plugin_selection_initial",
                        "response_url": response_url,
                        "channel_id": payload.get("channel_id"),
                        "user_id": payload.get("user_id"),
                    }
                ),
            }
            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN:
                    logger.error("SLACK_BOT_TOKEN not set for /praxis-plugin")
                    return None
                if not trigger_id:
                    logger.error("trigger_id is missing for /praxis-plugin modal.")
                    return None
                await client.views_open(trigger_id=trigger_id, view=plugin_modal_view)
                logger.info(
                    f"Opened plugin selection modal for /praxis-plugin, trigger_id: {trigger_id}"
                )
            except Exception as e:
                logger.error(f"Error opening modal for /praxis-plugin: {e}")
            return None  # Empty 200 OK

        if command_to_process == "/praxis-agent":
            user_prompt = user_prompt_for_agent
            if not user_prompt:

                async def send_empty_prompt_message(url_to_respond: Any) -> None:
                    try:
                        async with httpx.AsyncClient(timeout=1800.0) as client_http:
                            await client_http.post(
                                url_to_respond,
                                json={
                                    "text": "Please provide a prompt after `/praxis-agent`.",
                                    "response_type": "ephemeral",
                                },
                            )
                    except Exception as e_resp:
                        logger.error(
                            f"Failed to send empty prompt message to Slack: {e_resp}"
                        )

                if response_url:
                    background_tasks.add_task(send_empty_prompt_message, response_url)
                return None  # Empty 200 OK

            async def send_ack_and_run_agent_direct() -> None:
                if response_url:
                    try:
                        async with httpx.AsyncClient(timeout=1800.0) as client_http:
                            await client_http.post(
                                response_url,
                                json={
                                    "text": f"Got your request: '{user_prompt[:50]}...'. Processing with Praxis Agent...",
                                    "response_type": "ephemeral",
                                },
                            )
                    except Exception as e_ack:
                        logger.error(f"Failed to send agent ack to Slack: {e_ack}")

                agent_response, error_message = await run_agent_for_slack(
                    prompt=user_prompt,
                    mcp_url=settings.MCP_URL,
                    mcp_transport=settings.MCP_TRANSPORT,
                )
                final_message_text = ""
                if error_message:
                    final_message_text = f"Sorry, there was an error processing your request: {error_message}"
                elif not agent_response:
                    final_message_text = "The Praxis Agent returned an empty response."
                else:
                    final_message_text = agent_response

                if response_url:
                    try:
                        async with httpx.AsyncClient(timeout=1800.0) as client_http:
                            if len(final_message_text) > 2900:
                                final_message_text = (
                                    final_message_text[:2900] + "... (truncated)"
                                )
                            await client_http.post(
                                response_url,
                                json={
                                    "text": final_message_text,
                                    "response_type": "in_channel",
                                },
                            )
                    except Exception as e_resp_final:
                        logger.error(
                            f"Failed to send final agent response to Slack: {e_resp_final}"
                        )

            background_tasks.add_task(send_ack_and_run_agent_direct)
            return None  # Empty 200 OK

        logger.warning(f"Unhandled direct slash command: {command_to_process}")
        if response_url:

            async def send_unknown_command_message(
                url_to_respond: Any, cmd_text: Any
            ) -> None:
                try:
                    async with httpx.AsyncClient(timeout=1800.0) as client_http:
                        await client_http.post(
                            url_to_respond,
                            json={
                                "text": f"Command '{cmd_text}' is not recognized by this endpoint.",
                                "response_type": "ephemeral",
                            },
                        )
                except Exception as e_unknown:
                    logger.error(f"Failed to send unknown cmd message: {e_unknown}")

            background_tasks.add_task(
                send_unknown_command_message, response_url, command_to_process
            )
        return None  # Empty 200 OK

    # Interactivity events (modals, buttons) are identified by payload_type from the JSON payload
    if payload_type == "block_actions":
        logger.info("Received block_actions payload.")

        actions = payload.get("actions", [])
        if not actions:
            logger.warning("block_actions payload missing 'actions' array.")
            return None

        action = actions[0]
        action_id = action.get("action_id")
        view_data = payload.get("view", {})
        view_id = view_data.get("id")
        original_private_metadata_str = view_data.get("private_metadata", "{}")
        view_callback_id = view_data.get("callback_id", "")  # Get callback_id here

        logger.info(
            f"block_actions: action_id='{action_id}', view_id='{view_id}', callback_id='{view_callback_id}'"
        )

        try:
            private_metadata = json.loads(original_private_metadata_str)
        except json.JSONDecodeError:
            logger.error(
                f"Failed to parse private_metadata in block_actions: {original_private_metadata_str}"
            )
            return None

        # We will remove the direct handling of pipeline_select_action from block_actions
        # as it will now be handled by view_submission.
        # If the button "pipeline_select_submit_button" is clicked and it's part of an actions block,
        # it might trigger a block_actions payload. We need to ensure this doesn't conflict.
        # A submit button in a modal typically triggers a view_submission.
        # If the "Next" button has action_id "pipeline_select_submit_button", and is NOT a submit type button for the modal itself,
        # it would come here. However, our primary path is view_submission from the modal's main submit or a button that acts as submit.

        if action_id == "pipeline_select_submit_button":
            # This case should ideally not be the primary path for modal submission.
            # The main "Submit" (or "Next") button on the modal should trigger a "view_submission".
            # If an "actions" block button is intended to submit the modal, it should be handled by `view_submission`.
            # However, if Slack sends a `block_actions` for a button press even with a modal submit,
            # we might need to acknowledge or handle it. For now, let's log and see.
            logger.info(
                f"pipeline_select_submit_button clicked, normally handled by view_submission. View ID: {view_id}"
            )
            # Potentially, we could repackage and push to view_submission logic, or just ignore if view_submission is expected.
            # For now, let's not update the view here to avoid conflicts with the view_submission flow.
            return None  # Acknowledge the block_action

        if action_id == "pipeline_select_action":
            # This block is for the `dispatch_action: true` scenario, which we've removed for pipeline selection.
            # So, this path should not be hit for `pipeline_select_action` anymore.
            # We will keep the logic for `plugin_select_action` as it still uses `dispatch_action: true`.
            logger.warning(
                "pipeline_select_action received in block_actions. This should now be handled by view_submission for pipelines."
            )
            # To be safe, we can return here to prevent any unintended processing for pipelines.
            return None

        # Existing logic for plugin_select_action (which still uses dispatch_action:true) remains
        if (
            action_id == "plugin_select_action"
        ):  # Note: This is for plugins, not pipelines
            selected_plugin_id = action.get("selected_option", {}).get("value")
            if not selected_plugin_id:
                logger.warning(
                    "plugin_select_action did not contain a selected_option value."
                )
                return None

            logger.info(f"Plugin selected: {selected_plugin_id}, view_id: {view_id}")
            plugin_service_block: PluginService = container.get_plugin_service()
            plugin_info_block: Optional[PluginInfo] = (
                plugin_service_block.get_plugin_info_by_id(selected_plugin_id)
            )

            if not plugin_info_block:
                logger.error(f"Could not find plugin info for ID: {selected_plugin_id}")
                return None

            plugin_param_blocks: List[Dict[str, Any]] = []
            if not plugin_info_block.input_types:
                plugin_param_blocks.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "This plugin has no direct inputs.",
                        },
                    }
                )
            else:
                plugin_param_blocks.append(
                    {
                        "type": "header",
                        "text": {"type": "plain_text", "text": "Plugin Inputs"},
                    }
                )
                for i_type in plugin_info_block.input_types:
                    block_id = f"plugin_input_{i_type.name}"
                    label = f"{i_type.name} (`{i_type.type}`)"
                    hint = i_type.description or f"Enter a {i_type.type} value."

                    input_element_block: Dict[str, Any] = {
                        "type": "plain_text_input",
                        "action_id": block_id,
                        "placeholder": {"type": "plain_text", "text": hint[:150]},
                    }
                    if i_type.type == "string" and len(hint) > 50:
                        input_element_block["multiline"] = True
                    elif i_type.type == "boolean":
                        input_element_block = {
                            "type": "static_select",
                            "action_id": block_id,
                            "placeholder": {
                                "type": "plain_text",
                                "text": "Select True or False",
                            },
                            "options": [
                                {
                                    "text": {"type": "plain_text", "text": "True"},
                                    "value": "true",
                                },
                                {
                                    "text": {"type": "plain_text", "text": "False"},
                                    "value": "false",
                                },
                            ],
                        }

                    plugin_param_blocks.append(
                        {
                            "type": "input",
                            "block_id": block_id,
                            "label": {"type": "plain_text", "text": label[:45]},
                            "element": input_element_block,
                            "optional": False,
                            "hint": {"type": "plain_text", "text": hint[:2000]},
                        }
                    )

            plugin_param_blocks.append({"type": "divider"})
            plugin_param_blocks.append(
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "Plugin Configuration"},
                }
            )
            if not plugin_info_block.config_fields:
                plugin_param_blocks.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "This plugin has no specific configuration fields. If it accepts a config, provide it as JSON below.",
                        },
                    }
                )
            else:
                config_desc_text = "This plugin has the following configuration fields (provide as JSON below):\n"
                for cfg_field in plugin_info_block.config_fields:
                    default_info = (
                        f", Default: `{cfg_field.default_value}`"
                        if cfg_field.default_value
                        else ""
                    )
                    req_info = " (required)" if cfg_field.required else ""
                    config_desc_text += f"- `{cfg_field.name}` (`{cfg_field.type}`){req_info}{default_info}: {cfg_field.description}\n"
                plugin_param_blocks.append(
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": config_desc_text[:2900]},
                    }
                )

            plugin_param_blocks.append(
                {
                    "type": "input",
                    "block_id": "plugin_config_json_block",
                    "label": {
                        "type": "plain_text",
                        "text": "Plugin Config (JSON string)",
                    },
                    "element": {
                        "type": "plain_text_input",
                        "action_id": "plugin_config_json_input",
                        "multiline": True,
                        "placeholder": {
                            "type": "plain_text",
                            "text": 'Enter plugin configuration as a JSON string, e.g., {"key": "value"}',
                        },
                    },
                    "optional": True,
                }
            )

            updated_private_metadata = private_metadata.copy()
            updated_private_metadata["flow_type"] = "plugin_parameter_submission"
            updated_private_metadata["plugin_id"] = selected_plugin_id

            plugin_config_modal_view: Dict[str, Any] = {
                "type": "modal",
                "callback_id": "praxis_plugin_params_modal",
                "title": {
                    "type": "plain_text",
                    "text": f"Configure: {plugin_info_block.name}"[:24],
                },
                "blocks": plugin_param_blocks,
                "submit": {"type": "plain_text", "text": "Run Plugin"},
                "private_metadata": json.dumps(updated_private_metadata),
            }

            client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)
            try:
                if not settings.SLACK_BOT_TOKEN:
                    return None
                await client.views_update(
                    view_id=view_id, view=plugin_config_modal_view
                )
                logger.info(
                    f"Updated modal with parameters for plugin: {selected_plugin_id}"
                )
            except Exception as e:
                logger.error(f"Error updating Slack modal for plugin parameters: {e}")
            return None
        logger.warning(f"Unhandled block_action action_id: {action_id}")
        return None

    if payload_type == "view_submission":
        logger.info("Received view_submission payload.")
        view_data = payload.get("view", {})
        original_private_metadata_str = view_data.get("private_metadata", "{}")
        view_callback_id = view_data.get("callback_id")

        logger.info(
            f"view_submission: callback_id='{view_callback_id}', view_id='{view_data.get('id')}'"
        )
        logger.debug(
            f"view_submission: private_metadata_str='{original_private_metadata_str}'"
        )
        logger.debug(
            f"view_submission: state_values='{json.dumps(view_data.get('state', {}).get('values', {}))}'"
        )

        try:
            private_metadata = json.loads(original_private_metadata_str)
        except json.JSONDecodeError:
            logger.error(
                f"Failed to parse private_metadata in view_submission: {original_private_metadata_str}"
            )
            return {
                "response_action": "errors",
                "errors": {
                    "_all": "Internal error processing request (PM parse failed)."
                },
            }

        flow_type = private_metadata.get("flow_type")
        logger.info(f"view_submission: flow_type='{flow_type}'")

        if (
            view_callback_id == "praxis_pipeline_select_modal"
            and flow_type == "pipeline_selection_initial"
        ):
            logger.info(
                "Handling submission from initial pipeline selection modal (praxis_pipeline_select_modal)."
            )

            state_values = view_data.get("state", {}).get("values", {})
            # The selected value will be under the block_id of the actions block and the action_id of the select element.
            # Our actions block_id is "pipeline_select_action_block" and select action_id is "pipeline_select_action"
            selected_pipeline_id = (
                state_values.get("pipeline_select_action_block", {})
                .get("pipeline_select_action", {})
                .get("selected_option", {})
                .get("value")
            )

            if not selected_pipeline_id:
                logger.error(
                    "No pipeline_id found in submission from praxis_pipeline_select_modal."
                )
                # Slack requires errors to be mapped to a block_id or input component's action_id
                # For a general error not tied to a specific input, we can try to return a generic error message
                # or associate it with the select block if possible.
                # However, Slack's error display for modals without an input block for the error is tricky.
                # For now, just log and Slack will likely show a generic "We had some trouble..."
                return {
                    "response_action": "errors",
                    "errors": {
                        "pipeline_select_action_block": "Please select a pipeline."
                    },
                }  # Or simply don't return errors and let it close.

            logger.info(
                f"Pipeline selected via initial modal submission: {selected_pipeline_id}. View ID: {view_data.get('id')}"
            )

            pipeline_registry = container.get_pipeline_registry()
            pipeline_def_submission: Optional[PipelineDefinition] = (
                pipeline_registry.get(selected_pipeline_id)
            )

            if not pipeline_def_submission:
                logger.error(
                    f"Could not find pipeline definition for ID: {selected_pipeline_id} from initial modal."
                )
                # This is an internal error, probably best to just close the modal or show a generic error.
                return {
                    "response_action": "clear"
                }  # Or update with an error message if possible

            pipeline_param_blocks: List[Dict[str, Any]] = []
            if not pipeline_def_submission.params:
                pipeline_param_blocks.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "This pipeline has no configurable parameters. Ready to run!",
                        },
                    }
                )
            else:
                for param_def in pipeline_def_submission.params:
                    block_id = f"param_input_{param_def.name}"  # This will be the key in state.values
                    # action_id within the element should also be unique or match block_id for inputs
                    element_action_id = f"param_action_{param_def.name}"
                    label = f"{param_def.name}{'*' if param_def.required else ''} (`{param_def.type}`)"
                    hint_text = (
                        param_def.description or f"Enter a {param_def.type} value."
                    )
                    if param_def.default is not None:
                        hint_text += f" Default: `{param_def.default}`"

                    input_element_pipeline: Dict[str, Any] = {
                        "type": "plain_text_input",
                        "action_id": element_action_id,  # ensure action_id is present for state submission
                        "placeholder": {"type": "plain_text", "text": hint_text[:150]},
                    }
                    if param_def.type == "string" and len(hint_text) > 50:
                        input_element_pipeline["multiline"] = True
                    elif param_def.type == "boolean":
                        input_element_pipeline = {
                            "type": "static_select",
                            "action_id": element_action_id,
                            "placeholder": {
                                "type": "plain_text",
                                "text": "Select True or False",
                            },
                            "options": [
                                {
                                    "text": {"type": "plain_text", "text": "True"},
                                    "value": "true",
                                },
                                {
                                    "text": {"type": "plain_text", "text": "False"},
                                    "value": "false",
                                },
                            ],
                        }
                        if param_def.default is not None:
                            initial_bool_value = (
                                "true" if param_def.default else "false"
                            )
                            input_element_pipeline["initial_option"] = {
                                "text": {
                                    "type": "plain_text",
                                    "text": initial_bool_value.capitalize(),
                                },
                                "value": initial_bool_value,
                            }
                    elif param_def.default is not None and isinstance(
                        param_def.default, (str, int, float)
                    ):
                        input_element_pipeline["initial_value"] = str(param_def.default)

                    if param_def.type in ["list", "dict"]:
                        input_element_pipeline["multiline"] = True

                    pipeline_param_blocks.append(
                        {
                            "type": "input",
                            "block_id": block_id,  # This block_id is the key for state values
                            "label": {"type": "plain_text", "text": label[:45]},
                            "element": input_element_pipeline,
                            "optional": not param_def.required,
                            "hint": {"type": "plain_text", "text": hint_text[:2000]}
                            if hint_text
                            else None,
                        }
                    )

            updated_private_metadata = (
                private_metadata.copy()
            )  # original private_metadata from the first modal
            updated_private_metadata["flow_type"] = (
                "pipeline_parameter_submission"  # New flow type for the next step
            )
            updated_private_metadata["pipeline_id"] = selected_pipeline_id

            # Add original response_url, channel_id, user_id if not already there (should be)
            if "response_url" not in updated_private_metadata:
                updated_private_metadata["response_url"] = payload.get("response_url")
            if "channel_id" not in updated_private_metadata:
                updated_private_metadata["channel_id"] = payload.get(
                    "channel_id"
                )  # This might be from the interaction payload, not original command
            if "user_id" not in updated_private_metadata:
                updated_private_metadata["user_id"] = payload.get("user", {}).get("id")

            pipeline_parameter_modal_view: Dict[str, Any] = {
                "type": "modal",
                "callback_id": "praxis_pipeline_params_modal",  # New callback_id for the parameter modal
                "title": {
                    "type": "plain_text",
                    "text": f"Configure: {pipeline_def_submission.name}"[:24],
                },
                "blocks": pipeline_param_blocks,
                "submit": {"type": "plain_text", "text": "Run Pipeline"},
                "private_metadata": json.dumps(updated_private_metadata),
            }

            logger.info(
                f"Prepared parameter modal view for pipeline {selected_pipeline_id}: {json.dumps(pipeline_parameter_modal_view, indent=2)}"
            )

            # For view_submission, we respond with an action, like updating the view.
            return {"response_action": "update", "view": pipeline_parameter_modal_view}

        if (
            view_callback_id == "praxis_plugin_select_modal"
            and flow_type == "plugin_selection_initial"
        ):
            logger.info(
                "Handling submission from initial plugin selection modal (praxis_plugin_select_modal)."
            )

            state_values = view_data.get("state", {}).get("values", {})
            # The selected value will be under the block_id of the input block and the action_id of the select element.
            # Our input block_id is "plugin_select_block" and select action_id is "plugin_select_action"
            selected_plugin_id = (
                state_values.get("plugin_select_block", {})
                .get("plugin_select_action", {})
                .get("selected_option", {})
                .get("value")
            )

            if not selected_plugin_id:
                logger.error(
                    "No plugin_id found in submission from praxis_plugin_select_modal."
                )
                return {
                    "response_action": "errors",
                    "errors": {"plugin_select_block": "Please select a plugin."},
                }

            logger.info(
                f"Plugin selected via initial modal submission: {selected_plugin_id}. View ID: {view_data.get('id')}"
            )

            plugin_service_submission: PluginService = container.get_plugin_service()
            plugin_info_submission: Optional[PluginInfo] = (
                plugin_service_submission.get_plugin_info_by_id(selected_plugin_id)
            )

            if not plugin_info_submission:
                logger.error(
                    f"Could not find plugin info for ID: {selected_plugin_id} from initial modal."
                )
                return {"response_action": "clear"}

            plugin_param_blocks_submission: List[Dict[str, Any]] = []
            if not plugin_info_submission.input_types:
                plugin_param_blocks_submission.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "This plugin has no direct inputs.",
                        },
                    }
                )
            else:
                plugin_param_blocks_submission.append(
                    {
                        "type": "header",
                        "text": {"type": "plain_text", "text": "Plugin Inputs"},
                    }
                )
                for i_type in plugin_info_submission.input_types:
                    block_id = f"plugin_input_{i_type.name}"
                    element_action_id = f"plugin_action_{i_type.name}"
                    label = f"{i_type.name} (`{i_type.type}`)"
                    hint = i_type.description or f"Enter a {i_type.type} value."

                    input_element_plugin: Dict[str, Any] = {
                        "type": "plain_text_input",
                        "action_id": element_action_id,
                        "placeholder": {"type": "plain_text", "text": hint[:150]},
                    }
                    if i_type.type == "string" and len(hint) > 50:
                        input_element_plugin["multiline"] = True
                    elif i_type.type == "boolean":
                        input_element_plugin = {
                            "type": "static_select",
                            "action_id": element_action_id,
                            "placeholder": {
                                "type": "plain_text",
                                "text": "Select True or False",
                            },
                            "options": [
                                {
                                    "text": {"type": "plain_text", "text": "True"},
                                    "value": "true",
                                },
                                {
                                    "text": {"type": "plain_text", "text": "False"},
                                    "value": "false",
                                },
                            ],
                        }

                    plugin_param_blocks_submission.append(
                        {
                            "type": "input",
                            "block_id": block_id,
                            "label": {"type": "plain_text", "text": label[:45]},
                            "element": input_element_plugin,
                            "optional": False,  # Assuming all plugin inputs are required for now for simplicity
                            "hint": {"type": "plain_text", "text": hint[:2000]},
                        }
                    )

            plugin_param_blocks_submission.append({"type": "divider"})
            plugin_param_blocks_submission.append(
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "Plugin Configuration"},
                }
            )
            if not plugin_info_submission.config_fields:
                plugin_param_blocks_submission.append(
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": "This plugin has no specific configuration fields. If it accepts a config, provide it as JSON below.",
                        },
                    }
                )
            else:
                config_desc_text = "This plugin has the following configuration fields (provide as JSON below):\n"
                for cfg_field in plugin_info_submission.config_fields:
                    default_info = (
                        f", Default: `{cfg_field.default_value}`"
                        if cfg_field.default_value is not None
                        else ""
                    )  # Check for None explicitly
                    req_info = " (required)" if cfg_field.required else ""
                    config_desc_text += f"- `{cfg_field.name}` (`{cfg_field.type}`){req_info}{default_info}: {cfg_field.description}\n"
                plugin_param_blocks_submission.append(
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": config_desc_text[:2900]},
                    }
                )

            plugin_param_blocks_submission.append(
                {
                    "type": "input",
                    "block_id": "plugin_config_json_block",  # Key for state.values
                    "label": {
                        "type": "plain_text",
                        "text": "Plugin Config (JSON string)",
                    },
                    "element": {
                        "type": "plain_text_input",
                        "action_id": "plugin_config_json_input",
                        "multiline": True,
                        "placeholder": {
                            "type": "plain_text",
                            "text": 'Enter plugin configuration as a JSON string, e.g., {"key": "value"}',
                        },
                    },
                    "optional": True,
                }
            )

            updated_private_metadata = private_metadata.copy()
            updated_private_metadata["flow_type"] = "plugin_parameter_submission"
            updated_private_metadata["plugin_id"] = selected_plugin_id

            plugin_parameter_modal_view: Dict[str, Any] = {
                "type": "modal",
                "callback_id": "praxis_plugin_params_modal",  # New callback_id for this modal
                "title": {
                    "type": "plain_text",
                    "text": f"Configure: {plugin_info_submission.name}"[:24],
                },
                "blocks": plugin_param_blocks_submission,
                "submit": {"type": "plain_text", "text": "Run Plugin"},
                "private_metadata": json.dumps(updated_private_metadata),
            }

            logger.info(
                f"Prepared parameter modal view for plugin {selected_plugin_id}: {json.dumps(plugin_parameter_modal_view, indent=2)}"
            )

            return {"response_action": "update", "view": plugin_parameter_modal_view}

        if (
            flow_type == "pipeline_parameter_submission"
            and view_callback_id == "praxis_pipeline_params_modal"
        ):
            pipeline_id = private_metadata.get("pipeline_id")
            response_url = private_metadata.get("response_url")

            if not pipeline_id:
                logger.error(
                    "pipeline_id missing in private_metadata for pipeline_parameter_submission"
                )
                return {
                    "response_action": "errors",
                    "errors": {"_all": "Internal error: Pipeline ID missing."},
                }

            pipeline_registry = container.get_pipeline_registry()
            pipeline_def_final: Optional[PipelineDefinition] = pipeline_registry.get(
                pipeline_id
            )

            if not pipeline_def_final:
                logger.error(
                    f"Could not find pipeline definition for ID: {pipeline_id} during submission"
                )
                return {
                    "response_action": "errors",
                    "errors": {
                        "_all": f"Internal error: Pipeline {pipeline_id} not found."
                    },
                }

            submitted_values = view_data.get("state", {}).get("values", {})
            parsed_params: Dict[str, Any] = {}
            param_errors: Dict[str, str] = {}
            logger.debug(
                f"Parsing pipeline_parameter_submission for pipeline {pipeline_id}. Submitted values: {json.dumps(submitted_values)}"
            )

            for param_def in pipeline_def_final.params:
                block_id = f"param_input_{param_def.name}"  # Key for the input block in state.values
                element_action_id = f"param_action_{param_def.name}"  # Key for the interactive element within that block's state

                value_entry_for_block = submitted_values.get(
                    block_id, {}
                )  # This is the dict for the specific input block
                param_raw_value: Optional[str] = None

                if param_def.type == "boolean":
                    # Value is at state.values[block_id][element_action_id].selected_option.value
                    param_raw_value = (
                        value_entry_for_block.get(element_action_id, {})
                        .get("selected_option", {})
                        .get("value")
                    )
                else:
                    # Value is at state.values[block_id][element_action_id].value
                    param_raw_value = value_entry_for_block.get(
                        element_action_id, {}
                    ).get("value")

                logger.debug(
                    f"For param '{param_def.name}' (block_id: {block_id}, el_action_id: {element_action_id}): raw_value = '{param_raw_value}'"
                )

                if param_raw_value is None or param_raw_value == "":
                    if param_def.required:
                        param_errors[block_id] = (
                            f"Parameter '{param_def.name}' is required."
                        )
                        continue
                    parsed_params[param_def.name] = (
                        param_def.default if param_raw_value is None else None
                    )
                    continue

                try:
                    if param_def.type == "string":
                        parsed_params[param_def.name] = str(param_raw_value)
                    elif param_def.type == "integer":
                        parsed_params[param_def.name] = int(param_raw_value)
                    elif param_def.type == "float":
                        parsed_params[param_def.name] = float(param_raw_value)
                    elif param_def.type == "boolean":
                        parsed_params[param_def.name] = (
                            param_raw_value.lower() == "true"
                        )
                    elif param_def.type == "list" or param_def.type == "dict":
                        try:
                            parsed_params[param_def.name] = json.loads(param_raw_value)
                        except json.JSONDecodeError:
                            param_errors[block_id] = (
                                f"Invalid JSON format for '{param_def.name}'."
                            )
                            continue
                    else:
                        logger.warning(
                            f"Unknown parameter type '{param_def.type}' for '{param_def.name}'. Treating as string."
                        )
                        parsed_params[param_def.name] = str(param_raw_value)
                except ValueError:
                    param_errors[block_id] = (
                        f"Invalid value for '{param_def.name}'. Expected {param_def.type}."
                    )

            if param_errors:
                logger.warning(
                    f"Validation errors for pipeline {pipeline_id} submission: {param_errors}"
                )
                return {"response_action": "errors", "errors": param_errors}

            logger.info(
                f"Parameters validated successfully for pipeline {pipeline_id}: {parsed_params}"
            )

            praxis_command_adapter = PraxisCommandAdapter()

            execution_params = {"params": parsed_params}

            adapter_meta: Dict[str, Any] = {
                "action_type": "RUN_PIPELINE",
                "target_id": pipeline_id,
                "execution_params": execution_params,
                "response_url": response_url,
                "channel_id": private_metadata.get("channel_id"),
                "user_id": private_metadata.get("user_id"),
                "command_text": f"/praxis-pipeline (modal submission for {pipeline_id})",
            }

            if response_url:
                try:
                    async with httpx.AsyncClient(timeout=1800.0) as http_client:
                        await http_client.post(
                            response_url,
                            json={
                                "text": f"✅ Pipeline '{pipeline_def_final.name}' accepted. Processing started...",
                                "response_type": "ephemeral",
                            },
                        )
                except Exception as e:
                    logger.error(f"Failed to send initial acceptance message: {e}")

            # MODIFICATION START: Create a wrapper to call run_pipeline_async then respond
            async def run_pipeline_and_then_respond() -> None:
                logger.info(
                    f"BG Task (Pipeline): Calling run_pipeline_async. Params: {json.dumps(execution_params)}, Meta: {json.dumps(adapter_meta)}"
                )
                task_run_result = await praxis_command_adapter.run_pipeline_async(
                    execution_params, adapter_meta
                )
                logger.info(
                    f"BG Task (Pipeline): run_pipeline_async completed. Result: {json.dumps(task_run_result)}"
                )
                if task_run_result and task_run_result.get("task_id"):
                    logger.info(
                        f"BG Task (Pipeline): Scheduling respond for task {task_run_result.get('task_id')}. Meta: {json.dumps(adapter_meta)}"
                    )
                    await praxis_command_adapter.respond(task_run_result, adapter_meta)
                else:
                    logger.warning(
                        f"BG Task (Pipeline): Not scheduling respond as task_id was not in run_pipeline_async result: {json.dumps(task_run_result)}"
                    )

            background_tasks.add_task(run_pipeline_and_then_respond)
            # MODIFICATION END

            return {"response_action": "clear"}
        if (
            flow_type == "plugin_parameter_submission"
            and view_callback_id == "praxis_plugin_params_modal"
        ):
            plugin_id = private_metadata.get("plugin_id")
            response_url = private_metadata.get("response_url")

            if not plugin_id:
                logger.error(
                    "plugin_id missing in private_metadata for plugin_parameter_submission"
                )
                return {
                    "response_action": "errors",
                    "errors": {"_all": "Internal error: Plugin ID missing."},
                }

            plugin_service_params: PluginService = container.get_plugin_service()
            plugin_info_params: Optional[PluginInfo] = (
                plugin_service_params.get_plugin_info_by_id(plugin_id)
            )

            if not plugin_info_params:
                logger.error(
                    f"Could not find plugin info for ID: {plugin_id} during submission"
                )
                return {
                    "response_action": "errors",
                    "errors": {
                        "_all": f"Internal error: Plugin {plugin_id} not found."
                    },
                }

            submitted_values = view_data.get("state", {}).get("values", {})
            parsed_inputs: Dict[str, Any] = {}
            parsed_config: Optional[Dict[str, Any]] = None
            plugin_errors: Dict[str, str] = {}

            # Parse plugin inputs
            for i_type in plugin_info_params.input_types:
                block_id = f"plugin_input_{i_type.name}"
                element_action_id = f"plugin_action_{i_type.name}"
                value_entry = submitted_values.get(block_id, {})
                plugin_raw_value: Optional[str] = None

                if i_type.type == "boolean":
                    plugin_raw_value = (
                        value_entry.get(element_action_id, {})
                        .get("selected_option", {})
                        .get("value")
                    )
                else:
                    plugin_raw_value = value_entry.get(element_action_id, {}).get(
                        "value"
                    )

                # For plugins, let's assume all defined inputs are required unless plugin logic handles optionality
                if plugin_raw_value is None or plugin_raw_value == "":
                    plugin_errors[block_id] = f"Input '{i_type.name}' is required."
                    continue

                try:
                    if i_type.type == "string":
                        parsed_inputs[i_type.name] = str(plugin_raw_value)
                    elif i_type.type == "integer":
                        parsed_inputs[i_type.name] = int(plugin_raw_value)
                    elif i_type.type == "number":
                        parsed_inputs[i_type.name] = float(
                            plugin_raw_value
                        )  # Assuming 'number' from TypeInfo maps to float
                    elif i_type.type == "boolean":
                        parsed_inputs[i_type.name] = plugin_raw_value.lower() == "true"
                    elif (
                        i_type.type == "array" or i_type.type == "object"
                    ):  # JSON string expected
                        try:
                            parsed_inputs[i_type.name] = json.loads(plugin_raw_value)
                        except json.JSONDecodeError:
                            plugin_errors[block_id] = (
                                f"Invalid JSON for '{i_type.name}'."
                            )
                    else:
                        parsed_inputs[i_type.name] = str(
                            plugin_raw_value
                        )  # Default to string
                except ValueError:
                    plugin_errors[block_id] = (
                        f"Invalid value for '{i_type.name}'. Expected {i_type.type}."
                    )

            # Parse plugin config
            config_block_id = "plugin_config_json_block"
            config_action_id = "plugin_config_json_input"
            config_json_str = (
                submitted_values.get(config_block_id, {})
                .get(config_action_id, {})
                .get("value")
            )

            if config_json_str:
                try:
                    parsed_config = json.loads(config_json_str)
                    if not isinstance(parsed_config, dict):
                        plugin_errors[config_block_id] = (
                            'Plugin config must be a valid JSON object (e.g., {"key": "value"}).'
                        )
                        parsed_config = None  # Ensure it's None if not a dict
                except json.JSONDecodeError:
                    plugin_errors[config_block_id] = (
                        "Invalid JSON format for Plugin Config."
                    )

            if plugin_errors:
                logger.warning(
                    f"Validation errors for plugin {plugin_id} submission: {plugin_errors}"
                )
                return {"response_action": "errors", "errors": plugin_errors}

            logger.info(
                f"Inputs/Config validated for plugin {plugin_id}. Inputs: {parsed_inputs}, Config: {parsed_config}"
            )

            praxis_command_adapter = PraxisCommandAdapter()
            execution_params = {
                "inputs": parsed_inputs,
                "config": parsed_config if parsed_config is not None else {},
            }
            plugin_adapter_meta: Dict[str, Any] = {
                "action_type": "RUN_PLUGIN",
                "target_id": plugin_id,
                "execution_params": execution_params,
                "response_url": response_url,
                "channel_id": private_metadata.get("channel_id"),
                "user_id": private_metadata.get("user_id"),
                "command_text": f"/praxis-plugin (modal submission for {plugin_id})",
            }

            if response_url:
                try:
                    async with httpx.AsyncClient(timeout=1800.0) as http_client:
                        await http_client.post(
                            response_url,
                            json={
                                "text": f"✅ Plugin '{plugin_info_params.name}' accepted. Processing started...",
                                "response_type": "ephemeral",
                            },
                        )
                except Exception as e:
                    logger.error(
                        f"Failed to send initial acceptance message for plugin run: {e}"
                    )

            # MODIFICATION START: Create a wrapper to call run_pipeline_async (for plugin) then respond
            async def run_plugin_and_then_respond() -> None:
                logger.info(
                    f"BG Task (Plugin): Calling run_pipeline_async. Params: {json.dumps(execution_params)}, Meta: {json.dumps(plugin_adapter_meta)}"
                )
                task_run_result = await praxis_command_adapter.run_pipeline_async(
                    execution_params, plugin_adapter_meta
                )
                logger.info(
                    f"BG Task (Plugin): run_pipeline_async completed. Result: {json.dumps(task_run_result)}"
                )
                if task_run_result and task_run_result.get("task_id"):
                    logger.info(
                        f"BG Task (Plugin): Scheduling respond for task {task_run_result.get('task_id')}. Meta: {json.dumps(plugin_adapter_meta)}"
                    )
                    await praxis_command_adapter.respond(
                        task_run_result, plugin_adapter_meta
                    )
                else:
                    logger.warning(
                        f"BG Task (Plugin): Not scheduling respond as task_id was not in run_pipeline_async result: {json.dumps(task_run_result)}"
                    )

            background_tasks.add_task(run_plugin_and_then_respond)
            # MODIFICATION END
            return {"response_action": "clear"}
        logger.warning(
            f"Unhandled view_submission flow_type: {flow_type} or callback_id: {view_callback_id}"
        )
        return {"response_action": "clear"}

    logger.warning(f"Unhandled Slack interactivity payload type: {payload_type}")
    return {"text": f"Received unhandled payload type: {payload_type}"}
