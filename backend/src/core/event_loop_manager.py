"""Centralized event loop management service.

This module provides a service for managing event loops across threads
and ensuring proper lifecycle management for async operations.
"""

import asyncio
import atexit
import logging
import threading
import weakref
from contextlib import contextmanager
from typing import Any, Dict, Optional, Set

logger = logging.getLogger(__name__)


class EventLoopManager:
    """Manages event loops across threads with proper cleanup."""

    _instance: Optional["EventLoopManager"] = None
    _lock = threading.Lock()
    _initialized = False

    def __new__(cls) -> "EventLoopManager":
        """Ensure singleton instance."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
            return cls._instance

    def __init__(self) -> None:
        """Initialize the event loop manager."""
        if EventLoopManager._initialized:
            return

        self._loops: Dict[int, asyncio.AbstractEventLoop] = {}
        self._executor_refs: Set[weakref.ref[Any]] = set()
        self._is_shutting_down = False
        self._main_thread_id = threading.main_thread().ident

        # Register cleanup
        atexit.register(self._cleanup_all_loops)
        EventLoopManager._initialized = True

    def get_event_loop(self) -> asyncio.AbstractEventLoop:
        """Get or create event loop for current thread.

        Returns:
            Event loop for the current thread
        """
        thread_id = threading.get_ident()

        # Try to get running loop first
        try:
            return asyncio.get_running_loop()
        except RuntimeError:
            pass

        # Check if we have a loop for this thread
        with self._lock:
            if thread_id in self._loops:
                loop = self._loops[thread_id]
                if not loop.is_closed():
                    return loop
                # Remove closed loop
                del self._loops[thread_id]

            # Create new loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loops[thread_id] = loop

            logger.debug(f"Created new event loop for thread {thread_id}")
            return loop

    def run_coroutine(self, coro: Any, thread_safe: bool = True) -> Any:
        """Run a coroutine in the appropriate event loop.

        Args:
            coro: Coroutine to run
            thread_safe: Whether to use thread-safe execution

        Returns:
            Result from coroutine
        """
        loop = self.get_event_loop()

        # If loop is running and we need thread safety
        if loop.is_running() and thread_safe:
            future = asyncio.run_coroutine_threadsafe(coro, loop)
            return future.result()

        # Otherwise run directly
        return loop.run_until_complete(coro)

    def register_executor(self, executor: Any) -> None:
        """Register an executor for cleanup tracking.

        Args:
            executor: Executor instance to track
        """
        with self._lock:
            self._executor_refs.add(weakref.ref(executor, self._executor_refs.discard))

    def cleanup_thread_loop(self, thread_id: Optional[int] = None) -> None:
        """Clean up event loop for a specific thread.

        Args:
            thread_id: Thread ID to clean up (current thread if None)
        """
        if thread_id is None:
            thread_id = threading.get_ident()

        with self._lock:
            if thread_id not in self._loops:
                return

            loop = self._loops[thread_id]
            if loop.is_closed():
                del self._loops[thread_id]
                return

        # Cancel all tasks
        pending = (
            asyncio.all_tasks(loop)
            if hasattr(asyncio, "all_tasks")
            else asyncio.Task.all_tasks(loop)  # type: ignore[attr-defined]
        )
        for task in pending:
            task.cancel()

        # Run until tasks are cancelled
        if pending and not loop.is_running():
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))

        # Close the loop
        loop.close()

        with self._lock:
            if thread_id in self._loops:
                del self._loops[thread_id]

        logger.debug(f"Cleaned up event loop for thread {thread_id}")

    def _cleanup_all_loops(self) -> None:
        """Clean up all event loops on shutdown."""
        if self._is_shutting_down:
            return

        self._is_shutting_down = True
        logger.debug("Cleaning up all event loops")

        # Clean up executor references
        with self._lock:
            for ref in list(self._executor_refs):
                executor = ref()
                if executor and hasattr(executor, "close"):
                    try:
                        executor.close()
                    except Exception as e:
                        logger.error(f"Error closing executor: {e}")

        # Clean up all loops
        with self._lock:
            thread_ids = list(self._loops.keys())

        for thread_id in thread_ids:
            try:
                self.cleanup_thread_loop(thread_id)
            except Exception as e:
                logger.error(f"Error cleaning up loop for thread {thread_id}: {e}")

    @contextmanager
    def managed_loop(self) -> Any:
        """Context manager for a managed event loop.

        Yields:
            Event loop for the current thread
        """
        loop = self.get_event_loop()
        thread_id = threading.get_ident()

        try:
            yield loop
        finally:
            # Only clean up if not main thread and not shutting down
            if thread_id != self._main_thread_id and not self._is_shutting_down:
                self.cleanup_thread_loop(thread_id)


# Global instance
_loop_manager = EventLoopManager()


def get_loop_manager() -> EventLoopManager:
    """Get the global event loop manager.

    Returns:
        Global EventLoopManager instance
    """
    return _loop_manager


class AsyncTaskManager:
    """Manages async tasks with proper tracking and cleanup."""

    def __init__(self) -> None:
        """Initialize the task manager."""
        self._tasks: Set[asyncio.Task[Any]] = set()
        self._lock = threading.Lock()

    def create_task(
        self, coro: Any, *, name: Optional[str] = None
    ) -> asyncio.Task[Any]:
        """Create and track an async task.

        Args:
            coro: Coroutine to run
            name: Optional task name

        Returns:
            Created task
        """
        loop = get_loop_manager().get_event_loop()

        # If loop is running, use asyncio.create_task
        try:
            task = asyncio.create_task(coro)
        except RuntimeError:
            # Not in async context, create on loop
            task = loop.create_task(coro)

        if name:
            task.set_name(name)

        with self._lock:
            self._tasks.add(task)
            task.add_done_callback(lambda t: self._task_done(t))

        return task

    def _task_done(self, task: asyncio.Task[Any]) -> None:
        """Handle task completion.

        Args:
            task: Completed task
        """
        with self._lock:
            self._tasks.discard(task)

        # Log any exceptions
        if not task.cancelled() and task.exception():
            logger.error(
                f"Task {task.get_name()} failed with exception",
                exc_info=task.exception(),
            )

    async def wait_all(self, timeout: Optional[float] = None) -> None:
        """Wait for all tasks to complete.

        Args:
            timeout: Optional timeout in seconds
        """
        with self._lock:
            tasks = list(self._tasks)

        if not tasks:
            return

        try:
            await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True), timeout=timeout
            )
        except asyncio.TimeoutError:
            logger.warning(f"Timeout waiting for {len(tasks)} tasks")
            # Cancel remaining tasks
            for task in tasks:
                if not task.done():
                    task.cancel()
            # Wait for cancellations
            await asyncio.gather(*tasks, return_exceptions=True)

    def cancel_all(self) -> None:
        """Cancel all active tasks."""
        with self._lock:
            tasks = list(self._tasks)

        for task in tasks:
            if not task.done():
                task.cancel()

    async def cleanup(self) -> None:
        """Clean up all tasks."""
        self.cancel_all()
        await self.wait_all(timeout=5.0)
