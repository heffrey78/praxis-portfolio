from typing import Any, Dict, Tuple

from fastapi import Request

from .base import WebhookAdapter


class TestEchoAdapter(WebhookAdapter):
    async def parse(self, request: Request) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        body = await request.json()
        return {"transcript": body.get("text", "")}, {}

    async def respond(self, result: Any, extras: Dict[str, Any]) -> None:
        """Echo the result for testing."""
        # For testing, just log the result
        import logging

        logger = logging.getLogger(__name__)
        logger.info(f"TestEchoAdapter response: {result}")
