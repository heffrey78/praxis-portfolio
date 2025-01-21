"""AI client interface and implementations for different providers."""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging
import json
from openai import OpenAI, AsyncOpenAI, APIError as OpenAIAPIError
from openai import RateLimitError, APITimeoutError, APIConnectionError
import tiktoken
import ollama
import torch
import gc
from functools import wraps
import aiohttp
import asyncio
from .resilience import (
    with_retry,
    with_circuit_breaker,
    with_timeout,
    RateLimiter,
    RetryableError,
    NonRetryableError,
    CircuitBreakerError,
)

logger = logging.getLogger(__name__)

# OpenAI error mapping
OPENAI_RETRYABLE_ERRORS = (
    RateLimitError,
    APITimeoutError,
    APIConnectionError,
    aiohttp.ClientError,
    asyncio.TimeoutError,
)

# Default timeouts
DEFAULT_TIMEOUT = 30.0  # seconds

def manage_gpu_memory(func):
    """Decorator to manage GPU memory before and after function execution."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if torch.cuda.is_available():
            try:
                # Clear CUDA cache and garbage collect
                torch.cuda.empty_cache()
                gc.collect()
                
                # Log memory stats before execution
                memory_stats = {
                    'allocated': torch.cuda.memory_allocated(0) / 1024**2,
                    'cached': torch.cuda.memory_reserved(0) / 1024**2
                }
                logger.debug(f"GPU memory before execution: {memory_stats}")
                
                # Set memory limits
                torch.cuda.set_per_process_memory_fraction(0.8)
                
                result = func(*args, **kwargs)
                
                # Log memory stats after execution
                memory_stats = {
                    'allocated': torch.cuda.memory_allocated(0) / 1024**2,
                    'cached': torch.cuda.memory_reserved(0) / 1024**2
                }
                logger.debug(f"GPU memory after execution: {memory_stats}")
                
                return result
            except RuntimeError as e:
                if "CUDA out of memory" in str(e):
                    logger.warning("CUDA out of memory, attempting CPU fallback")
                    # Set environment variable for CPU fallback
                    import os
                    os.environ['CUDA_VISIBLE_DEVICES'] = ''
                    try:
                        return func(*args, **kwargs)
                    finally:
                        # Reset GPU visibility
                        del os.environ['CUDA_VISIBLE_DEVICES']
                raise
    return wrapper

class AIClient(ABC):
    """Abstract interface for AI model interactions."""
    
    def __init__(self):
        """Initialize base AI client."""
        # Rate limiter for API calls - default 10 requests per second
        self.rate_limiter = RateLimiter(
            tokens_per_second=10.0,
            bucket_size=10
        )
    
    async def _check_rate_limit(self):
        """Check rate limit before making API call."""
        await self.rate_limiter.acquire()
    
    def _handle_error(self, error: Exception) -> Exception:
        """
        Handle and classify errors.
        
        Args:
            error: The caught exception
            
        Returns:
            Classified error (RetryableError or NonRetryableError)
        """
        error_str = str(error).lower()
        
        # Network and timeout related errors
        if any(term in error_str for term in [
            'timeout', 'connection', 'network',
            'temporarily', 'retry', 'again',
            'rate limit', 'too many requests'
        ]):
            return RetryableError(str(error))
            
        # Resource and capacity errors
        if any(term in error_str for term in [
            'capacity', 'overloaded', 'busy',
            'resource', 'unavailable', 'maintenance'
        ]):
            return RetryableError(str(error))
            
        # Authentication and permission errors
        if any(term in error_str for term in [
            'unauthorized', 'authentication',
            'permission', 'access denied'
        ]):
            return NonRetryableError(str(error))
            
        # Invalid request errors
        if any(term in error_str for term in [
            'invalid', 'malformed', 'bad request',
            'not found', 'method not allowed'
        ]):
            return NonRetryableError(str(error))
            
        # Default to non-retryable for unknown errors
        return NonRetryableError(str(error))
    
    @abstractmethod
    @with_retry(max_retries=3)
    @with_circuit_breaker()
    @with_timeout(DEFAULT_TIMEOUT)
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Send a chat completion request."""
        pass
    
    @abstractmethod
    @with_retry(max_retries=3)
    @with_circuit_breaker()
    @with_timeout(DEFAULT_TIMEOUT)
    async def achat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Send an async chat completion request."""
        pass
    
    @abstractmethod
    @with_retry(max_retries=3)
    @with_circuit_breaker()
    @with_timeout(DEFAULT_TIMEOUT)
    def complete(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Send a completion request."""
        pass
    
    @abstractmethod
    @with_retry(max_retries=3)
    @with_circuit_breaker()
    @with_timeout(DEFAULT_TIMEOUT)
    def get_models(self) -> List[Dict[str, str]]:
        """Get available models."""
        pass

