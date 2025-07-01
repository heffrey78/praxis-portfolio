import asyncio
import logging
import re  # For parsing Slack links
from typing import Any, Dict, List, Optional, Tuple, cast

import httpx
from fastapi import Request  # Removed APIRouter, Form, BackgroundTasks
from slack_sdk.errors import SlackApiError

# Import new adapter
# Import slack_sdk components
from slack_sdk.web.async_client import AsyncWebClient  # Use async client

from src.config import settings  # Use global settings object for SLACK_BOT_TOKEN
from src.core.dependency_container import (
    DependencyContainer,
)  # Keep this import for the respond method

from .base import WebhookAdapter

logger = logging.getLogger(__name__)

# Regex to capture channel_id and message_ts from a Slack permalink
# Example: https://YOUR_WORKSPACE.slack.com/archives/C_CHANNEL_ID/pTIMESTAMP_WITHOUT_DOT
# The timestamp from the URL (pXXXXXXXXXXXXXXXX) needs a dot inserted before the last 6 digits.
SLACK_MESSAGE_LINK_REGEX = re.compile(
    r"https://[a-zA-Z0-9.-]+\.slack\.com/archives/([A-Z0-9]+)/p([0-9]{10,})"
)
DEFAULT_CHANNEL_MESSAGE_COUNT = 20


# Helper to truncate potentially large data for logging
def _truncate_string(data_string: str, max_length: int = 200) -> str:
    if len(data_string) > max_length:
        return data_string[:max_length] + "... (truncated)"
    return data_string


