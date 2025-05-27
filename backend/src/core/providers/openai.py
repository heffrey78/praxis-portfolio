"""OpenAI service provider implementations."""

import asyncio
import os
import logging
from typing import Dict, List, Optional, Set, Any, AsyncGenerator
from openai import AsyncOpenAI, OpenAIError, APIError, RateLimitError as OpenAIRateLimitError

from .base import ChatProvider, EmbeddingService
from .errors import (
    AuthenticationError,
    RateLimitError,
    ServiceUnavailableError,
    InvalidRequestError,
    ModelNotFoundError,
    ContextLengthExceededError
)
from .utils import with_retries, RateLimiter

logger = logging.getLogger(__name__)

class OpenAIChatProvider(ChatProvider):
    """OpenAI's chat completion provider."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        config = config or {}
        self.client = AsyncOpenAI(
            api_key=config.get("api_key") or os.getenv("OPENAI_API_KEY"),
            base_url=config.get("base_url"),
        )
        self._models = config.get("models", [])
        self._cached_models: Optional[List[str]] = None
        self._models_cache_time: Optional[float] = None
        self._cache_duration = 3600  # Cache for 1 hour
        
        # Initialize rate limiter - default to 60 RPM for GPT-4
        rpm = config.get("rate_limit_rpm", 60)
        self.rate_limiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,   # Burst capacity = 1 minute worth
        )
        
        # Create event for shutdown coordination
        self._shutdown = asyncio.Event()
        self._tasks: Set[asyncio.Task] = set()

    async def get_available_models(self) -> List[str]:
        """Dynamically query available models from OpenAI API.
        
        Returns:
            List of available model IDs
        """
        import time
        
        # Check cache
        if (self._cached_models is not None and 
            self._models_cache_time is not None and 
            time.time() - self._models_cache_time < self._cache_duration):
            return self._cached_models
        
        try:
            # Query OpenAI for available models
            models_response = await self.client.models.list()
            
            # Filter for GPT models (chat models)
            gpt_models = []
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

    def __del__(self):
        """Ensure cleanup runs on deletion."""
        if hasattr(self, "_shutdown") and not self._shutdown.is_set():
            try:
                loop = self._get_loop()
                if loop.is_running():
                    loop.create_task(self._cleanup())
                else:
                    # Create new event loop for cleanup
                    cleanup_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(cleanup_loop)
                    try:
                        cleanup_loop.run_until_complete(self._cleanup())
                    finally:
                        cleanup_loop.close()
            except Exception as e:
                logger.error(f"Error during cleanup: {str(e)}")

    @with_retries()
    async def chat(self, messages: List[Dict], **params) -> Dict:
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
            
        model = params.pop("model", self.config.get("default_model", "gpt-4o"))
        
        try:
            # Apply rate limiting with shield to prevent cancellation during sleep
            wait_time = await asyncio.shield(self.rate_limiter.acquire())
            if wait_time > 0:
                await asyncio.sleep(wait_time)
            
            # Create and track the API call task
            task = asyncio.create_task(
                self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    **params
                )
            )
            self._tasks.add(task)
            
            try:
                response = await task
            finally:
                self._tasks.remove(task)
                
            return {
                "content": response.choices[0].message.content,
                "role": response.choices[0].message.role,
                "model": response.model,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            }
            
        except asyncio.CancelledError:
            logger.warning("OpenAI chat request cancelled")
            raise
            
        except OpenAIRateLimitError as e:
            # Safely access headers
            headers = getattr(e, 'headers', {})
            retry_after = int(headers.get("retry-after", 30)) 
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {str(e)}",
                provider="openai",
                retry_after=retry_after
            ) from e
            
        except APIError as e:
            if "invalid_request_error" in str(e):
                if "context_length_exceeded" in str(e):
                    raise ContextLengthExceededError(
                        str(e),
                        provider="openai",
                        max_tokens=4096  # Update based on model
                    )
                raise InvalidRequestError(str(e), provider="openai")
                
            if "model_not_found" in str(e):
                raise ModelNotFoundError(
                    str(e),
                    provider="openai",
                    model=model
                )
                
            raise ServiceUnavailableError(str(e), provider="openai")
            
        except OpenAIError as e:
            if "auth" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="openai")
            raise ServiceUnavailableError(str(e), provider="openai")
            
        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                raise
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}",
                provider="openai"
            ) from e

    async def stream_chat(self, messages: List[Dict], **params) -> AsyncGenerator[str, None]:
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

        model = params.pop("model", self.config.get("default_model", "gpt-4o"))
        params["stream"] = True

        try:
            # Apply rate limiting
            wait_time = await asyncio.shield(self.rate_limiter.acquire())
            if wait_time > 0:
                await asyncio.sleep(wait_time)

            task = asyncio.create_task(
                self.client.chat.completions.create(
                    model=model,
                    messages=messages,
                    **params
                )
            )
            self._tasks.add(task)

            try:
                stream = await task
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
            headers = getattr(e, 'headers', {})
            retry_after = int(headers.get("retry-after", 30))
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {str(e)}",
                provider="openai",
                retry_after=retry_after
            ) from e
        except APIError as e:
            if "invalid_request_error" in str(e):
                if "context_length_exceeded" in str(e):
                    raise ContextLengthExceededError(
                        str(e),
                        provider="openai",
                        max_tokens=params.get("max_tokens", 4096) # Or get from model context
                    )
                raise InvalidRequestError(str(e), provider="openai")
            if "model_not_found" in str(e):
                raise ModelNotFoundError(
                    str(e),
                    provider="openai",
                    model=model
                )
            raise ServiceUnavailableError(str(e), provider="openai")
        except OpenAIError as e:
            if "auth" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="openai")
            raise ServiceUnavailableError(str(e), provider="openai")
        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                raise # Re-raise cancellation to be handled by caller
            logger.exception(f"Unexpected error during OpenAI stream: {str(e)}")
            raise ServiceUnavailableError(
                f"Unexpected error in OpenAI stream: {str(e)}",
                provider="openai"
            ) from e

    @property
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        if self._models:
            return [m["id"] for m in self._models if "chat" in m.get("capabilities", [])]
        return ["gpt-4o", "gpt-3.5-turbo"]


class OpenAIEmbeddingService(EmbeddingService):
    """OpenAI's text embedding service."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        config = config or {}
        self.client = AsyncOpenAI(
            api_key=config.get("api_key") or os.getenv("OPENAI_API_KEY"),
            base_url=config.get("base_url"),
        )
        self._model = config.get("embedding_model", "text-embedding-3-small")
        
        # Initialize rate limiter - default to 200 RPM for embeddings
        rpm = config.get("rate_limit_rpm", 200)
        self.rate_limiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,   # Burst capacity = 1 minute worth
        )
        
        # Create event for shutdown coordination
        self._shutdown = asyncio.Event()
        self._tasks: Set[asyncio.Task] = set()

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

    def __del__(self):
        """Ensure cleanup runs on deletion."""
        if hasattr(self, "_shutdown") and not self._shutdown.is_set():
            try:
                loop = self._get_loop()
                if loop.is_running():
                    loop.create_task(self._cleanup())
                else:
                    # Create new event loop for cleanup
                    cleanup_loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(cleanup_loop)
                    try:
                        cleanup_loop.run_until_complete(self._cleanup())
                    finally:
                        cleanup_loop.close()
            except Exception as e:
                logger.error(f"Error during cleanup: {str(e)}")

    @with_retries()
    async def embed(self, text: str, **params) -> List[float]:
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
            wait_time = await asyncio.shield(self.rate_limiter.acquire())
            if wait_time > 0:
                await asyncio.sleep(wait_time)
            
            # Create and track the API call task
            task = asyncio.create_task(
                self.client.embeddings.create(
                    model=self._model,
                    input=text,
                    **params
                )
            )
            self._tasks.add(task)
            
            try:
                response = await task
            finally:
                self._tasks.remove(task)
                
            return response.data[0].embedding
            
        except asyncio.CancelledError:
            logger.warning("OpenAI embedding request cancelled")
            raise
            
        except OpenAIRateLimitError as e:
            # Safely access headers
            headers = getattr(e, 'headers', {})
            retry_after = int(headers.get("retry-after", 30)) 
            raise RateLimitError(
                f"OpenAI rate limit exceeded: {str(e)}",
                provider="openai",
                retry_after=retry_after
            ) from e
            
        except APIError as e:
            if "invalid_request_error" in str(e):
                raise InvalidRequestError(str(e), provider="openai")
                
            if "model_not_found" in str(e):
                raise ModelNotFoundError(
                    str(e),
                    provider="openai",
                    model=self._model
                )
                
            raise ServiceUnavailableError(str(e), provider="openai")
            
        except OpenAIError as e:
            if "auth" in str(e).lower() or "api key" in str(e).lower():
                raise AuthenticationError(str(e), provider="openai")
            raise ServiceUnavailableError(str(e), provider="openai")
            
        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                raise
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}",
                provider="openai"
            ) from e

    @property
    def dimensions(self) -> int:
        """Dimensionality of the embeddings."""
        # Map of model to dimensions
        dims = {
            "text-embedding-3-small": 1536,
            "text-embedding-3-large": 3072,
            "text-embedding-ada-002": 1536
        }
        return dims.get(self._model, 1536)  # Default to 1536 if model unknown