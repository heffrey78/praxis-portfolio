"""OpenAI service provider implementations."""

import asyncio
import logging
import os
from typing import (
    Any,
    AsyncGenerator,
    Coroutine,
    Dict,
    List,
    Optional,
    Set,
    Union,
    cast,
)

from openai import (
    APIError,
    AsyncOpenAI,
    AsyncStream,
    OpenAIError,
)
from openai import (
    RateLimitError as OpenAIRateLimitError,
)
from openai.types import CreateEmbeddingResponse
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionChunk,
    ChatCompletionMessageParam,
)
from typing_extensions import override

from .base import ChatProvider, EmbeddingService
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


class OpenAIChatProvider(ChatProvider):
    """OpenAI's chat completion provider."""

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        effective_config: Dict[str, Any] = config or {}
        self.client: AsyncOpenAI = AsyncOpenAI(
            api_key=effective_config.get("api_key") or os.getenv("OPENAI_API_KEY"),
            base_url=effective_config.get("base_url"),
        )
        self._models: List[Any] = effective_config.get("models", [])
        self._cached_models: Optional[List[str]] = None
        self._models_cache_time: Optional[float] = None
        self._cache_duration: int = 3600  # Cache for 1 hour

        # Initialize rate limiter - default to 60 RPM for GPT-4
        rpm: int = effective_config.get("rate_limit_rpm", 60)
        self.rate_limiter: RateLimiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,  # Burst capacity = 1 minute worth
        )

        # Create event for shutdown coordination
        self._shutdown: asyncio.Event = asyncio.Event()
        self._tasks: Set[
            asyncio.Task[Union[ChatCompletion, AsyncStream[ChatCompletionChunk]]]
        ] = set()

    @override
    async def get_available_models(self) -> List[str]:
        """Dynamically query available models from OpenAI API.

        Returns:
            List of available model IDs
        """
        import time

        # Check cache
        if (
            self._cached_models is not None
            and self._models_cache_time is not None
            and time.time() - self._models_cache_time < self._cache_duration
        ):
            return self._cached_models

        try:
            # Query OpenAI for available models
            models_response = await self.client.models.list()

            # Filter for GPT models (chat models)
            gpt_models: List[str] = []
            for model in models_response.data:
                model_id = model.id
                # Include GPT models and o1 models
                if any(prefix in model_id for prefix in ["gpt-", "o1-", "chatgpt-"]):
                    gpt_models.append(model_id)

            # Sort models for consistent ordering
            gpt_models.sort()

            # Update cache
            self._cached_models = gpt_models
            self._models_cache_time = time.time()

            logger.info(f"Found {len(gpt_models)} OpenAI chat models")
            return gpt_models

        except Exception as e:
            logger.error(f"Failed to fetch OpenAI models: {str(e)}")
            # Fall back to default models if API call fails
            return self.supported_models

    def _get_loop(self) -> asyncio.AbstractEventLoop:
        """Get the current event loop or create a new one."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop

    async def _cleanup(self) -> None:
        """Clean up resources before shutdown."""
        if self._shutdown.is_set():
            return

        self._shutdown.set()

        # Cancel all pending tasks
        for task in self._tasks:
            if not task.done():
                task.cancel()

        # Wait for tasks to complete
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

        # Close the client
        await self.client.close()

        # Clear tasks set
        self._tasks.clear()

    def __del__(self) -> None:
        """Ensure cleanup runs on deletion."""
        if hasattr(self, "_shutdown") and not self._shutdown.is_set():
            try:
                loop = self._get_loop()
                if loop.is_running():
                    loop.create_task(self._cleanup())
                elif not loop.is_closed():
                    # Only try to run cleanup if the loop is not closed
                    loop.run_until_complete(self._cleanup())
                else:
                    # Loop is closed, mark as shutdown to prevent further operations
                    self._shutdown.set()
            except RuntimeError as e:
                # Event loop is closed or other runtime errors during shutdown
                if "Event loop is closed" in str(e):
                    # Expected during interpreter shutdown, don't log as error
                    logger.debug("Event loop already closed during cleanup")
                else:
                    logger.error(f"Runtime error during cleanup: {str(e)}")
            except Exception as e:
                logger.error(f"Error during cleanup: {str(e)}")

    @override
    async def chat(
        self, messages: List[Dict[str, Any]], **params: Any
    ) -> Dict[str, Any]:
        """Chat completion using OpenAI's API.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.

        Returns:
            Dict containing the chat completion response

        Raises:
            Various ProviderError subclasses based on the error type
        """
        if self._shutdown.is_set():
            raise ServiceUnavailableError("Provider is shutting down")

        model: str = params.pop("model", self.config.get("default_model", "gpt-4o"))

        try:
            # Apply rate limiting with shield to prevent cancellation during sleep
            wait_time: float = await asyncio.shield(self.rate_limiter.acquire())
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            # Create and track the API call task
            # Cast messages to the expected type
            typed_messages = cast(List[ChatCompletionMessageParam], messages)
            # Cast the coroutine to the expected type due to OpenAI SDK typing limitations
            coro = cast(
                Coroutine[Any, Any, ChatCompletion],
                self.client.chat.completions.create(
                    model=model, messages=typed_messages, **params
                ),
            )
            task: asyncio.Task[ChatCompletion] = asyncio.create_task(coro)
            self._tasks.add(task)

            try:
                response: ChatCompletion = await task
            finally:
                self._tasks.remove(task)

            result: Dict[str, Any] = {
                "content": response.choices[0].message.content,
                "role": response.choices[0].message.role,
                "model": response.model,
            }

            if response.usage:
                result["usage"] = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens,
                }

            return result

        except asyncio.CancelledError:
            logger.warning("OpenAI chat request cancelled")
            raise

        except OpenAIRateLimitError as e:
            # Safely access headers
            headers = getattr(e, "headers", {})
            retry_after = int(headers.get("retry-after", 30))
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {str(e)}",
                provider="openai",
                retry_after=retry_after,
            ) from e

        except APIError as e:
            if "invalid_request_error" in str(e):
                if "context_length_exceeded" in str(e):
                    raise ContextLengthExceededError(
                        str(e),
                        provider="openai",
                        max_tokens=4096,  # Update based on model
                    ) from e
                raise InvalidRequestError(str(e), provider="openai") from e

            if "model_not_found" in str(e):
                raise ModelNotFoundError(str(e), provider="openai", model=model) from e

            raise ServiceUnavailableError(str(e), provider="openai") from e

        except OpenAIError as e:
            if "auth" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="openai") from e
            raise ServiceUnavailableError(str(e), provider="openai") from e

        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                raise
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}", provider="openai"
            ) from e

    @override
    async def stream_chat(
        self, messages: List[Dict[str, Any]], **params: Any
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion using OpenAI's API.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.

        Yields:
            str: Chunks of the chat completion response

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        if self._shutdown.is_set():
            raise ServiceUnavailableError("Provider is shutting down")

        # TODO: Implement actual streaming logic for OpenAI
        # For now, raise NotImplementedError or adapt the non-streaming version if possible
        # Example: self.client.chat.completions.create(..., stream=True)

        # Placeholder: you'll need to iterate over the async stream from OpenAI
        # and yield chunks.
        # This is a simplified conceptual placeholder.
        # if False: # pragma: no cover
        #     yield ""
        # raise NotImplementedError("OpenAI streaming chat not yet implemented.")

        model: str = params.pop("model", self.config.get("default_model", "gpt-4o"))
        params["stream"] = True

        try:
            # Apply rate limiting
            wait_time: float = await asyncio.shield(self.rate_limiter.acquire())
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            # Cast messages to the expected type
            typed_messages = cast(List[ChatCompletionMessageParam], messages)
            # Cast the coroutine to the expected type due to OpenAI SDK typing limitations
            coro = cast(
                Coroutine[Any, Any, AsyncStream[ChatCompletionChunk]],
                self.client.chat.completions.create(
                    model=model, messages=typed_messages, **params
                ),
            )
            task: asyncio.Task[AsyncStream[ChatCompletionChunk]] = asyncio.create_task(
                coro
            )
            self._tasks.add(task)

            try:
                stream: AsyncStream[ChatCompletionChunk] = await task
                async for chunk in stream:
                    content = chunk.choices[0].delta.content
                    if content:
                        yield content
            finally:
                self._tasks.remove(task)

        except asyncio.CancelledError:
            logger.warning("OpenAI streaming chat request cancelled")
            raise
        except OpenAIRateLimitError as e:
            headers = getattr(e, "headers", {})
            retry_after = int(headers.get("retry-after", 30))
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {str(e)}",
                provider="openai",
                retry_after=retry_after,
            ) from e
        except APIError as e:
            if "invalid_request_error" in str(e):
                if "context_length_exceeded" in str(e):
                    raise ContextLengthExceededError(
                        str(e),
                        provider="openai",
                        max_tokens=params.get(
                            "max_tokens", 4096
                        ),  # Or get from model context
                    ) from e
                raise InvalidRequestError(str(e), provider="openai") from e
            if "model_not_found" in str(e):
                raise ModelNotFoundError(str(e), provider="openai", model=model) from e
            raise ServiceUnavailableError(str(e), provider="openai") from e
        except OpenAIError as e:
            if "auth" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="openai") from e
            raise ServiceUnavailableError(str(e), provider="openai") from e
        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                raise  # Re-raise cancellation to be handled by caller
            logger.exception(f"Unexpected error during OpenAI stream: {str(e)}")
            raise ServiceUnavailableError(
                f"Unexpected error in OpenAI stream: {str(e)}", provider="openai"
            ) from e

    @property
    @override
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        if self._models:
            return [
                m["id"] for m in self._models if "chat" in m.get("capabilities", [])
            ]
        return ["gpt-4o", "gpt-3.5-turbo"]


class OpenAIEmbeddingService(EmbeddingService):
    """OpenAI's text embedding service."""

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        effective_config: Dict[str, Any] = config or {}
        self.client: AsyncOpenAI = AsyncOpenAI(
            api_key=effective_config.get("api_key") or os.getenv("OPENAI_API_KEY"),
            base_url=effective_config.get("base_url"),
        )
        self._model: str = effective_config.get(
            "embedding_model", "text-embedding-3-small"
        )

        # Initialize rate limiter - default to 200 RPM for embeddings
        rpm: int = effective_config.get("rate_limit_rpm", 200)
        self.rate_limiter: RateLimiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,  # Burst capacity = 1 minute worth
        )

        # Create event for shutdown coordination
        self._shutdown: asyncio.Event = asyncio.Event()
        self._tasks: Set[asyncio.Task[CreateEmbeddingResponse]] = set()

    def _get_loop(self) -> asyncio.AbstractEventLoop:
        """Get the current event loop or create a new one."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop

    async def _cleanup(self) -> None:
        """Clean up resources before shutdown."""
        if self._shutdown.is_set():
            return

        self._shutdown.set()

        # Cancel all pending tasks
        for task in self._tasks:
            if not task.done():
                task.cancel()

        # Wait for tasks to complete
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

        # Close the client
        await self.client.close()

        # Clear tasks set
        self._tasks.clear()

    def __del__(self) -> None:
        """Ensure cleanup runs on deletion."""
        if hasattr(self, "_shutdown") and not self._shutdown.is_set():
            try:
                loop = self._get_loop()
                if loop.is_running():
                    loop.create_task(self._cleanup())
                elif not loop.is_closed():
                    # Only try to run cleanup if the loop is not closed
                    loop.run_until_complete(self._cleanup())
                else:
                    # Loop is closed, mark as shutdown to prevent further operations
                    self._shutdown.set()
            except RuntimeError as e:
                # Event loop is closed or other runtime errors during shutdown
                if "Event loop is closed" in str(e):
                    # Expected during interpreter shutdown, don't log as error
                    logger.debug("Event loop already closed during cleanup")
                else:
                    logger.error(f"Runtime error during cleanup: {str(e)}")
            except Exception as e:
                logger.error(f"Error during cleanup: {str(e)}")

    @override
    async def embed(self, text: str, **params: Any) -> List[float]:
        """Generate embeddings using OpenAI's API.

        Args:
            text: Input text to embed
            **params: Additional parameters

        Returns:
            List of embedding values

        Raises:
            Various ProviderError subclasses based on the error type
        """
        if self._shutdown.is_set():
            raise ServiceUnavailableError("Provider is shutting down")

        try:
            # Apply rate limiting with shield to prevent cancellation during sleep
            wait_time: float = await asyncio.shield(self.rate_limiter.acquire())
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            # Create and track the API call task
            # Cast the coroutine to the expected type due to OpenAI SDK typing limitations
            coro = cast(
                Coroutine[Any, Any, CreateEmbeddingResponse],
                self.client.embeddings.create(model=self._model, input=text, **params),
            )
            task: asyncio.Task[CreateEmbeddingResponse] = asyncio.create_task(coro)
            self._tasks.add(task)

            try:
                response: CreateEmbeddingResponse = await task
            finally:
                self._tasks.remove(task)

            return response.data[0].embedding

        except asyncio.CancelledError:
            logger.warning("OpenAI embedding request cancelled")
            raise

        except OpenAIRateLimitError as e:
            # Safely access headers
            headers = getattr(e, "headers", {})
            retry_after = int(headers.get("retry-after", 30))
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {str(e)}",
                provider="openai",
                retry_after=retry_after,
            ) from e

        except APIError as e:
            if "invalid_request_error" in str(e):
                raise InvalidRequestError(str(e), provider="openai") from e

            if "model_not_found" in str(e):
                raise ModelNotFoundError(
                    str(e), provider="openai", model=self._model
                ) from e

            raise ServiceUnavailableError(str(e), provider="openai") from e

        except OpenAIError as e:
            if "auth" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="openai") from e
            raise ServiceUnavailableError(str(e), provider="openai") from e

        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                raise
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}", provider="openai"
            ) from e

    @property
    @override
    def dimensions(self) -> int:
        """Dimensionality of the embeddings."""
        # Map of model to dimensions
        dims = {
            "text-embedding-3-small": 1536,
            "text-embedding-3-large": 3072,
            "text-embedding-ada-002": 1536,
        }
        return dims.get(self._model, 1536)  # Default to 1536 if model unknown