class SlackAdapter(WebhookAdapter):
    pipeline_id: str = "slack_thread_summary"
    _user_info_cache: Dict[str, str] = {}  # Simple in-memory cache for user info

    async def _fetch_user_name(self, client: AsyncWebClient, user_id: str) -> str:
        if not user_id:
            return "Unknown User"
        if user_id in self._user_info_cache:
            return self._user_info_cache[user_id]
        try:
            user_info_response = await client.users_info(user=user_id)
            # AsyncSlackResponse behaves like a dict but isn't typed as one
            response_data = cast(Dict[str, Any], user_info_response)
            user_data = response_data.get("user", {})
            user_name = user_data.get("real_name") or user_data.get("name") or user_id
            self._user_info_cache[user_id] = user_name
            return user_name
        except SlackApiError as e_user:
            logger.error(f"Error fetching user info for {user_id}: {e_user}")
            return user_id  # Fallback to user_id
        except Exception as e_generic_user:
            logger.error(
                f"Generic error fetching user info for {user_id}: {e_generic_user}",
                exc_info=True,
            )
            return user_id

    async def _compile_transcript_from_messages(
        self,
        client: AsyncWebClient,
        messages: List[Dict[str, Any]],
        fetch_names: bool = True,
    ) -> str:
        transcript_parts = []
        # Sort messages by timestamp (ts) to ensure chronological order before compiling.
        # Slack's conversations.replies generally returns them in order, but good to be sure.
        sorted_messages = sorted(messages, key=lambda m: float(m.get("ts", 0)))
        for message in sorted_messages:
            user_id = message.get("user")
            text = message.get("text", "")
            # Filter out thread broadcast messages (subtypes like 'thread_broadcast' or 'file_comment')
            # These often just refer to the parent message and don't add to the discussion content for summary.
            # Also filter out messages that are part of the original post if it's a broadcast, to avoid duplication.
            # Typical user messages don't have a subtype. Channel join/leave messages might have one.
            subtype = message.get("subtype")
            if subtype in [
                "thread_broadcast",
                "file_comment",
                "channel_join",
                "channel_leave",
                "bot_add",
                "bot_remove",
            ]:
                continue  # Skip these message subtypes

            if user_id and text and fetch_names:
                user_name = await self._fetch_user_name(client, user_id)
                transcript_parts.append(f"{user_name}: {text}")
            elif text:  # Message without a user (e.g., some bot messages or app messages not covered by subtype filter)
                transcript_parts.append(text)
        return "\n".join(transcript_parts)

    def _parse_slack_permalink(self, link: str) -> Optional[Tuple[str, str]]:
        match = SLACK_MESSAGE_LINK_REGEX.match(link)
        if match:
            channel_id = match.group(1)
            ts_no_dot = match.group(2)
            if len(ts_no_dot) > 6:
                # Insert dot to make it a valid Slack TS for API (e.g., 1234567890123456 -> 1234567890.123456)
                message_ts = f"{ts_no_dot[:-6]}.{ts_no_dot[-6:]}"
                return channel_id, message_ts
        return None

    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        form_data = await request.form()
        logger.debug(
            f"SlackAdapter.parse: Received form data: { {k: _truncate_string(str(v)) for k, v in form_data.items()} }"
        )

        command_text = str(form_data.get("text", "")).strip()
        response_url = form_data.get("response_url")
        # channel_id from payload is where the command was typed
        payload_channel_id_raw = form_data.get("channel_id")
        payload_channel_id = (
            str(payload_channel_id_raw) if payload_channel_id_raw else None
        )
        # thread_ts from payload indicates if command was typed *in* a thread reply box (which slash commands aren't supported for)
        # payload_thread_ts = form_data.get("thread_ts")

        transcript_to_summarize = ""
        self._user_info_cache.clear()

        slack_bot_token = settings.SLACK_BOT_TOKEN
        meta = {
            "response_url": response_url,
            "channel_id": payload_channel_id,
            "thread_ts": None,
        }  # thread_ts in meta for potential threaded response

        if not slack_bot_token:
            logger.warning("SLACK_BOT_TOKEN is not configured. Cannot fetch messages.")
            # If command_text was a link or count, it won't be processed.
            # If it was empty, this message is appropriate.
            transcript_to_summarize = (
                "SLACK_BOT_TOKEN not configured. Analysis cannot proceed."
            )
            params = {"transcript": transcript_to_summarize}
            return params, meta

        client = AsyncWebClient(token=slack_bot_token)

        parsed_link_info = self._parse_slack_permalink(command_text)

        if parsed_link_info:
            link_channel_id, link_message_ts = parsed_link_info
            logger.info(
                f"Slack permalink detected: channel_id={link_channel_id}, message_ts={link_message_ts}. Fetching linked message/thread."
            )
            meta["thread_ts"] = (
                link_message_ts  # Ensure replies go to this thread if applicable
            )
            meta["channel_id"] = (
                link_channel_id  # Ensure response context is the linked channel
            )
            try:
                messages_from_link = []
                cursor = None
                while True:
                    replies_response = await client.conversations_replies(
                        channel=link_channel_id,
                        ts=link_message_ts,
                        cursor=cursor,
                        limit=200,
                    )
                    fetched_messages: List[Dict[str, Any]] = cast(
                        Dict[str, Any], replies_response
                    ).get("messages", [])
                    if not fetched_messages:
                        break
                    messages_from_link.extend(fetched_messages)
                    response_metadata = cast(Dict[str, Any], replies_response).get(
                        "response_metadata", {}
                    )
                    cursor = response_metadata.get("next_cursor")
                    if not cursor:
                        break

                if messages_from_link:
                    transcript_to_summarize = (
                        await self._compile_transcript_from_messages(
                            client, messages_from_link
                        )
                    )
                    logger.info(
                        f"Successfully compiled transcript from permalink. Length: {len(transcript_to_summarize)}"
                    )
                else:
                    logger.info(
                        f"No messages found for the provided permalink (channel: {link_channel_id}, ts: {link_message_ts})."
                    )
                    transcript_to_summarize = (
                        "Could not fetch content for the provided Slack link."
                    )
            except SlackApiError as e:
                logger.error(
                    f"Slack API error fetching for permalink (channel: {link_channel_id}, ts: {link_message_ts}): {e}"
                )
                transcript_to_summarize = f"Error fetching content for Slack link: {e.response.get('error', 'Unknown API error') if e.response else str(e)}"
            except Exception as e:
                logger.error(
                    f"Generic error fetching for permalink: {e}", exc_info=True
                )
                transcript_to_summarize = "An unexpected error occurred while fetching content for the Slack link."

        else:  # Not a permalink. Treat command_text as potential count or fetch default from channel history.
            message_count_to_fetch = DEFAULT_CHANNEL_MESSAGE_COUNT
            if (
                command_text
            ):  # If command_text is not empty and not a link, try to parse as count
                try:
                    parsed_count = int(command_text)
                    if parsed_count > 0:
                        message_count_to_fetch = min(
                            parsed_count, 1000
                        )  # Slack API limit for history is 1000
                        logger.info(
                            f"Using custom message count: {message_count_to_fetch}"
                        )
                    else:
                        logger.warning(
                            f"Invalid message count '{command_text}'. Defaulting to {DEFAULT_CHANNEL_MESSAGE_COUNT}."
                        )
                except ValueError:
                    logger.warning(
                        f"Could not parse '{command_text}' as a message count. Defaulting to {DEFAULT_CHANNEL_MESSAGE_COUNT}."
                    )

            if payload_channel_id:
                logger.info(
                    f"Fetching last {message_count_to_fetch} messages from channel {payload_channel_id}."
                )
                try:
                    history_response = await client.conversations_history(
                        channel=payload_channel_id, limit=message_count_to_fetch
                    )
                    channel_messages: List[Dict[str, Any]] = cast(
                        Dict[str, Any], history_response
                    ).get("messages", [])
                    if channel_messages:
                        # For channel history, we simplify: user names for parent messages, but don't expand threads here.
                        transcript_to_summarize = (
                            await self._compile_transcript_from_messages(
                                client, channel_messages, fetch_names=True
                            )
                        )
                        logger.info(
                            f"Successfully compiled transcript from last {message_count_to_fetch} channel messages. Length: {len(transcript_to_summarize)}"
                        )
                    else:
                        logger.info(
                            f"No messages found in channel {payload_channel_id}."
                        )
                        transcript_to_summarize = (
                            "No recent messages found in this channel."
                        )
                except SlackApiError as e:
                    logger.error(
                        f"Slack API error fetching channel history for {payload_channel_id}: {e}"
                    )
                    transcript_to_summarize = f"Error fetching channel history: {e.response.get('error', 'Unknown API error') if e.response else str(e)}"
                except Exception as e:
                    logger.error(
                        f"Generic error fetching channel history for {payload_channel_id}: {e}",
                        exc_info=True,
                    )
                    transcript_to_summarize = (
                        "An unexpected error occurred while fetching channel history."
                    )
            else:
                logger.warning(
                    "No command text (or unparsable as count), no link, and no payload_channel_id. Cannot determine what to summarize."
                )
                transcript_to_summarize = "Could not determine what to summarize. Please use in a channel, provide a message link, or specify a message count."

        if (
            not transcript_to_summarize.strip()
        ):  # If transcript is empty or only whitespace
            # This can happen if link has no text content, or channel has no text messages, or count is 0 (though we try to prevent that)
            logger.info(
                "Transcript is empty after processing. Setting a placeholder message."
            )
            transcript_to_summarize = (
                "No textual content found to summarize for the given request."
            )

        params = {"transcript": transcript_to_summarize}
        logger.debug(
            f"SlackAdapter.parse FINAL: Params: {{'transcript': '{_truncate_string(transcript_to_summarize)}'}}, Meta: {meta}"
        )
        return params, meta

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        task_id = result.get("task_id")
        response_url = extras.get("response_url")
        # thread_ts for response should come from meta, which is populated if link was parsed or if command was in thread (not possible for slash)
        response_thread_ts = extras.get("thread_ts")

        logger.info(
            f"SlackAdapter.respond: Attempting to respond for task_id: {task_id} to response_url: {response_url}. response_thread_ts: {response_thread_ts}"
        )

        error_message = "An error occurred processing your request."

        if not task_id or not response_url:
            logger.error(
                f"SlackAdapter.respond: Missing task_id or response_url. task_id: {task_id}, response_url: {response_url}, Result: {result}, Extras: {extras}"
            )
            return

        container = (
            DependencyContainer()
        )  # This instance is for task_manager and artifact_manager
        task_manager = container.get_task_manager()
        artifact_manager = container.get_artifact_manager()

        try:
            max_attempts = 60
            poll_interval = 0.5  # seconds
            status = "unknown"  # Initialize status before the loop
            for attempt in range(max_attempts):
                loop_start_time = asyncio.get_running_loop().time()
                logger.debug(
                    f"SlackAdapter.respond: Polling for task {task_id}, attempt {attempt + 1}/{max_attempts}. Time in loop: {(attempt * poll_interval):.1f}s"
                )

                task_details = None
                status_after_fetch: str = "not_fetched_yet"
                try:
                    logger.debug(
                        f"SlackAdapter.respond: Task {task_id}, Attempt {attempt + 1}: About to call task_manager.get_task_details."
                    )
                    task_details = task_manager.get_task_details(task_id)
                    status_after_fetch = (
                        str(task_details.get("status", "unknown"))
                        if task_details
                        else "unknown_after_fetch"
                    )
                    logger.debug(
                        f"SlackAdapter.respond: Task {task_id}, Attempt {attempt + 1}: task_manager.get_task_details returned. Status: {status_after_fetch}"
                    )
                except Exception as e_fetch:
                    logger.error(
                        f"SlackAdapter.respond: Task {task_id}, Attempt {attempt + 1}: Error during get_task_details: {e_fetch}",
                        exc_info=True,
                    )
                    status_after_fetch = "error_fetching"

                status = status_after_fetch

                if status == "completed":
                    logger.info(
                        f"SlackAdapter.respond: Task {task_id} completed. Fetching summary artifact."
                    )
                    artifact_name = "summary.txt"
                    artifact_subdir = "text"
                    logger.debug(
                        f"SlackAdapter.respond: Attempting to load artifact '{artifact_subdir}/{artifact_name}' for task {task_id}"
                    )
                    try:
                        summary_content_bytes = artifact_manager.read_artifact(
                            task_id, artifact_name, subdir=artifact_subdir
                        )
                        summary_content = (
                            summary_content_bytes.decode("utf-8")
                            if isinstance(summary_content_bytes, bytes)
                            else summary_content_bytes
                        )
                        logger.info(
                            f"SlackAdapter.respond: Successfully loaded artifact for task {task_id}. Content (first 100 chars): '{_truncate_string(summary_content, 100)}'"
                        )

                        response_payload = {
                            "text": f"Here's your summary:\n\n{summary_content}"
                        }
                        if (
                            response_thread_ts
                        ):  # Use the thread_ts from meta for contextual reply
                            response_payload["thread_ts"] = response_thread_ts

                        logger.debug(
                            f"SlackAdapter.respond: Sending payload to Slack for task {task_id}: {_truncate_string(str(response_payload), 500)}"
                        )
                        async with httpx.AsyncClient(timeout=1800.0) as http_client:
                            await http_client.post(response_url, json=response_payload)
                        logger.info(
                            f"SlackAdapter.respond: Successfully sent summary for task {task_id} to Slack."
                        )
                        return  # Exit after successful completion and response
                    except FileNotFoundError:
                        logger.error(
                            f"SlackAdapter.respond: Artifact '{artifact_subdir}/{artifact_name}' not found for task {task_id}."
                        )
                        error_message = (
                            "Sorry, I couldn't retrieve the summary artifact."
                        )
                    except Exception as e:
                        logger.error(
                            f"SlackAdapter.respond: Error processing or sending summary for task {task_id}: {e}",
                            exc_info=True,
                        )
                        error_message = f"Sorry, an error occurred while processing your summary: {str(e)}"
                    break
                if status == "failed":
                    task_error_detail = (
                        task_details.get("error", "Unknown error")
                        if task_details
                        else "Task details not found"
                    )
                    logger.error(
                        f"SlackAdapter.respond: Task {task_id} failed. Error: {task_error_detail}"
                    )
                    error_message = (
                        f"Sorry, the summarization task failed: {task_error_detail}"
                    )
                    break
                if status == "cancelled":
                    logger.warning(
                        f"SlackAdapter.respond: Task {task_id} was cancelled."
                    )
                    error_message = "The summarization task was cancelled."
                    break
                if status == "unknown_after_fetch" or task_details is None:
                    logger.error(
                        f"SlackAdapter.respond: Task {task_id} not found or status unknown ('{status}') after {attempt +1} attempts."
                    )
                    if attempt > 10:
                        logger.warning(
                            f"SlackAdapter.respond: Task {task_id} consistently not found. Breaking poll early."
                        )
                        error_message = (
                            "Sorry, I could not find the status of your task."
                        )
                        break

                loop_end_time = asyncio.get_event_loop().time()
                processing_time = loop_end_time - loop_start_time
                logger.debug(
                    f"SlackAdapter.respond: Task {task_id}, Attempt {attempt + 1}: Loop processing took {processing_time:.4f}s. About to sleep for {poll_interval}s."
                )
                await asyncio.sleep(poll_interval)
            else:
                logger.warning(
                    f"SlackAdapter.respond: Task {task_id} did not complete after {max_attempts} attempts. Last known status: {status}. Sending timeout message."
                )
                timeout_message = {
                    "text": f"Processing for your request (Task {task_id}) is taking longer than expected. Please check the task status later using Praxis tools.",
                    "response_type": "ephemeral",  # Keep it ephemeral if it timed out, less noise
                }
                if response_thread_ts:
                    timeout_message["thread_ts"] = response_thread_ts
                async with httpx.AsyncClient(timeout=1800.0) as client:
                    await client.post(response_url, json=timeout_message)

            # Send error message if one was set during processing
            if error_message != "An error occurred processing your request.":
                try:
                    error_payload = {
                        "text": error_message,
                        "response_type": "ephemeral",
                    }
                    if response_thread_ts:
                        error_payload["thread_ts"] = response_thread_ts
                    async with httpx.AsyncClient(timeout=1800.0) as client:
                        await client.post(response_url, json=error_payload)
                except Exception as slack_error_send_err:
                    logger.error(
                        f"SlackAdapter.respond: Failed to send error message to Slack for task {task_id}: {slack_error_send_err}"
                    )

        except Exception as e:
            logger.error(
                f"SlackAdapter.respond: Unexpected error while responding for task {task_id}: {e}",
                exc_info=True,
            )
            # Attempt to send a generic error message to Slack if possible
            if response_url:
                try:
                    error_payload = {
                        "text": f"A critical error occurred while trying to provide a response for your request (Task {task_id}). Details: {str(e)}",
                        "response_type": "ephemeral",
                    }
                    if response_thread_ts:
                        error_payload["thread_ts"] = response_thread_ts
                    async with httpx.AsyncClient(timeout=1800.0) as client:
                        await client.post(response_url, json=error_payload)
                except Exception as slack_send_err:
                    logger.error(
                        f"SlackAdapter.respond: Failed to send final error message to Slack for task {task_id}: {slack_send_err}"
                    )


# Endpoint definitions are now removed from this file and will be handled in router.py
