from typing import Any, Dict, Tuple
from fastapi import Request

from .base import WebhookAdapter


class TestEchoAdapter(WebhookAdapter):
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        body = await request.json()
        return {"transcript": body.get("text", "")}, {}
