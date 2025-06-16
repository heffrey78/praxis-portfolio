from typing import Any, Dict, Tuple

from fastapi import Request

from .base import WebhookAdapter


class GitHubPRAdapter(WebhookAdapter):
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        body = await request.json()
        pr = body.get("pull_request", {})
        params = {"transcript": pr.get("diff_url", "")}
        meta = {
            "repo": body.get("repository", {}).get("full_name"),
            "html_url": pr.get("html_url"),
        }
        return params, meta

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        """Send response back to GitHub (e.g., as a PR comment)."""
        # TODO: Implement GitHub API call to post comment on PR


class GitHubPRCommentAdapter(WebhookAdapter):
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        body = await request.json()
        pr = body.get("pull_request", {})
        params = {"transcript": pr.get("diff_url", "")}
        meta = {
            "repo": body.get("repository", {}).get("full_name"),
            "html_url": pr.get("html_url"),
            "comment_id": body.get("comment", {}).get("id"),
        }
        return params, meta

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        """Send response back to GitHub (e.g., update PR comment)."""
        # TODO: Implement GitHub API call to update comment on PR
