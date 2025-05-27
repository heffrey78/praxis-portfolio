"""Ollama service provider implementation."""

import asyncio
from typing import Dict, List, Optional, AsyncGenerator
import aiohttp
from aiohttp import ClientError, ClientResponseError
import json
import time

from .base import ChatProvider
from .errors import (
    AuthenticationError,
    RateLimitError,
    ServiceUnavailableError,
    InvalidRequestError,
    ModelNotFoundError
)
from .utils import with_retries, RateLimiter


class OllamaChatProvider(ChatProvider):
    """Ollama's local chat completion provider."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        config = config or {}
        self.base_url = config.get("base_url", "http://localhost:11434")
        self._models = config.get("models", [])
        self._cached_models: Optional[List[str]] = None
        self._models_cache_time: Optional[float] = None
        self._cache_duration = 300  # Cache for 5 minutes (local service)
        
        # Initialize rate limiter - default to 60 RPM
        rpm = config.get("rate_limit_rpm", 60)
        self.rate_limiter = RateLimiter(
            rate=rpm / 60,  # Convert RPM to RPS
            capacity=rpm,   # Burst capacity = 1 minute worth
        )
        
    async def get_available_models(self) -> List[str]:
        """Dynamically query available models from Ollama API.
        
        Returns:
            List of available model IDs
        """
        # Check cache
        if (self._cached_models is not None and 
            self._models_cache_time is not None and 
            time.time() - self._models_cache_time < self._cache_duration):
            return self._cached_models
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/api/tags") as response:
                    if response.status == 200:
                        data = await response.json()
                        models = []
                        
                        # Extract model names from the response
                        if "models" in data:
                            for model in data["models"]:
                                if isinstance(model, dict) and "name" in model:
                                    models.append(model["name"])
                                elif isinstance(model, str):
                                    models.append(model)
                        
                        # Sort models for consistent ordering
                        models.sort()
                        
                        # Update cache
                        self._cached_models = models
                        self._models_cache_time = time.time()
                        
                        return models
                    else:
                        # Ollama might not be running
                        return []
                        
        except (ClientError, asyncio.TimeoutError):
            # Ollama service not available
            return []
        except Exception:
            # Any other error, return empty list
            return []
    
    async def is_available(self) -> bool:
        """Check if Ollama service is available.
        
        Returns:
            True if Ollama is running and accessible
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.base_url}/api/tags",
                    timeout=aiohttp.ClientTimeout(total=2)
                ) as response:
                    return response.status == 200
        except:
            return False
        
    @with_retries()
    async def chat(self, messages: List[Dict], **params) -> Dict:
        """Chat completion using Ollama's API.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.
            
        Returns:
            Dict containing the chat completion response
            
        Raises:
            Various ProviderError subclasses based on the error type
        """
        model = params.pop("model", self.config.get("default_model", "llama2"))
        
        # Convert messages to Ollama format
        prompt = self._format_messages(messages)
        
        # Filter out OpenAI-specific parameters
        supported_params = {
            k: v for k, v in params.items() 
            if k not in ['response_format', 'function_call', 'functions', 'tools']
        }
        
        # Prepare request payload
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            **supported_params
        }
        
        # Apply rate limiting
        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/generate",
                    json=payload
                ) as response:
                    if response.status == 404:
                        raise ModelNotFoundError(
                            f"Model '{model}' not found",
                            provider="ollama",
                            model=model
                        )
                        
                    if response.status == 429:
                        retry_after = int(response.headers.get("retry-after", 30))
                        raise RateLimitError(
                            "Ollama rate limit exceeded",
                            provider="ollama",
                            retry_after=retry_after
                        )
                        
                    if response.status != 200:
                        error_text = await response.text()
                        if "invalid request" in error_text.lower():
                            raise InvalidRequestError(error_text, provider="ollama")
                        raise ServiceUnavailableError(
                            f"Ollama API error ({response.status}): {error_text}",
                            provider="ollama"
                        )
                    
                    result = await response.json()
                    
                    return {
                        "content": result["response"],
                        "role": "assistant",
                        "model": model,
                        "usage": {
                            "total_tokens": result.get("eval_count", 0)
                        }
                    }
                    
        except ClientResponseError as e:
            if e.status == 404:
                raise ModelNotFoundError(
                    f"Model '{model}' not found",
                    provider="ollama",
                    model=model
                )
            raise ServiceUnavailableError(str(e), provider="ollama") from e
            
        except ClientError as e:
            raise ServiceUnavailableError(
                f"Ollama API request failed: {str(e)}",
                provider="ollama"
            ) from e
            
        except Exception as e:
            raise ServiceUnavailableError(
                f"Unexpected error: {str(e)}",
                provider="ollama"
            ) from e

    async def stream_chat(self, messages: List[Dict], **params) -> AsyncGenerator[str, None]:
        """Streaming chat completion using Ollama's API.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.

        Yields:
            str: Chunks of the chat completion response

        Raises:
            NotImplementedError: This method is not yet implemented.
        """
        model = params.pop("model", self.config.get("default_model", "llama2"))
        prompt = self._format_messages(messages)
        supported_params = {
            k: v for k, v in params.items()
            if k not in ['response_format', 'function_call', 'functions', 'tools']
        }
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,  # Enable streaming
            **supported_params
        }

        wait_time = await self.rate_limiter.acquire()
        if wait_time > 0:
            await asyncio.sleep(wait_time)

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/generate",
                    json=payload
                ) as response:
                    if response.status == 404:
                        raise ModelNotFoundError(
                            f"Model '{model}' not found", provider="ollama", model=model
                        )
                    if response.status == 429:
                        retry_after = int(response.headers.get("retry-after", 30))
                        raise RateLimitError(
                            "Ollama rate limit exceeded", provider="ollama", retry_after=retry_after
                        )
                    if response.status != 200:
                        error_text = await response.text()
                        if "invalid request" in error_text.lower():
                            raise InvalidRequestError(error_text, provider="ollama")
                        raise ServiceUnavailableError(
                            f"Ollama API error ({response.status}): {error_text}", provider="ollama"
                        )

                    # Process streaming response
                    async for line in response.content:
                        if line:
                            # Ollama streaming typically sends JSON objects per line
                            try:
                                chunk_data = json.loads(line.decode('utf-8'))
                                if "response" in chunk_data and chunk_data.get("done") is not True:
                                    yield chunk_data["response"]
                                # if chunk_data.get("done"): # Optionally handle the final message
                                #     break
                            except json.JSONDecodeError:
                                # Handle cases where a line might not be valid JSON (e.g. errors, unexpected format)
                                # Depending on Ollama's behavior, might log or raise an error
                                pass # Or log warning

        except ClientResponseError as e:
            if e.status == 404:
                raise ModelNotFoundError(
                    f"Model '{model}' not found", provider="ollama", model=model
                )
            raise ServiceUnavailableError(str(e), provider="ollama") from e
        except ClientError as e:
            raise ServiceUnavailableError(
                f"Ollama API request failed: {str(e)}", provider="ollama"
            ) from e
        except Exception as e:
            if isinstance(e, asyncio.CancelledError):
                 raise
            # logger.exception(f"Unexpected error during Ollama stream: {str(e)}") # Add logger if available
            raise ServiceUnavailableError(
                f"Unexpected error in Ollama stream: {str(e)}", provider="ollama"
            ) from e

    def _format_messages(self, messages: List[Dict]) -> str:
        """Format chat messages for Ollama API.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Formatted prompt string
        """
        formatted = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            
            if role == "system":
                formatted.append(f"[INST]<<SYS>>{content}<</SYS>>[/INST]")
            elif role == "user":
                formatted.append(f"[INST]{content}[/INST]")
            elif role == "assistant":
                formatted.append(content)
                
        return "\n".join(formatted)

    @property
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        if self._models:
            return [m["id"] for m in self._models if "chat" in m.get("capabilities", [])]
        return ["llama2", "mistral", "codellama", "mixtral"]
