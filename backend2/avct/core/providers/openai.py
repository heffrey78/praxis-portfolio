"""OpenAI service provider implementations."""

import asyncio
import os
from typing import Dict, List, Optional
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
        
        # Initialize rate limiter - default to 60 RPM for GPT-4
        rpm = config.get("rate_limit_rpm", 60)
        self.rate_limiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,   # Burst capacity = 1 minute worth
        )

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
        model = params.pop("model", self.config.get("default_model", "gpt-4o"))
        
        # Apply rate limiting
        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)
        
        # Apply rate limiting
        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)
        
        # Apply rate limiting
        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)
        
        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                **params
            )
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
            
        except OpenAIRateLimitError as e:
            retry_after = int(e.headers.get("retry-after", 30))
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
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}",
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
        # Apply rate limiting
        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)
            
        try:
            response = await self.client.embeddings.create(
                model=self._model,
                input=text,
                **params
            )
            return response.data[0].embedding
            
        except OpenAIRateLimitError as e:
            retry_after = int(e.headers.get("retry-after", 30))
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
