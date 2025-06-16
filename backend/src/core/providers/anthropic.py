"""Anthropic service provider implementation."""

import asyncio
import logging
import os
from typing import Any, AsyncGenerator, Dict, List, Optional

from anthropic import (
    AnthropicError,
    APIError,
    AsyncAnthropic,
)
from anthropic import (
    RateLimitError as AnthropicRateLimitError,
)
from typing_extensions import override

from .base import ChatProvider
from .errors import (
    AuthenticationError,
    ContextLengthExceededError,
    InvalidRequestError,
    ModelNotFoundError,
    RateLimitError,
    ServiceUnavailableError,
)
from .utils import RateLimiter

logger = logging.getLogger(__name__)


class AnthropicChatProvider(ChatProvider):
    """Anthropic's Claude chat completion provider."""

    # Available Claude models
    CLAUDE_MODELS = [
        "claude-3-5-sonnet-20241022",
        "claude-3-5-haiku-20241022",
        "claude-3-opus-20240229",
        "claude-3-sonnet-20240229",
        "claude-3-haiku-20240307",
        "claude-2.1",
        "claude-2.0",
        "claude-instant-1.2",
    ]

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        effective_config: Dict[str, Any] = config or {}

        api_key: Optional[str] = effective_config.get("api_key") or os.getenv(
            "ANTHROPIC_API_KEY"
        )
        if not api_key:
            logger.warning("No Anthropic API key found")

        self.client = (
            AsyncAnthropic(
                api_key=api_key,
                base_url=effective_config.get("base_url"),
            )
            if api_key
            else None
        )

        self._models = effective_config.get("models", [])

        # Initialize rate limiter - default to 50 RPM for Claude
        rpm: int = effective_config.get("rate_limit_rpm", 50)
        self.rate_limiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,  # Burst capacity = 1 minute worth
        )

    async def is_available(self) -> bool:
        """Check if Anthropic API is configured and available.

        Returns:
            True if API key is configured
        """
        return self.client is not None

    @override
    async def get_available_models(self) -> List[str]:
        """Get available Claude models.

        Returns:
            List of available model IDs
        """
        if not await self.is_available():
            return []

        # Anthropic doesn't have a models endpoint, so we return the known models
        return self.CLAUDE_MODELS.copy()

    @override
    async def chat(
        self, messages: List[Dict[str, Any]], **params: Any
    ) -> Dict[str, Any]:
        """Chat completion using Anthropic's API.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.

        Returns:
            Dict containing the chat completion response

        Raises:
            Various ProviderError subclasses based on the error type
        """
        if not self.client:
            raise AuthenticationError(
                "Anthropic API key not configured", provider="anthropic"
            )

        model: str = params.pop(
            "model", self.config.get("default_model", "claude-3-5-sonnet-20241022")
        )

        # Convert messages to Anthropic format
        system_message: Optional[str] = None
        anthropic_messages: List[Dict[str, str]] = []

        for msg in messages:
            if msg["role"] == "system":
                system_message = msg["content"]
            else:
                anthropic_messages.append(
                    {"role": msg["role"], "content": msg["content"]}
                )

        # Anthropic-specific parameters
        anthropic_params: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": params.pop("max_tokens", 4096),
        }

        if system_message:
            anthropic_params["system"] = system_message

        # Add other supported parameters
        for key in ["temperature", "top_p", "top_k"]:
            if key in params:
                anthropic_params[key] = params[key]

        try:
            # Apply rate limiting
            wait_time: float = await self.rate_limiter.acquire()
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            assert self.client is not None  # Already checked above
            response: Any = await self.client.messages.create(**anthropic_params)

            # Extract text content from response
            content: str = ""
            if response.content:
                for block in response.content:
                    if hasattr(block, "text"):
                        content += block.text

            return {
                "content": content,
                "role": "assistant",
                "model": response.model,
                "usage": {
                    "prompt_tokens": response.usage.input_tokens,
                    "completion_tokens": response.usage.output_tokens,
                    "total_tokens": response.usage.input_tokens
                    + response.usage.output_tokens,
                },
            }

        except AnthropicRateLimitError as e:
            retry_after: int = 30  # Default retry after
            if hasattr(e, "response") and hasattr(e.response, "headers"):
                retry_after = int(e.response.headers.get("retry-after", 30))
            raise RateLimitError(
                f"Anthropic rate limit exceeded: {str(e)}",
                provider="anthropic",
                retry_after=retry_after,
            ) from e

        except APIError as e:
            if "invalid_request" in str(e):
                if "context_length" in str(e) or "max_tokens" in str(e):
                    raise ContextLengthExceededError(
                        str(e),
                        provider="anthropic",
                        max_tokens=200000,  # Claude's context window
                    ) from e
                raise InvalidRequestError(str(e), provider="anthropic") from e

            if "model_not_found" in str(e) or "does not exist" in str(e):
                raise ModelNotFoundError(
                    str(e), provider="anthropic", model=model
                ) from e

            raise ServiceUnavailableError(str(e), provider="anthropic") from e

        except AnthropicError as e:
            if "authentication" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="anthropic") from e
            raise ServiceUnavailableError(str(e), provider="anthropic") from e

        except Exception as e:
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}", provider="anthropic"
            ) from e

    @override
    async def stream_chat(
        self, messages: List[Dict[str, Any]], **params: Any
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion using Anthropic's API.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.

        Yields:
            str: Chunks of the chat completion response
        """
        if not self.client:
            raise AuthenticationError(
                "Anthropic API key not configured", provider="anthropic"
            )

        model: str = params.pop(
            "model", self.config.get("default_model", "claude-3-5-sonnet-20241022")
        )

        # Convert messages to Anthropic format
        system_message: Optional[str] = None
        anthropic_messages: List[Dict[str, str]] = []

        for msg in messages:
            if msg["role"] == "system":
                system_message = msg["content"]
            else:
                anthropic_messages.append(
                    {"role": msg["role"], "content": msg["content"]}
                )

        # Anthropic-specific parameters
        anthropic_params: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": params.pop("max_tokens", 4096),
        }

        if system_message:
            anthropic_params["system"] = system_message

        # Add other supported parameters
        for key in ["temperature", "top_p", "top_k"]:
            if key in params:
                anthropic_params[key] = params[key]

        try:
            # Apply rate limiting
            wait_time: float = await self.rate_limiter.acquire()
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            assert self.client is not None  # Already checked above
            async with self.client.messages.stream(**anthropic_params) as stream:
                async for text in stream.text_stream:
                    yield text

        except AnthropicRateLimitError as e:
            retry_after = 30
            if hasattr(e, "response") and hasattr(e.response, "headers"):
                retry_after = int(e.response.headers.get("retry-after", 30))
            raise RateLimitError(
                f"Anthropic rate limit exceeded: {str(e)}",
                provider="anthropic",
                retry_after=retry_after,
            ) from e

        except Exception as e:
            if "authentication" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="anthropic") from e
            raise ServiceUnavailableError(
                f"Unexpected error in Anthropic stream: {str(e)}", provider="anthropic"
            ) from e

    @property
    @override
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        if self._models:
            return [
                m["id"] for m in self._models if "chat" in m.get("capabilities", [])
            ]
        return self.CLAUDE_MODELS
