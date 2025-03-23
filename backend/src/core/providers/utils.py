"""Utility functions and decorators for providers."""

import asyncio
import functools
import logging
import time
from typing import Type, Callable, TypeVar, ParamSpec, Awaitable, Optional, Protocol, runtime_checkable
import random
from datetime import timedelta

from .errors import (
    ProviderError,
    RateLimitError,
    ServiceUnavailableError,
    AuthenticationError,
    QuotaExceededError
)

logger = logging.getLogger(__name__)

P = ParamSpec("P")
T = TypeVar("T")

@runtime_checkable
class TimeProvider(Protocol):
    def now(self) -> float: ...

class DefaultTimeProvider:
    def now(self) -> float:
        return time.monotonic()

def with_retries(
    base_delay: float = 2.0,
    max_retries: int = 5, 
    jitter: float = 0.2,
    max_delay: float = 60.0,
    retryable_errors: Optional[tuple[Type[Exception], ...]] = None
) -> Callable[[Callable[P, Awaitable[T]]], Callable[P, Awaitable[T]]]:
    """Decorator for retrying async functions with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay between retries in seconds
        max_delay: Maximum delay between retries in seconds
        retryable_errors: Tuple of exception types that should trigger a retry
        
    Returns:
        Decorated function with retry logic
    """
    if retryable_errors is None:
        retryable_errors = (
            ServiceUnavailableError,
            RateLimitError,
            ConnectionError,
            TimeoutError
        )

    def decorator(
        func: Callable[P, Awaitable[T]]
    ) -> Callable[P, Awaitable[T]]:
        @functools.wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    # Shield the function call to prevent cancellation during critical operations
                    return await asyncio.shield(func(*args, **kwargs))
                    
                except asyncio.CancelledError:
                    logger.warning(f"Operation cancelled in {func.__name__}")
                    raise
                    
                except retryable_errors as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        logger.error(
                            f"Max retries ({max_retries}) exceeded for {func.__name__}"
                        )
                        raise
                        
                    # Check if we should retry based on error type
                    if isinstance(e, (AuthenticationError, QuotaExceededError)):
                        logger.error(f"Non-retryable error: {str(e)}")
                        raise
                        
                    # Calculate delay with jitter
                    delay = min(
                        base_delay * (2 ** attempt) + random.uniform(0, jitter * base_delay),
                        max_delay
                    )
                    
                    # Use retry_after if provided by rate limit error
                    if isinstance(e, RateLimitError) and e.retry_after:
                        delay = e.retry_after
                        
                    logger.warning(
                        f"Attempt {attempt + 1}/{max_retries + 1} failed for "
                        f"{func.__name__}. Retrying in {delay:.2f}s. Error: {str(e)}"
                    )
                    
                    try:
                        # Allow cancellation during sleep
                        await asyncio.sleep(delay)
                    except asyncio.CancelledError:
                        logger.warning(f"Retry cancelled in {func.__name__}")
                        raise
                    
                except Exception as e:
                    if isinstance(e, asyncio.CancelledError):
                        raise
                    logger.error(f"Unhandled error in {func.__name__}: {str(e)}")
                    raise
                    
            if last_exception:
                raise last_exception
                
            return None  # TypeVar requires a return
            
        return wrapper
        
    return decorator


class RateLimiter:
    """Rate limiter implementation using token bucket algorithm."""
    
    def __init__(
        self,
        rate: float,
        capacity: int,
        initial_tokens: Optional[int] = None,
        time_provider: TimeProvider = DefaultTimeProvider()
    ):
        """Initialize rate limiter.
        
        Args:
            rate: Token refill rate per second
            capacity: Maximum number of tokens
            initial_tokens: Initial token count (defaults to capacity)
        """
        self.rate = rate
        self.capacity = capacity
        self.tokens = initial_tokens if initial_tokens is not None else capacity
        self.last_update = time.monotonic()
        self._lock = asyncio.Lock()
        self._time_provider = time_provider
        
    async def acquire(self, tokens: int = 1, max_wait_time: Optional[float] = None) -> float:
        """Acquire tokens from the bucket.
        
        Args:
            tokens: Number of tokens to acquire
            max_wait_time: Maximum time to wait for tokens
            
        Returns:
            Time to wait in seconds before tokens are available
            
        Raises:
            ValueError: If requested tokens exceed capacity
            RateLimitError: If wait time exceeds maximum
            asyncio.CancelledError: If operation is cancelled
        """
        try:
            if tokens > self.capacity:
                raise ValueError(
                    f"Requested tokens ({tokens}) exceed capacity ({self.capacity})"
                )
                
            async with self._lock:
                now = time.monotonic()
                time_passed = now - self.last_update
                self.tokens = min(
                    self.capacity,
                    self.tokens + time_passed * self.rate
                )
                self.last_update = now
                
                if self.tokens >= tokens:
                    self.tokens -= tokens
                    return 0.0
                    
                wait_time = (tokens - self.tokens) / self.rate
                
                if max_wait_time is not None and wait_time > max_wait_time:
                    raise RateLimitError(f"Wait time {wait_time} exceeds maximum {max_wait_time}")
                    
                return wait_time
                
        except asyncio.CancelledError:
            logger.warning("Rate limiter acquire operation cancelled")
            raise
            
    async def __aenter__(self):
        """Async context manager entry."""
        await self.acquire()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        pass