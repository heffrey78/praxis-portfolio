from typing import Any, Dict, Tuple
from fastapi import Request

from .base import WebhookAdapter


class SlackAdapter(WebhookAdapter):
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        form = await request.form()
        text = form.get("text") or ""
        params = {"transcript": text}
        meta = {"response_url": form.get("response_url")}
        return params, meta
