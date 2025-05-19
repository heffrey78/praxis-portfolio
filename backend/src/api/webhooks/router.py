from fastapi import APIRouter, HTTPException, Request
import asyncio

from .slack import SlackAdapter
from .github import GitHubPRAdapter, GitHubPRCommentAdapter
from .email import SendGridAdapter
from .test_echo import TestEchoAdapter
from .base import WebhookAdapter

router = APIRouter(prefix="/api/webhooks", tags=["Webhooks"])

ADAPTERS: dict[str, WebhookAdapter] = {
    "slack_thread_summary": SlackAdapter(),
    "github_pr_review": GitHubPRAdapter(),
    "github_pr_comment_review": GitHubPRCommentAdapter(),
    "email_ingest": SendGridAdapter(),
    "test_echo": TestEchoAdapter(),
}


@router.post("/{source}", status_code=200)
async def handle(source: str, request: Request):
    adapter = ADAPTERS.get(source)
    if not adapter:
        raise HTTPException(404, f"unknown webhook source '{source}'")
    params, meta = await adapter.parse(request)
    task_id = await adapter.run_pipeline(params)
    asyncio.create_task(adapter.respond({"task_id": task_id}, meta))
    return {"queued": True, "task_id": task_id}
