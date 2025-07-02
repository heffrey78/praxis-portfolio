"""
Tests for ArtifactManager Resource Leak Fixes

This module tests the fixes for:
1. Memory leaks from unbounded lock dictionary growth
2. Event loop blocking from synchronous file operations

Tests follow the AAA (Arrange-Act-Assert) pattern with Given/When/Then comments.
"""

import asyncio
import contextlib
import gc
import shutil
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from src.core.artifact_manager import ArtifactManager


@pytest.fixture()
async def test_artifacts_dir(tmp_path):
    """Create an isolated temporary directory for artifacts during tests."""
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(exist_ok=True)
    yield artifacts_dir
    # Cleanup: Ensure all async operations complete before pytest cleanup
    await asyncio.sleep(0.2)  # Give more time for file operations to complete
    gc.collect()  # Force garbage collection


@pytest.fixture()
async def artifact_manager(test_artifacts_dir):
    """Create an ArtifactManager instance with a dedicated test directory."""
    manager = ArtifactManager(test_artifacts_dir)
    yield manager
    # Cleanup: Give time for async operations to complete
    await asyncio.sleep(0.1)
    # Force garbage collection to release any file handles
    gc.collect()


class TestMemoryLeakFixes:
    """
    Feature: Memory-Efficient Lock Management
      As a system operator
      I want the ArtifactManager to clean up unused locks
      So that memory usage remains stable in long-running servers
    """

    @pytest.mark.asyncio()
    async def test_no_memory_leak_with_many_tasks(self, artifact_manager):
        """
        Scenario: Automatic lock cleanup after many tasks
          Given an ArtifactManager instance
          When I create and complete many tasks with artifacts
          Then the lock dictionary should not grow unbounded
          And locks should be garbage collected when no longer referenced
        """
        # Given: Initial state
        initial_lock_count = len(artifact_manager._locks)

        # When: Create many tasks with artifacts
        task_count = 1000
        for i in range(task_count):
            task_id = f"task_{i}"
            # Get lock and save artifact
            async with artifact_manager._get_or_create_lock(task_id):
                await artifact_manager.save_artifact(task_id, "test.txt", f"data_{i}")

        # Force garbage collection
        gc.collect()

        # Then: Lock count should be reasonable (allowing for a small working set)
        final_lock_count = len(artifact_manager._locks)
        assert (
            final_lock_count <= initial_lock_count + 10
        ), f"Lock dictionary grew too much: {final_lock_count} locks after {task_count} tasks"

    @pytest.mark.asyncio()
    async def test_weak_reference_behavior(self, artifact_manager):
        """
        Scenario: Weak references allow lock garbage collection
          Given an ArtifactManager with WeakValueDictionary for locks
          When a lock is no longer referenced
          Then it should be automatically removed from the dictionary
        """
        # Given: A task with a lock
        task_id = "test_task"

        # When: Create and use a lock
        lock = artifact_manager._get_or_create_lock(task_id)
        assert task_id in artifact_manager._locks

        # Delete the reference and force GC
        del lock
        gc.collect()

        # Then: Lock should be removed from dictionary
        # Note: May need a small delay for GC to complete
        await asyncio.sleep(0.1)
        gc.collect()

        assert (
            task_id not in artifact_manager._locks
        ), "Lock should be removed after losing all references"

    @pytest.mark.asyncio()
    async def test_cleanup_task_method(self, artifact_manager):
        """
        Scenario: Explicit cleanup method for completed tasks
          Given a task with artifacts and locks
          When I call cleanup_task
          Then the method should complete without error
          And provide debug logging about cleanup
        """
        # Given: A task with artifacts
        task_id = "cleanup_test"
        await artifact_manager.save_artifact(task_id, "test.txt", "data")

        # When: Call cleanup
        await artifact_manager.cleanup_task(task_id)

        # Then: Should complete without error (cleanup is automatic with weak refs)
        # The method mainly provides logging for debugging


