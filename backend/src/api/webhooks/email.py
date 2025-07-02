from typing import Any, Dict, Tuple

from fastapi import Request

from .base import WebhookAdapter


class SendGridAdapter(WebhookAdapter):
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        form = await request.form()
        text = form.get("text") or ""
        params = {"transcript": text}
        meta = {
            "from": form.get("from"),
            "to": form.get("to"),
            "subject": form.get("subject"),
            "raw": form.get("email"),
        }
        return params, meta

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        """Send response back via email."""
        # TODO: Implement email sending logic