class OpenAIClient(AIClient):
    """OpenAI implementation of AIClient."""
    
    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        """Initialize OpenAI client."""
        super().__init__()  # Initialize parent class (including rate limiter)
        self.model = model
        self.client = OpenAI(api_key=api_key)
        self.async_client = AsyncOpenAI(api_key=api_key)
        self.encoding = tiktoken.encoding_for_model(model)
        
        # Configure rate limiter for OpenAI's rate limits
        self.rate_limiter = RateLimiter(
            tokens_per_second=0.5,  # 30 requests per minute
            bucket_size=5
        )
    
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Send a chat completion request to OpenAI."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                **kwargs
            )
            usage = None
            if hasattr(response, 'usage'):
                usage = {
                    'prompt_tokens': response.usage.prompt_tokens,
                    'completion_tokens': response.usage.completion_tokens,
                    'total_tokens': response.usage.total_tokens
                }
            return {
                "content": response.choices[0].message.content,
                "model": self.model,
                "usage": usage
            }
        except OpenAIAPIError as e:
            logger.error(f"OpenAI chat failed: {str(e)}")
            raise self._handle_error(e)
        except Exception as e:
            logger.error(f"Unexpected error in OpenAI chat: {str(e)}")
            raise NonRetryableError(f"Unexpected error: {str(e)}")
    
    async def achat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Send an async chat completion request to OpenAI."""
        try:
            # Check rate limit before making request
            await self._check_rate_limit()
            
            response = await self.async_client.chat.completions.create(
                model=self.model,
                messages=messages,
                **kwargs
            )
            usage = None
            if hasattr(response, 'usage'):
                usage = {
                    'prompt_tokens': response.usage.prompt_tokens,
                    'completion_tokens': response.usage.completion_tokens,
                    'total_tokens': response.usage.total_tokens
                }
            return {
                "content": response.choices[0].message.content,
                "model": self.model,
                "usage": usage
            }
        except OpenAIAPIError as e:
            logger.error(f"OpenAI async chat failed: {str(e)}")
            raise self._handle_error(e)
        except asyncio.TimeoutError as e:
            logger.error(f"OpenAI async chat timed out: {str(e)}")
            raise RetryableError(f"Request timed out: {str(e)}")
        except Exception as e:
            logger.error(f"Unexpected error in OpenAI async chat: {str(e)}")
            raise NonRetryableError(f"Unexpected error: {str(e)}")
    
    def complete(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Send a completion request to OpenAI."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                **kwargs
            )
            usage = None
            if hasattr(response, 'usage'):
                usage = {
                    'prompt_tokens': response.usage.prompt_tokens,
                    'completion_tokens': response.usage.completion_tokens,
                    'total_tokens': response.usage.total_tokens
                }
            return {
                "content": response.choices[0].message.content,
                "model": self.model,
                "usage": usage
            }
        except OpenAIAPIError as e:
            logger.error(f"OpenAI completion failed: {str(e)}")
            raise self._handle_error(e)
        except Exception as e:
            logger.error(f"Unexpected error in OpenAI completion: {str(e)}")
            raise NonRetryableError(f"Unexpected error: {str(e)}")
    
    def get_models(self) -> List[Dict[str, str]]:
        """Get available OpenAI models."""
        try:
            # Only return the models we want to expose
            allowed_models = [
                {"id": "gpt-4o-mini", "name": "GPT-4o-mini"},
                {"id": "gpt-4o", "name": "GPT-4o"},
            ]
            return allowed_models
        except OpenAIAPIError as e:
            logger.error(f"Failed to get OpenAI models: {str(e)}")
            raise self._handle_error(e)
        except Exception as e:
            logger.error(f"Unexpected error getting OpenAI models: {str(e)}")
            raise NonRetryableError(f"Unexpected error: {str(e)}")

class OllamaClient(AIClient):
    """Ollama implementation of AIClient."""
    
    # Supported Ollama parameters for chat and generate
    SUPPORTED_PARAMS = {
        'stream', 'raw', 'format', 'options', 'keep_alive', 'system'
    }
    
    def __init__(self, model: str = "llama3.1"):
        """Initialize Ollama client."""
        super().__init__()
        self.model = model
        
        # Configure rate limiter for Ollama's local API
        # More permissive than OpenAI since it's local
        self.rate_limiter = RateLimiter(
            tokens_per_second=5.0,  # 5 requests per second
            bucket_size=10
        )
        
        # Verify Ollama is running and model is available
        try:
            model_show = ollama.show(model)
            logger.info(f"Model info: {model_show}")
        except Exception as e:
            logger.error(f"Failed to initialize Ollama model {model}: {str(e)}")
            raise self._handle_error(e)
    
    def _filter_kwargs(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """Filter out unsupported parameters."""
        return {k: v for k, v in kwargs.items() if k in self.SUPPORTED_PARAMS}
    
    @manage_gpu_memory
    def chat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Send a chat completion request to Ollama."""
        try:
            # Filter out unsupported parameters
            filtered_kwargs = self._filter_kwargs(kwargs)
            logger.debug(f"Filtered Ollama chat kwargs: {filtered_kwargs}")
            
            response = ollama.chat(
                model=self.model,
                messages=messages,
                **filtered_kwargs
            )
            
            return {
                "content": response['message']['content'],
                "model": self.model
            }
            
        except RuntimeError as e:
            if "CUDA out of memory" in str(e):
                logger.error(f"CUDA out of memory error: {str(e)}")
                raise NonRetryableError(str(e))
            logger.error(f"Ollama runtime error: {str(e)}")
            raise RetryableError(str(e))
        except Exception as e:
            logger.error(f"Ollama chat failed: {str(e)}")
            raise self._handle_error(e)
    
    async def achat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        """Send an async chat completion request to Ollama."""
        try:
            # Check rate limit before making request
            await self._check_rate_limit()
            
            # Filter out unsupported parameters
            filtered_kwargs = self._filter_kwargs(kwargs)
            logger.debug(f"Filtered Ollama async chat kwargs: {filtered_kwargs}")
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    'http://localhost:11434/api/chat',
                    json={
                        "model": self.model,
                        "messages": messages,
                        **filtered_kwargs
                    }
                ) as resp:
                    if resp.status >= 500:
                        error_text = await resp.text()
                        logger.error(f"Ollama server error: {error_text}")
                        raise RetryableError(f"Server error: {error_text}")
                    elif resp.status >= 400:
                        error_text = await resp.text()
                        logger.error(f"Ollama client error: {error_text}")
                        raise NonRetryableError(f"Client error: {error_text}")
                    
                    response = await resp.json()
            
            return {
                "content": response['message']['content'],
                "model": self.model
            }
            
        except aiohttp.ClientError as e:
            logger.error(f"Ollama connection error: {str(e)}")
            raise RetryableError(str(e))
        except asyncio.TimeoutError as e:
            logger.error(f"Ollama request timed out: {str(e)}")
            raise RetryableError(str(e))
        except (RetryableError, NonRetryableError):
            raise
        except Exception as e:
            logger.error(f"Unexpected error in Ollama async chat: {str(e)}")
            raise self._handle_error(e)
    
    @manage_gpu_memory
    def complete(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """Send a completion request to Ollama."""
        try:
            # Filter out unsupported parameters
            filtered_kwargs = self._filter_kwargs(kwargs)
            logger.debug(f"Filtered Ollama generate kwargs: {filtered_kwargs}")
            
            response = ollama.generate(
                model=self.model,
                prompt=prompt,
                **filtered_kwargs
            )
            
            return {
                "content": response['response'],
                "model": self.model,
                "usage": response.get('usage', None)
            }
            
        except RuntimeError as e:
            if "CUDA out of memory" in str(e):
                logger.error(f"CUDA out of memory error: {str(e)}")
                raise NonRetryableError(str(e))
            logger.error(f"Ollama runtime error: {str(e)}")
            raise RetryableError(str(e))
        except Exception as e:
            logger.error(f"Ollama completion failed: {str(e)}")
            raise self._handle_error(e)
    
    def get_models(self) -> List[Dict[str, str]]:
        """Get available Ollama models using /api/tags endpoint."""
        try:
            models = ollama.list()
            if not models or 'models' not in models:
                logger.error("No models found in Ollama response")
                raise RetryableError("No models found in response")
                
            return [{"id": model['name'], "name": model['name']} 
                   for model in models['models']]
                   
        except RuntimeError as e:
            logger.error(f"Ollama runtime error getting models: {str(e)}")
            raise RetryableError(str(e))
        except Exception as e:
            logger.error(f"Failed to get Ollama models: {str(e)}")
            raise self._handle_error(e)