class TestAsyncFileOperations:
    """
    Feature: Non-Blocking File Operations
      As a developer using async Python
      I want file operations to not block the event loop
      So that the application remains responsive on slow filesystems
    """

    @pytest.mark.asyncio()
    async def test_async_path_exists_non_blocking(self, artifact_manager):
        """
        Scenario: Path existence check doesn't block event loop
          Given a slow filesystem operation
          When I check if a path exists in async context
          Then the event loop should remain responsive
          And other coroutines should execute concurrently
        """
        # Given: Mock slow filesystem
        original_exists = Path.exists
        call_count = 0

        def slow_exists(self):
            nonlocal call_count
            call_count += 1
            time.sleep(0.1)  # Simulate slow filesystem
            return original_exists(self)

        with patch.object(Path, "exists", slow_exists):
            # When: Check path existence with concurrent task
            path = artifact_manager.base_dir / "test"

            # Run concurrent task to verify non-blocking
            async def concurrent_task():
                return "completed"

            # Both should complete in ~0.1s, not 0.2s
            start_time = time.time()
            results = await asyncio.gather(
                artifact_manager._async_path_exists(path), concurrent_task()
            )
            elapsed = time.time() - start_time

            # Then: Should not block (elapsed time should be ~0.1s, not 0.2s)
            assert elapsed < 0.15, f"Operations took {elapsed}s, appears to be blocking"
            assert results[1] == "completed"
            assert call_count == 1

    @pytest.mark.asyncio()
    async def test_async_makedirs_non_blocking(self, artifact_manager):
        """
        Scenario: Directory creation doesn't block event loop
          Given a slow filesystem operation
          When I create directories in async context
          Then the operation should use thread pool
          And not block other coroutines
        """
        # Given: Test directory path
        test_dir = artifact_manager.base_dir / "async_test_dir"

        # When: Create directory asynchronously
        start_time = time.time()

        async def concurrent_counter():
            # Count how many times we can increment during makedirs
            count = 0
            end_time = time.time() + 0.05  # Run for 50ms
            while time.time() < end_time:
                count += 1
                await asyncio.sleep(0)  # Yield to event loop
            return count

        try:
            results = await asyncio.gather(
                artifact_manager._async_makedirs(test_dir), concurrent_counter()
            )

            # Then: Concurrent task should have run many iterations
            assert test_dir.exists()
            assert (
                results[1] > 10
            ), f"Concurrent task only ran {results[1]} times, event loop may be blocked"
        finally:
            # Cleanup: Ensure directory is removed and no handles are left open
            await asyncio.sleep(0.1)  # Give OS time to release handles
            if test_dir.exists():
                with contextlib.suppress(Exception):
                    shutil.rmtree(test_dir)

    @pytest.mark.asyncio()
    async def test_read_artifact_async_non_blocking(self, artifact_manager):
        """
        Scenario: Reading artifacts doesn't block event loop
          Given an artifact saved on disk
          When I read it using the async method
          Then file I/O should not block the event loop
          And the content should be correctly retrieved
        """
        # Given: Save an artifact
        task_id = "async_read_test"
        filename = "large_file.json"
        content = {"data": "x" * 10000}  # Large-ish content
        await artifact_manager.save_artifact(task_id, filename, content)

        # When: Read asynchronously with concurrent task
        async def concurrent_task():
            await asyncio.sleep(0.01)
            return "concurrent_completed"

        start_time = time.time()
        results = await asyncio.gather(
            artifact_manager.read_artifact_async(task_id, filename), concurrent_task()
        )
        elapsed = time.time() - start_time

        # Then: Content should match and not block
        assert results[0] == content
        assert results[1] == "concurrent_completed"
        assert elapsed < 0.05, "Read operation appears to be blocking"

        # Cleanup: Allow file handles to close
        await asyncio.sleep(0.05)

    @pytest.mark.asyncio()
    async def test_list_artifacts_async_non_blocking(self, artifact_manager):
        """
        Scenario: Listing artifacts doesn't block event loop
          Given multiple artifacts in a task directory
          When I list them using the async method
          Then directory scanning should not block the event loop
          And all artifacts should be returned
        """
        # Given: Create multiple artifacts
        task_id = "async_list_test"
        artifact_count = 10
        for i in range(artifact_count):
            await artifact_manager.save_artifact(
                task_id, f"file_{i}.txt", f"content_{i}"
            )

        # When: List artifacts asynchronously
        artifacts = await artifact_manager.list_artifacts_async(task_id)

        # Then: All artifacts should be found
        assert len(artifacts) == artifact_count
        filenames = {cmd.filename for cmd in artifacts}
        expected_names = {f"file_{i}.txt" for i in range(artifact_count)}
        assert filenames == expected_names


class TestBackwardCompatibility:
    """
    Feature: Backward Compatibility
      As a developer with existing code
      I want the synchronous methods to still work
      So that I don't need to update all code immediately
    """

    @pytest.mark.asyncio()
    async def test_sync_read_artifact_still_works(self, artifact_manager):
        """
        Scenario: Synchronous read_artifact method works
          Given an artifact saved with async method
          When I read it with the sync method
          Then it should return the correct content
        """
        # Given: Save artifact
        task_id = "sync_compat_test"
        filename = "test.txt"
        content = "test content"
        await artifact_manager.save_artifact(task_id, filename, content)

        # When: Read with sync method
        read_content = artifact_manager.read_artifact(task_id, filename)

        # Then: Content should match
        assert read_content == content

    def test_sync_list_artifacts_still_works(self, artifact_manager):
        """
        Scenario: Synchronous list_artifacts method works
          Given artifacts in a directory
          When I list them with the sync method
          Then it should return all artifacts
        """
        # Given: Create task directory and files manually (to test sync path)
        task_id = "sync_list_test"
        task_dir = artifact_manager.get_task_dir(task_id)
        (task_dir / "file1.txt").write_text("content1")
        (task_dir / "file2.txt").write_text("content2")

        # When: List with sync method
        artifacts = artifact_manager.list_artifacts(task_id)

        # Then: Should find both files
        assert len(artifacts) == 2
        filenames = {cmd.filename for cmd in artifacts}
        assert filenames == {"file1.txt", "file2.txt"}


class TestConcurrentAccess:
    """
    Feature: Thread-Safe Concurrent Access
      As a developer with concurrent tasks
      I want artifact operations to be thread-safe
      So that there's no data corruption or race conditions
    """

    @pytest.mark.asyncio()
    async def test_concurrent_artifact_access(self, artifact_manager):
        """
        Scenario: Multiple tasks accessing same artifact concurrently
          Given multiple async tasks
          When they attempt to read/write the same artifact
          Then operations should be properly serialized via locks
          And no data corruption should occur
        """
        # Given: Task and artifact details
        task_id = "concurrent_test"
        filename = "shared.json"

        # When: Multiple concurrent operations
        async def write_operation(value):
            async with artifact_manager._get_or_create_lock(task_id):
                await artifact_manager.save_artifact(
                    task_id, filename, {"value": value}
                )
                await asyncio.sleep(0.01)  # Simulate some processing
                return value

        # Run multiple writes concurrently
        write_tasks = [write_operation(i) for i in range(10)]
        results = await asyncio.gather(*write_tasks)

        # Then: All operations should complete
        assert len(results) == 10
        assert set(results) == set(range(10))

        # Final content should be from one of the writes (last one to complete)
        final_content = await artifact_manager.read_artifact_async(task_id, filename)
        assert isinstance(final_content, dict)
        assert "value" in final_content
        assert final_content["value"] in range(10)
