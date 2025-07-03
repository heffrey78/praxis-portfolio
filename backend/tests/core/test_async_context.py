"""Tests for async context management."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.core.async_context import (
    AsyncExecutionContext,
    AsyncResourceManager,
    ManagedEventLoop,
    async_context,
)


class TestAsyncResourceManager:
    """Test cases for AsyncResourceManager."""

    @pytest.mark.asyncio()
    async def test_register_resource(self) -> None:
        """Test resource registration."""
        manager = AsyncResourceManager()
        resource = MagicMock()

        await manager.register_resource(resource)
        assert resource in manager._resources

    @pytest.mark.asyncio()
    async def test_register_resource_with_cleanup(self) -> None:
        """Test resource registration with cleanup function."""
        manager = AsyncResourceManager()
        resource = MagicMock()
        cleanup = MagicMock()

        await manager.register_resource(resource, cleanup)
        assert resource in manager._resources
        assert hasattr(resource, "_async_cleanup")

    @pytest.mark.asyncio()
    async def test_cleanup_resource_with_close(self) -> None:
        """Test cleanup of resource with close method."""
        manager = AsyncResourceManager()
        resource = MagicMock()
        resource.close = MagicMock()

        await manager.register_resource(resource)
        await manager.cleanup_resource(resource)

        resource.close.assert_called_once()
        assert resource not in manager._resources

    @pytest.mark.asyncio()
    async def test_cleanup_resource_with_async_close(self) -> None:
        """Test cleanup of resource with async close method."""
        manager = AsyncResourceManager()
        resource = MagicMock()
        resource.close = AsyncMock()

        await manager.register_resource(resource)
        await manager.cleanup_resource(resource)

        resource.close.assert_called_once()
        assert resource not in manager._resources

    @pytest.mark.asyncio()
    async def test_cleanup_resource_with_custom_cleanup(self) -> None:
        """Test cleanup with custom cleanup function."""
        manager = AsyncResourceManager()
        resource = MagicMock()
        cleanup = MagicMock()

        await manager.register_resource(resource, cleanup)
        await manager.cleanup_resource(resource)

        cleanup.assert_called_once()
        assert resource not in manager._resources

    @pytest.mark.asyncio()
    async def test_cleanup_all(self) -> None:
        """Test cleanup of all resources."""
        manager = AsyncResourceManager()
        resources = [MagicMock() for _ in range(3)]

        for resource in resources:
            resource.close = MagicMock()
            await manager.register_resource(resource)

        await manager.cleanup_all()

        for resource in resources:
            resource.close.assert_called_once()
        assert len(manager._resources) == 0

    @pytest.mark.asyncio()
    async def test_cleanup_error_handling(self) -> None:
        """Test error handling during cleanup."""
        manager = AsyncResourceManager()
        resource = MagicMock()
        resource.close = MagicMock(side_effect=Exception("Cleanup error"))

        await manager.register_resource(resource)
        # Should not raise exception
        await manager.cleanup_resource(resource)
        assert resource not in manager._resources

    @pytest.mark.asyncio()
    async def test_register_during_shutdown(self) -> None:
        """Test registration during shutdown raises error."""
        manager = AsyncResourceManager()
        manager._is_closing = True
        resource = MagicMock()

        with pytest.raises(
            RuntimeError, match="Cannot register resources during shutdown"
        ):
            await manager.register_resource(resource)


class TestAsyncExecutionContext:
    """Test cases for AsyncExecutionContext."""

    @pytest.mark.asyncio()
    async def test_context_manager(self) -> None:
        """Test async context manager behavior."""
        async with AsyncExecutionContext("test") as context:
            assert context._is_active
            assert isinstance(context._resource_manager, AsyncResourceManager)

        assert not context._is_active

    @pytest.mark.asyncio()
    async def test_register_resource(self) -> None:
        """Test resource registration in context."""
        async with AsyncExecutionContext("test") as context:
            resource = MagicMock()
            await context.register_resource(resource)

            # Resource should be tracked
            assert resource in context._resource_manager._resources

    @pytest.mark.asyncio()
    async def test_create_task(self) -> None:
        """Test task creation and tracking."""

        async def dummy_task() -> str:
            await asyncio.sleep(0.01)
            return "done"

        async with AsyncExecutionContext("test") as context:
            task = context.create_task(dummy_task())
            assert task in context._active_tasks

            result = await task
            assert result == "done"
            # Task should be removed when done
            assert task not in context._active_tasks

    @pytest.mark.asyncio()
    async def test_create_task_when_inactive(self) -> None:
        """Test task creation when context is inactive."""
        context = AsyncExecutionContext("test")

        async def dummy_task() -> None:
            pass

        with pytest.raises(RuntimeError, match="Context is not active"):
            context.create_task(dummy_task())

    @pytest.mark.asyncio()
    async def test_gather(self) -> None:
        """Test gathering multiple coroutines."""

        async def task1() -> int:
            await asyncio.sleep(0.01)
            return 1

        async def task2() -> int:
            await asyncio.sleep(0.01)
            return 2

        async with AsyncExecutionContext("test") as context:
            results = await context.gather(task1(), task2())
            assert results == [1, 2]

    @pytest.mark.asyncio()
    async def test_error_handler(self) -> None:
        """Test error handler invocation."""
        handler_called = False
        error_received = None

        def error_handler(error: Exception) -> None:
            nonlocal handler_called, error_received
            handler_called = True
            error_received = error

        test_error = ValueError("Test error")

        async with AsyncExecutionContext("test") as context:
            context.add_error_handler(error_handler)
            try:
                async with context:
                    raise test_error
            except ValueError:
                pass

        assert handler_called
        assert error_received is test_error

    @pytest.mark.asyncio()
    async def test_task_cancellation_on_exit(self) -> None:
        """Test that active tasks are cancelled on exit."""
        task_cancelled = False

        async def long_running_task() -> None:
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                nonlocal task_cancelled
                task_cancelled = True
                raise

        async with AsyncExecutionContext("test") as context:
            task = context.create_task(long_running_task())
            # Exit context while task is running

        # Allow time for cancellation
        await asyncio.sleep(0.1)
        assert task.cancelled()

    @pytest.mark.asyncio()
    async def test_async_context_helper(self) -> None:
        """Test async_context helper function."""
        async with async_context("test") as ctx:
            assert isinstance(ctx, AsyncExecutionContext)
            assert ctx.name == "test"
            assert ctx._is_active


class TestManagedEventLoop:
    """Test cases for ManagedEventLoop."""

    def test_get_or_create_loop(self) -> None:
        """Test getting or creating event loop."""
        managed_loop = ManagedEventLoop()
        loop = managed_loop.get_or_create_loop()

        assert isinstance(loop, asyncio.AbstractEventLoop)
        assert not loop.is_closed()

        # Should return same loop for same thread
        loop2 = managed_loop.get_or_create_loop()
        assert loop is loop2

    def test_run_async(self) -> None:
        """Test running coroutine in managed loop."""
        managed_loop = ManagedEventLoop()

        async def test_coro() -> str:
            return "result"

        result = managed_loop.run_async(test_coro())
        assert result == "result"

    @patch("asyncio.get_running_loop")
    def test_run_async_with_running_loop(self, mock_get_loop: MagicMock) -> None:
        """Test running coroutine when loop is already running."""
        mock_loop = MagicMock()
        mock_get_loop.return_value = mock_loop

        future = MagicMock()
        future.result.return_value = "result"
        mock_run_coro = patch("asyncio.run_coroutine_threadsafe", return_value=future)

        managed_loop = ManagedEventLoop()

        async def test_coro() -> str:
            return "result"

        with mock_run_coro as mock_run:
            result = managed_loop.run_async(test_coro())
            assert result == "result"
            mock_run.assert_called_once()

    def test_close(self) -> None:
        """Test closing managed loop."""
        managed_loop = ManagedEventLoop()
        loop = managed_loop.get_or_create_loop()

        # Create a task
        async def dummy_task() -> None:
            await asyncio.sleep(10)

        task = loop.create_task(dummy_task())

        managed_loop.close()

        assert loop.is_closed()
        assert managed_loop._loop is None
        assert task.cancelled()

    def test_close_already_closed(self) -> None:
        """Test closing already closed loop."""
        managed_loop = ManagedEventLoop()
        loop = managed_loop.get_or_create_loop()

        # Close the managed loop properly
        managed_loop.close()

        # Should not raise when closing again
        managed_loop.close()
        assert managed_loop._loop is None
