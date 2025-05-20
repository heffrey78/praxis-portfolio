import json
from pathlib import Path
from fastapi import Request
from starlette.datastructures import FormData
import pytest

from src.api.webhooks.slack import SlackAdapter
from src.api.webhooks.github import GitHubPRAdapter, GitHubPRCommentAdapter
from src.api.webhooks.email import SendGridAdapter
from src.api.webhooks.test_echo import TestEchoAdapter

BASE = Path(__file__).resolve().parent.parent / "fixtures" / "webhooks"


@pytest.mark.asyncio
async def test_slack_parse(tmp_path):
    data = {}
    with open(BASE / 'slack_thread_summary.form') as f:
        for line in f.read().splitlines():
            key, value = line.split('=', 1)
            data[key] = value
    adapter = SlackAdapter()
    request = Request({'type': 'http', 'method': 'POST'})
    request._form = FormData(data)
    params, meta = await adapter.parse(request)
    assert params['transcript'] == "Error fetching channel history: channel_not_found"
    assert meta['response_url'] == data['response_url']


@pytest.mark.asyncio
async def test_github_parse():
    payload = json.load(open(BASE / 'github_pr_review.json'))
    adapter = GitHubPRAdapter()
    request = Request({'type': 'http', 'method': 'POST'})
    request._body = json.dumps(payload).encode()
    request._json = payload
    params, meta = await adapter.parse(request)
    assert params['transcript'] == payload['pull_request']['diff_url']
    assert meta['repo'] == payload['repository']['full_name']


@pytest.mark.asyncio
async def test_github_comment_parse():
    payload = json.load(open(BASE / 'github_pr_comment_review.json'))
    adapter = GitHubPRCommentAdapter()
    request = Request({'type': 'http', 'method': 'POST'})
    request._body = json.dumps(payload).encode()
    request._json = payload
    params, meta = await adapter.parse(request)
    assert meta['comment_id'] == payload['comment']['id']


@pytest.mark.asyncio
async def test_email_parse(tmp_path):
    data = {}
    with open(BASE / 'email_ingest.form') as f:
        for line in f.read().splitlines():
            key, value = line.split('=', 1)
            data[key] = value
    adapter = SendGridAdapter()
    request = Request({'type': 'http', 'method': 'POST'})
    request._form = FormData(data)
    params, meta = await adapter.parse(request)
    assert params['transcript'] == data['text']
    assert meta['subject'] == data['subject']


@pytest.mark.asyncio
async def test_echo_parse():
    payload = json.load(open(BASE / 'test_echo.json'))
    adapter = TestEchoAdapter()
    request = Request({'type': 'http', 'method': 'POST'})
    request._body = json.dumps(payload).encode()
    request._json = payload
    params, _ = await adapter.parse(request)
    assert params['transcript'] == 'hello'

