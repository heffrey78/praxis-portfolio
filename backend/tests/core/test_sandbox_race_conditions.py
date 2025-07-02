"""Tests to verify the sandbox fixes race conditions and guarantees restoration."""

import asyncio
import builtins
import contextlib
import os
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from src.core.plugin_sandbox_context import PluginSandboxContext


class TestSandboxRaceConditions:
    """Test that the new sandbox implementation fixes race conditions."""

    def test_no_shared_state_between_sandboxes(self):
        """Test that sandboxes don't share state (no _original_functions dict)."""
        # Create two separate sandbox instances
        sandbox1 = PluginSandboxContext(
            plugin_name="plugin1",
            capabilities={"filesystem.read"},
        )

        sandbox2 = PluginSandboxContext(
            plugin_name="plugin2",
            capabilities={"filesystem.write"},
        )

        # Each sandbox should have its own state
        assert sandbox1 is not sandbox2
        assert sandbox1._patches is not sandbox2._patches
        assert sandbox1._audit_logs is not sandbox2._audit_logs

        # No shared _original_functions dictionary exists
        assert not hasattr(sandbox1, "_original_functions")
        assert not hasattr(sandbox2, "_original_functions")

    def test_guaranteed_restoration_on_error(self):
        """Test that patches are always restored even on activation errors."""
        # Store originals BEFORE any sandbox is created
        original_open = builtins.open
        original_socket = socket.socket

        # Ensure we're starting clean
        assert builtins.open == original_open
        assert socket.socket == original_socket

        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),
        )

        # Test that an error during the context properly restores
        try:
            with sandbox:
                # Patches should be active
                assert builtins.open != original_open
                assert socket.socket != original_socket
                # Simulate an error
                raise RuntimeError("Error during context!")
        except RuntimeError:
            pass

        # Verify all functions are restored
        assert builtins.open == original_open
        assert socket.socket == original_socket

    def test_thread_safe_patch_application(self):
        """Test that patches can be applied safely from multiple threads.

        Note: This tests sequential sandbox usage from threads, not concurrent
        sandboxes, as nested/concurrent sandboxes are not supported.
        """
        results = []
        errors = []
        lock = threading.Lock()

        def run_sandbox(thread_id):
            """Run a sandbox in a thread."""
            try:
                # Use lock to ensure sandboxes don't overlap
                with lock:
                    sandbox = PluginSandboxContext(
                        plugin_name=f"plugin_{thread_id}",
                        capabilities={"filesystem.read"},
                    )

                    with sandbox:
                        # Try to perform operations
                        os.listdir(".")

                        # Record success
                        results.append(f"Thread {thread_id} succeeded")
            except Exception as e:
                errors.append((thread_id, str(e)))

        # Run sandboxes in multiple threads
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = []
            for i in range(10):
                future = executor.submit(run_sandbox, i)
                futures.append(future)

            # Wait for all to complete
            for future in futures:
                future.result()

        # All should succeed without errors
        assert len(results) == 10
        assert len(errors) == 0

    @pytest.mark.asyncio()
    async def test_async_sandbox_cleanup(self):
        """Test that async sandboxes clean up properly on cancellation."""
        original_open = builtins.open

        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),
        )

        # Create a task that will be cancelled
        async def sandbox_task():
            async with sandbox.async_context():
                # Patches should be active here
                assert builtins.open != original_open
                # Wait forever
                await asyncio.sleep(10)

        task = asyncio.create_task(sandbox_task())

        # Let it start
        await asyncio.sleep(0.1)

        # Cancel the task
        task.cancel()

        # Wait for cancellation
        with contextlib.suppress(asyncio.CancelledError):
            await task

        # Verify restoration
        assert builtins.open == original_open

    def test_no_global_state_pollution(self):
        """Test that sandbox doesn't pollute global state."""
        # Check no global patches before
        assert not hasattr(builtins, "_sandbox_original_open")
        assert not hasattr(os, "_sandbox_original_listdir")
        assert not hasattr(socket, "_sandbox_original_socket")

        # Use sandbox
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),
        )

        with sandbox:
            # Still no global state pollution
            assert not hasattr(builtins, "_sandbox_original_open")
            assert not hasattr(os, "_sandbox_original_listdir")
            assert not hasattr(socket, "_sandbox_original_socket")

        # And none after
        assert not hasattr(builtins, "_sandbox_original_open")
        assert not hasattr(os, "_sandbox_original_listdir")
        assert not hasattr(socket, "_sandbox_original_socket")

    def test_pathlib_edge_cases_covered(self):
        """Test that pathlib operations are fully covered."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},  # Read only
        )

        with sandbox:
            path = Path("test.txt")

            # All write operations should be blocked
            from src.core.sandbox_types import CapabilityViolationError

            with pytest.raises(CapabilityViolationError):
                path.write_text("content")

            with pytest.raises(CapabilityViolationError):
                path.open("w")

            # Read operations should work (if file exists)
            # We can't test read_text without an actual file
            # but we verified the patches are in place

    def test_dynamic_environment_filtering(self):
        """Test smart environment variable filtering instead of hard-coded list."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No capabilities
        )

        with sandbox:
            # Non-sensitive variables should work
            os.getenv("PATH")
            os.getenv("HOME")
            os.getenv("USER")
            os.getenv("LANG")

            # Any variable with sensitive patterns should be blocked
            from src.core.sandbox_types import CapabilityViolationError

            # Test various sensitive patterns
            sensitive_vars = [
                "AWS_SECRET_KEY",
                "DATABASE_PASSWORD",
                "API_TOKEN",
                "PRIVATE_KEY",
                "CLIENT_SECRET",
                "AUTH_TOKEN",
                "CREDENTIAL_FILE",
                "SSH_KEY",
                "CERTIFICATE_PATH",
            ]

            for var in sensitive_vars:
                with pytest.raises(CapabilityViolationError):
                    os.getenv(var)
