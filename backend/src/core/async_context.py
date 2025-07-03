"""Async context management for proper resource handling.

This module provides centralized async context management to ensure
proper resource cleanup, error propagation, and lifecycle management.
"""

import asyncio
import contextlib
import logging
from typing import Any, AsyncIterator, Callable, Optional, Set, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class AsyncResourceManager:
    """Manages async resources with proper cleanup."""

    def __init__(self) -> None:
        """Initialize the resource manager."""
        self._resources: Set[Any] = set()
        self._cleanup_tasks: Set[asyncio.Task[None]] = set()
        self._is_closing = False

    async def register_resource(
        self, resource: Any, cleanup: Optional[Callable[[], Any]] = None
    ) -> None:
        """Register a resource for tracking and cleanup.

        Args:
            resource: The resource to track
            cleanup: Optional cleanup function to call on shutdown
        """
        if self._is_closing:
            raise RuntimeError("Cannot register resources during shutdown")

        self._resources.add(resource)

        if cleanup:
            # Store cleanup function with resource
            resource._async_cleanup = cleanup

    async def cleanup_resource(self, resource: Any) -> None:
        """Clean up a specific resource.

        Args:
            resource: The resource to clean up
        """
        if resource not in self._resources:
            return

        try:
            # Call custom cleanup if available
            if hasattr(resource, "_async_cleanup"):
                cleanup_func = resource._async_cleanup
                if asyncio.iscoroutinefunction(cleanup_func):
                    await cleanup_func()
                else:
                    cleanup_func()

            # Standard cleanup for common types
            if hasattr(resource, "close"):
                if asyncio.iscoroutinefunction(resource.close):
                    await resource.close()
                else:
                    resource.close()

        except Exception as e:
            logger.error(f"Error cleaning up resource {resource}: {e}")
        finally:
            self._resources.discard(resource)

    async def cleanup_all(self) -> None:
        """Clean up all registered resources."""
        self._is_closing = True

        # Create cleanup tasks for all resources
        cleanup_tasks = [
            asyncio.create_task(self.cleanup_resource(resource))
            for resource in list(self._resources)
        ]

        # Wait for all cleanups with timeout
        if cleanup_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*cleanup_tasks, return_exceptions=True), timeout=30.0
                )
            except asyncio.TimeoutError:
                logger.error("Timeout during resource cleanup")

        # Cancel any remaining tasks
        for task in self._cleanup_tasks:
            if not task.done():
                task.cancel()

        # Wait for cancellations
        if self._cleanup_tasks:
            await asyncio.gather(*self._cleanup_tasks, return_exceptions=True)

        self._resources.clear()
        self._cleanup_tasks.clear()


class AsyncExecutionContext:
    """Context for async execution with proper lifecycle management."""

    def __init__(self, name: str = "AsyncContext") -> None:
        """Initialize execution context.

        Args:
            name: Name for logging and debugging
        """
        self.name = name
        self._resource_manager = AsyncResourceManager()
        self._active_tasks: Set[asyncio.Task[Any]] = set()
        self._is_active = False
        self._error_handlers: list[Callable[[Exception], Any]] = []

    def add_error_handler(self, handler: Callable[[Exception], Any]) -> None:
        """Add an error handler for uncaught exceptions.

        Args:
            handler: Function to call on errors
        """
        self._error_handlers.append(handler)

    async def __aenter__(self) -> "AsyncExecutionContext":
        """Enter the async context."""
        self._is_active = True
        logger.debug(f"Entering async context: {self.name}")
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the async context with cleanup."""
        self._is_active = False
        logger.debug(f"Exiting async context: {self.name}")

        # Handle any exception
        if exc_val:
            for handler in self._error_handlers:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(exc_val)
                    else:
                        handler(exc_val)
                except Exception as e:
                    logger.error(f"Error in exception handler: {e}")

        # Cancel active tasks
        for task in self._active_tasks:
            if not task.done():
                task.cancel()

        # Wait for cancellations
        if self._active_tasks:
            await asyncio.gather(*self._active_tasks, return_exceptions=True)

        # Clean up resources
        await self._resource_manager.cleanup_all()

    async def register_resource(
        self, resource: Any, cleanup: Optional[Callable[[], Any]] = None
    ) -> None:
        """Register a resource for automatic cleanup.

        Args:
            resource: Resource to track
            cleanup: Optional cleanup function
        """
        await self._resource_manager.register_resource(resource, cleanup)

    def create_task(
        self, coro: Any, *, name: Optional[str] = None
    ) -> asyncio.Task[Any]:
        """Create and track an async task.

        Args:
            coro: Coroutine to run
            name: Optional task name

        Returns:
            The created task
        """
        if not self._is_active:
            raise RuntimeError("Context is not active")

        task = asyncio.create_task(coro, name=name)
        self._active_tasks.add(task)

        # Remove from set when done
        task.add_done_callback(lambda t: self._active_tasks.discard(t))

        return task

    async def gather(self, *coros: Any, return_exceptions: bool = False) -> list[Any]:
        """Gather multiple coroutines with tracking.

        Args:
            *coros: Coroutines to run
            return_exceptions: Whether to return exceptions

        Returns:
            Results from coroutines
        """
        tasks = [self.create_task(coro) for coro in coros]
        return await asyncio.gather(*tasks, return_exceptions=return_exceptions)


@contextlib.asynccontextmanager
async def async_context(
    name: str = "AsyncContext",
) -> AsyncIterator[AsyncExecutionContext]:
    """Create an async execution context.

    Args:
        name: Context name for debugging

    Yields:
        AsyncExecutionContext instance
    """
    context = AsyncExecutionContext(name)
    async with context:
        yield context


class ManagedEventLoop:
    """Manages an event loop with proper lifecycle."""

    def __init__(self) -> None:
        """Initialize the managed loop."""
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread_id: Optional[int] = None

    def get_or_create_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create an event loop."""
        import threading

        current_thread_id = threading.get_ident()

        # Check if we have a loop for this thread
        if (
            self._loop
            and self._thread_id == current_thread_id
            and not self._loop.is_closed()
        ):
            return self._loop

        # Try to get running loop
        try:
            loop = asyncio.get_running_loop()
            self._loop = loop
            self._thread_id = current_thread_id
            return loop
        except RuntimeError:
            pass

        # Create new loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        self._thread_id = current_thread_id
        return loop

    def run_async(self, coro: Any) -> Any:
        """Run a coroutine in the managed loop.

        Args:
            coro: Coroutine to run

        Returns:
            Result from coroutine
        """
        loop = self.get_or_create_loop()

        # If loop is already running, schedule as task
        if loop.is_running():
            future = asyncio.run_coroutine_threadsafe(coro, loop)
            return future.result()

        # Otherwise run directly
        return loop.run_until_complete(coro)

    def close(self) -> None:
        """Close the managed loop."""
        if self._loop and not self._loop.is_closed():
            # Cancel all tasks
            pending = asyncio.all_tasks(self._loop)
            for task in pending:
                task.cancel()

            # Run loop until tasks are cancelled
            if pending:
                self._loop.run_until_complete(
                    asyncio.gather(*pending, return_exceptions=True)
                )

            # Close the loop
            self._loop.close()
            self._loop = None
