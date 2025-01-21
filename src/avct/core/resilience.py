"""Resilience patterns for API clients."""
import logging
import time
import asyncio
from functools import wraps
from typing import Any, Callable, Optional, Type, Dict
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class APIError(Exception):
    """Base class for API errors."""
    pass

class RetryableError(APIError):
    """Error that can be retried."""
    pass

class NonRetryableError(APIError):
    """Error that should not be retried."""
    pass

class CircuitBreakerError(APIError):
    """Error when circuit breaker is open."""
    pass

class CircuitBreaker:
    """Circuit breaker implementation."""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        reset_timeout: int = 60,
        half_open_timeout: int = 30
    ):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.half_open_timeout = half_open_timeout
        self.failures = 0
        self.last_failure_time: Optional[datetime] = None
        self.state = "closed"
    
    def record_failure(self):
        """Record a failure and update circuit state."""
        self.failures += 1
        self.last_failure_time = datetime.now()
        
        if self.failures >= self.failure_threshold:
            self.state = "open"
            logger.warning(
                f"Circuit breaker opened after {self.failures} failures"
            )
    
    def record_success(self):
        """Record a success and reset circuit."""
        self.failures = 0
        self.last_failure_time = None
        self.state = "closed"
        logger.info("Circuit breaker reset after success")
    
    def can_execute(self) -> bool:
        """Check if execution is allowed."""
        if self.state == "closed":
            return True
            
        if not self.last_failure_time:
            return True
            
        time_since_last_failure = (
            datetime.now() - self.last_failure_time
        ).total_seconds()
        
        if self.state == "open" and time_since_last_failure >= self.reset_timeout:
            logger.info(
                "Circuit breaker entering half-open state after timeout"
            )
            self.state = "half-open"
            return True
            
        if self.state == "half-open":
            return time_since_last_failure >= self.half_open_timeout
            
        return False

class RateLimiter:
    """Token bucket rate limiter."""
    
    def __init__(
        self,
        tokens_per_second: float,
        bucket_size: int
    ):
        self.tokens_per_second = tokens_per_second
        self.bucket_size = bucket_size
        self.tokens = bucket_size
        self.last_update = time.time()
    
    def _add_tokens(self):
        """Add tokens based on time elapsed."""
        now = time.time()
        time_passed = now - self.last_update
        new_tokens = time_passed * self.tokens_per_second
        self.tokens = min(self.bucket_size, self.tokens + new_tokens)
        self.last_update = now
    
    async def acquire(self):
        """Acquire a token, waiting if necessary."""
        while True:
            self._add_tokens()
            if self.tokens >= 1:
                self.tokens -= 1
                return
            wait_time = (1 - self.tokens) / self.tokens_per_second
            await asyncio.sleep(wait_time)

def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    retryable_errors: Optional[tuple] = None
):
    """
    Retry decorator with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay between retries in seconds
        max_delay: Maximum delay between retries in seconds
        retryable_errors: Tuple of exceptions that should trigger retry
    """
    if retryable_errors is None:
        retryable_errors = (RetryableError, ConnectionError, TimeoutError)
    
    def decorator(func: Callable) -> Callable:
        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                last_error = None
                
                for attempt in range(max_retries + 1):
                    try:
                        return await func(*args, **kwargs)
                    except retryable_errors as e:
                        last_error = e
                        if attempt == max_retries:
                            logger.error(
                                f"Max retries ({max_retries}) exceeded: {str(e)}"
                            )
                            raise
                        
                        delay = min(
                            base_delay * (2 ** attempt),
                            max_delay
                        )
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} "
                            f"failed: {str(e)}. Retrying in {delay:.1f}s"
                        )
                        await asyncio.sleep(delay)
                    except Exception as e:
                        logger.error(f"Non-retryable error: {str(e)}")
                        raise
                
                raise last_error
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                last_error = None
                
                for attempt in range(max_retries + 1):
                    try:
                        return func(*args, **kwargs)
                    except retryable_errors as e:
                        last_error = e
                        if attempt == max_retries:
                            logger.error(
                                f"Max retries ({max_retries}) exceeded: {str(e)}"
                            )
                            raise
                        
                        delay = min(
                            base_delay * (2 ** attempt),
                            max_delay
                        )
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} "
                            f"failed: {str(e)}. Retrying in {delay:.1f}s"
                        )
                        time.sleep(delay)
                    except Exception as e:
                        logger.error(f"Non-retryable error: {str(e)}")
                        raise
                
                raise last_error
            return sync_wrapper
    
    return decorator

def with_circuit_breaker(
    failure_threshold: int = 5,
    reset_timeout: int = 60,
    half_open_timeout: int = 30
):
    """
    Circuit breaker decorator.
    
    Args:
        failure_threshold: Number of failures before opening circuit
        reset_timeout: Seconds before attempting reset
        half_open_timeout: Seconds between attempts in half-open state
    """
    circuit_breaker = CircuitBreaker(
        failure_threshold=failure_threshold,
        reset_timeout=reset_timeout,
        half_open_timeout=half_open_timeout
    )
    
    def decorator(func: Callable) -> Callable:
        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                if not circuit_breaker.can_execute():
                    raise CircuitBreakerError("Circuit breaker is open")
                
                try:
                    result = await func(*args, **kwargs)
                    circuit_breaker.record_success()
                    return result
                except Exception as e:
                    circuit_breaker.record_failure()
                    raise
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                if not circuit_breaker.can_execute():
                    raise CircuitBreakerError("Circuit breaker is open")
                
                try:
                    result = func(*args, **kwargs)
                    circuit_breaker.record_success()
                    return result
                except Exception as e:
                    circuit_breaker.record_failure()
                    raise
            return sync_wrapper
    
    return decorator

def with_timeout(timeout: float):
    """
    Timeout decorator.
    
    Args:
        timeout: Maximum execution time in seconds
    """
    def decorator(func: Callable) -> Callable:
        if asyncio.iscoroutinefunction(func):
            @wraps(func)
            async def async_wrapper(*args, **kwargs):
                try:
                    return await asyncio.wait_for(
                        func(*args, **kwargs),
                        timeout=timeout
                    )
                except asyncio.TimeoutError:
                    logger.error(f"Operation timed out after {timeout}s")
                    raise TimeoutError(
                        f"Operation timed out after {timeout} seconds"
                    )
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs):
                # For sync functions, we run in a thread with timeout
                loop = asyncio.new_event_loop()
                try:
                    return loop.run_until_complete(
                        asyncio.wait_for(
                            loop.run_in_executor(
                                None, func, *args, **kwargs
                            ),
                            timeout=timeout
                        )
                    )
                except asyncio.TimeoutError:
                    logger.error(f"Operation timed out after {timeout}s")
                    raise TimeoutError(
                        f"Operation timed out after {timeout} seconds"
                    )
                finally:
                    loop.close()
            return sync_wrapper
    
    return decorator
