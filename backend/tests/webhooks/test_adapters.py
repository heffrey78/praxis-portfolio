import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import Request
from slack_sdk.errors import SlackApiError
from slack_sdk.web.async_client import AsyncWebClient
from starlette.datastructures import FormData

from src.api.webhooks.email import SendGridAdapter
from src.api.webhooks.github import GitHubPRAdapter, GitHubPRCommentAdapter
from src.api.webhooks.slack import DEFAULT_CHANNEL_MESSAGE_COUNT, SlackAdapter
from src.api.webhooks.test_echo import TestEchoAdapter

BASE = Path(__file__).resolve().parent.parent / "fixtures" / "webhooks"


@pytest.mark.asyncio()
async def test_slack_parse_no_token(tmp_path):
    """Tests SlackAdapter.parse when SLACK_BOT_TOKEN is not configured."""
    data = {}
    with (BASE / "slack_thread_summary.form").open() as f:
        for line in f.read().splitlines():
            key, value = line.split("=", 1)
            data[key] = value
    adapter = SlackAdapter()
    request = Request({"type": "http", "method": "POST"})
    request._form = FormData(data)

    with patch("src.api.webhooks.slack.settings") as mock_settings:
        mock_settings.SLACK_BOT_TOKEN = None
        params, meta = await adapter.parse(request)

    assert (
        params["transcript"]
        == "SLACK_BOT_TOKEN not configured. Analysis cannot proceed."
    )
    assert meta["response_url"] == data["response_url"]
    assert meta["channel_id"] == data.get("channel_id")


@pytest.mark.asyncio()
async def test_slack_parse_channel_not_found(tmp_path):
    """Tests SlackAdapter.parse when token is present but channel history fetch fails."""
    data = {}
    with (BASE / "slack_thread_summary.form").open() as f:
        for line in f.read().splitlines():
            key, value = line.split("=", 1)
            data[key] = value

    data["text"] = ""

    adapter = SlackAdapter()
    request = Request({"type": "http", "method": "POST"})
    request._form = FormData(data)

    with patch("src.api.webhooks.slack.settings") as mock_settings:
        mock_settings.SLACK_BOT_TOKEN = "dummy_token_for_test"

        with patch(
            "src.api.webhooks.slack.AsyncWebClient", spec=AsyncWebClient
        ) as MockAsyncWebClient:
            mock_client_instance = AsyncMock()
            mock_client_instance.conversations_history.side_effect = SlackApiError(
                message="Simulated channel_not_found error",
                response={"ok": False, "error": "channel_not_found"},
            )
            MockAsyncWebClient.return_value = mock_client_instance

            params, meta = await adapter.parse(request)

    assert params["transcript"] == "Error fetching channel history: channel_not_found"
    assert meta["response_url"] == data["response_url"]
    mock_client_instance.conversations_history.assert_called_once_with(
        channel=data.get("channel_id"), limit=DEFAULT_CHANNEL_MESSAGE_COUNT
    )


@pytest.mark.asyncio()
async def test_github_parse():
    with (BASE / "github_pr_review.json").open() as f:
        payload = json.load(f)
    adapter = GitHubPRAdapter()
    request = Request({"type": "http", "method": "POST"})
    request._body = json.dumps(payload).encode()
    request._json = payload
    params, meta = await adapter.parse(request)
    assert params["transcript"] == payload["pull_request"]["diff_url"]
    assert meta["repo"] == payload["repository"]["full_name"]


@pytest.mark.asyncio()
async def test_github_comment_parse():
    with (BASE / "github_pr_comment_review.json").open() as f:
        payload = json.load(f)
    adapter = GitHubPRCommentAdapter()
    request = Request({"type": "http", "method": "POST"})
    request._body = json.dumps(payload).encode()
    request._json = payload
    params, meta = await adapter.parse(request)
    assert meta["comment_id"] == payload["comment"]["id"]


@pytest.mark.asyncio()
async def test_email_parse(tmp_path):
    data = {}
    with (BASE / "email_ingest.form").open() as f:
        for line in f.read().splitlines():
            key, value = line.split("=", 1)
            data[key] = value
    adapter = SendGridAdapter()
    request = Request({"type": "http", "method": "POST"})
    request._form = FormData(data)
    params, meta = await adapter.parse(request)
    assert params["transcript"] == data["text"]
    assert meta["subject"] == data["subject"]


@pytest.mark.asyncio()
async def test_echo_parse():
    with (BASE / "test_echo.json").open() as f:
        payload = json.load(f)
    adapter = TestEchoAdapter()
    request = Request({"type": "http", "method": "POST"})
    request._body = json.dumps(payload).encode()
    request._json = payload
    params, _ = await adapter.parse(request)
    assert params["transcript"] == "hello"
