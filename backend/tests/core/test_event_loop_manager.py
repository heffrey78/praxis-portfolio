"""Tests for event loop manager."""

import asyncio
import threading
from unittest.mock import MagicMock, patch

import pytest

from src.core.event_loop_manager import (
    AsyncTaskManager,
    EventLoopManager,
    get_loop_manager,
)


class TestEventLoopManager:
    """Test cases for EventLoopManager."""

    def test_singleton(self) -> None:
        """Test EventLoopManager is a singleton."""
        manager1 = EventLoopManager()
        manager2 = EventLoopManager()
        assert manager1 is manager2

    def test_get_event_loop(self) -> None:
        """Test getting event loop for current thread."""
        manager = EventLoopManager()
        loop = manager.get_event_loop()

        assert isinstance(loop, asyncio.AbstractEventLoop)
        assert not loop.is_closed()

        # Should return same loop
        loop2 = manager.get_event_loop()
        assert loop is loop2

    @pytest.mark.asyncio()
    async def test_get_running_loop(self) -> None:
        """Test getting already running loop."""
        manager = EventLoopManager()
        # This test is running in an event loop
        loop = manager.get_event_loop()
        running_loop = asyncio.get_running_loop()
        assert loop is running_loop

    def test_get_event_loop_different_threads(self) -> None:
        """Test different threads get different loops."""
        manager = EventLoopManager()
        main_loop = manager.get_event_loop()

        other_loop = None

        def get_loop_in_thread() -> None:
            nonlocal other_loop
            other_loop = manager.get_event_loop()

        thread = threading.Thread(target=get_loop_in_thread)
        thread.start()
        thread.join()

        assert other_loop is not None
        assert other_loop is not main_loop

    def test_run_coroutine(self) -> None:
        """Test running coroutine in managed loop."""
        manager = EventLoopManager()

        async def test_coro() -> str:
            return "result"

        result = manager.run_coroutine(test_coro())
        assert result == "result"

    def test_register_executor(self) -> None:
        """Test registering executor for cleanup."""
        manager = EventLoopManager()
        executor = MagicMock()

        manager.register_executor(executor)

        # Check weakref was created
        assert len(manager._executor_refs) > 0

    def test_cleanup_thread_loop(self) -> None:
        """Test cleaning up thread-specific loop."""
        manager = EventLoopManager()
        thread_id = threading.get_ident()
        loop = manager.get_event_loop()

        manager.cleanup_thread_loop(thread_id)

        assert thread_id not in manager._loops
        assert loop.is_closed()

    def test_cleanup_nonexistent_thread(self) -> None:
        """Test cleanup of non-existent thread ID."""
        manager = EventLoopManager()
        # Should not raise
        manager.cleanup_thread_loop(999999)

    def test_managed_loop_context(self) -> None:
        """Test managed loop context manager."""
        manager = EventLoopManager()

        with manager.managed_loop() as loop:
            assert isinstance(loop, asyncio.AbstractEventLoop)
            assert not loop.is_closed()

    def test_get_loop_manager(self) -> None:
        """Test getting global loop manager."""
        manager = get_loop_manager()
        assert isinstance(manager, EventLoopManager)

        # Should return same instance
        manager2 = get_loop_manager()
        assert manager is manager2


class TestAsyncTaskManager:
    """Test cases for AsyncTaskManager."""

    @pytest.mark.asyncio()
    async def test_create_task(self) -> None:
        """Test creating and tracking tasks."""
        manager = AsyncTaskManager()

        async def test_task() -> str:
            await asyncio.sleep(0.01)
            return "done"

        task = manager.create_task(test_task())
        assert task in manager._tasks

        result = await task
        assert result == "done"

        # Task should be removed when done
        await asyncio.sleep(0.01)  # Allow callback to run
        assert task not in manager._tasks

    @pytest.mark.asyncio()
    async def test_create_task_with_name(self) -> None:
        """Test creating task with name."""
        manager = AsyncTaskManager()

        async def test_task() -> None:
            pass

        task = manager.create_task(test_task(), name="test-task")
        assert task.get_name() == "test-task"
        await task

    @pytest.mark.asyncio()
    async def test_wait_all(self) -> None:
        """Test waiting for all tasks."""
        manager = AsyncTaskManager()

        results = []

        async def test_task(value: int) -> None:
            await asyncio.sleep(0.01)
            results.append(value)

        # Create multiple tasks
        for i in range(3):
            manager.create_task(test_task(i))

        await manager.wait_all()

        assert sorted(results) == [0, 1, 2]
        assert len(manager._tasks) == 0

    @pytest.mark.asyncio()
    async def test_wait_all_with_timeout(self) -> None:
        """Test waiting with timeout."""
        manager = AsyncTaskManager()

        async def long_task() -> None:
            await asyncio.sleep(10)

        manager.create_task(long_task())

        # Should timeout and cancel task
        await manager.wait_all(timeout=0.1)

        assert len(manager._tasks) == 0

    @pytest.mark.asyncio()
    async def test_cancel_all(self) -> None:
        """Test cancelling all tasks."""
        manager = AsyncTaskManager()

        cancelled = []

        async def test_task(idx: int) -> None:
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled.append(idx)
                raise

        # Create tasks
        tasks = []
        for i in range(3):
            task = manager.create_task(test_task(i))
            tasks.append(task)

        # Allow tasks to start
        await asyncio.sleep(0.01)

        manager.cancel_all()

        # Wait for cancellations
        await asyncio.gather(*tasks, return_exceptions=True)

        assert len(cancelled) == 3

    @pytest.mark.asyncio()
    async def test_task_exception_logging(self) -> None:
        """Test that task exceptions are logged."""
        manager = AsyncTaskManager()

        async def failing_task() -> None:
            raise ValueError("Test error")

        with patch("src.core.event_loop_manager.logger") as mock_logger:
            task = manager.create_task(failing_task())

            with pytest.raises(ValueError, match="Test error"):
                await task

            # Allow callback to run
            await asyncio.sleep(0.01)

            # Check error was logged
            mock_logger.error.assert_called_once()

    @pytest.mark.asyncio()
    async def test_cleanup(self) -> None:
        """Test cleanup method."""
        manager = AsyncTaskManager()

        cancelled = False

        async def test_task() -> None:
            nonlocal cancelled
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled = True
                raise

        manager.create_task(test_task())

        # Allow task to start
        await asyncio.sleep(0.01)

        await manager.cleanup()

        assert cancelled
        assert len(manager._tasks) == 0
