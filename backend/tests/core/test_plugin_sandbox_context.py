"""Tests for the context manager-based plugin sandbox."""

import asyncio
import builtins
import contextlib
import os
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

from src.core.plugin_sandbox_context import (
    CompositePatcher,
    PatchContext,
    PluginSandboxContext,
)
from src.core.sandbox_types import (
    CapabilityViolationError,
    ResourceLimitExceededError,
    ResourceMonitor,
)


class TestPatchContext:
    """Test the PatchContext class."""

    def test_patch_and_restore(self):
        """Test that PatchContext correctly patches and restores."""

        # Create a test object
        class TestObj:
            value = "original"

        # Apply patch
        with PatchContext(TestObj, "value", "patched"):
            assert TestObj.value == "patched"

        # Verify restoration
        assert TestObj.value == "original"

    def test_patch_with_exception(self):
        """Test that patch is restored even with exception."""

        class TestObj:
            value = "original"

        try:
            with PatchContext(TestObj, "value", "patched"):
                assert TestObj.value == "patched"
                raise ValueError("Test error")
        except ValueError:
            pass

        # Verify restoration even after exception
        assert TestObj.value == "original"

    def test_nested_patches(self):
        """Test nested patch contexts."""

        class TestObj:
            value1 = "original1"
            value2 = "original2"

        with PatchContext(TestObj, "value1", "patched1"):
            assert TestObj.value1 == "patched1"
            assert TestObj.value2 == "original2"

            with PatchContext(TestObj, "value2", "patched2"):
                assert TestObj.value1 == "patched1"
                assert TestObj.value2 == "patched2"

            assert TestObj.value1 == "patched1"
            assert TestObj.value2 == "original2"

        assert TestObj.value1 == "original1"
        assert TestObj.value2 == "original2"


class TestCompositePatcher:
    """Test the CompositePatcher class."""

    def test_multiple_patches(self):
        """Test applying multiple patches atomically."""

        class TestObj:
            value1 = "original1"
            value2 = "original2"
            value3 = "original3"

        patches = [
            PatchContext(TestObj, "value1", "patched1"),
            PatchContext(TestObj, "value2", "patched2"),
            PatchContext(TestObj, "value3", "patched3"),
        ]

        with CompositePatcher(patches):
            assert TestObj.value1 == "patched1"
            assert TestObj.value2 == "patched2"
            assert TestObj.value3 == "patched3"

        # All should be restored
        assert TestObj.value1 == "original1"
        assert TestObj.value2 == "original2"
        assert TestObj.value3 == "original3"

    def test_partial_failure_restoration(self):
        """Test that patches are properly managed even with exceptions."""

        class TestObj:
            value1 = "original1"
            value2 = "original2"

        # Test that exceptions during context properly restore
        patches = [
            PatchContext(TestObj, "value1", "patched1"),
            PatchContext(TestObj, "value2", "patched2"),
        ]

        try:
            with CompositePatcher(patches):
                assert TestObj.value1 == "patched1"
                assert TestObj.value2 == "patched2"
                raise ValueError("Test error during context")
        except ValueError:
            pass

        # All patches should be restored
        assert TestObj.value1 == "original1"
        assert TestObj.value2 == "original2"


class TestPluginSandboxContext:
    """Test the PluginSandboxContext class."""

    def test_capabilities_validation(self):
        """Test that capabilities parameter is properly validated."""
        # Valid capabilities
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read", "network.http"},
        )
        assert sandbox.capabilities == {"filesystem.read", "network.http"}

        # Invalid type - list instead of set
        with pytest.raises(TypeError, match="capabilities must be a set"):
            PluginSandboxContext(
                plugin_name="test_plugin",
                capabilities=["filesystem.read"],  # Should be a set
            )

        # Invalid type - string instead of set
        with pytest.raises(TypeError, match="capabilities must be a set"):
            PluginSandboxContext(
                plugin_name="test_plugin",
                capabilities="filesystem.read",  # Should be a set
            )

        # Invalid capability type - non-string in set
        with pytest.raises(TypeError, match="All capabilities must be strings"):
            PluginSandboxContext(
                plugin_name="test_plugin",
                capabilities={123, "filesystem.read"},  # Contains non-string
            )

    def test_file_read_capability(self):
        """Test file read capability enforcement."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},
        )

        # Create temp file outside sandbox
        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write("test content")
            temp_path = f.name

        try:
            with sandbox:
                # Reading should work
                path = Path(temp_path)
                with path.open("r") as f:
                    content = f.read()
                assert content == "test content"

                # Path operations should work
                content = path.read_text()
                assert content == "test content"
        finally:
            # Clean up outside sandbox
            Path(temp_path).unlink()

    def test_file_write_capability_denied(self):
        """Test file write capability denial."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},  # No write capability
        )

        with sandbox:
            # Writing should be denied
            with pytest.raises(CapabilityViolationError) as exc_info:
                Path("test.txt").open("w").close()

            assert exc_info.value.capability == "filesystem.write"
            assert "test_plugin" in str(exc_info.value)

    def test_network_capability(self):
        """Test network capability enforcement."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No capabilities
        )

        with sandbox:
            # Socket creation should be denied
            with pytest.raises(CapabilityViolationError) as exc_info:
                socket.socket()

            assert exc_info.value.capability == "network.socket"

            # HTTP requests should be denied
            with pytest.raises(CapabilityViolationError) as exc_info:
                urllib.request.urlopen("http://example.com")

            assert exc_info.value.capability == "network.http"

    def test_subprocess_capability(self):
        """Test subprocess capability enforcement."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No capabilities
        )

        with sandbox:
            # subprocess.run should be denied
            with pytest.raises(CapabilityViolationError) as exc_info:
                subprocess.run(["echo", "test"])

            assert exc_info.value.capability == "system.subprocess"

            # subprocess.Popen should be denied
            with pytest.raises(CapabilityViolationError) as exc_info:
                subprocess.Popen(["echo", "test"])

            assert exc_info.value.capability == "system.subprocess"

    def test_environment_variable_filtering(self):
        """Test smart environment variable filtering."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No capabilities
        )

        with sandbox:
            # Non-sensitive variables should be allowed
            os.getenv("PATH")  # Should not raise
            os.getenv("HOME")  # Should not raise

            # Sensitive variables should be denied
            with pytest.raises(CapabilityViolationError):
                os.getenv("SECRET_KEY")

            with pytest.raises(CapabilityViolationError):
                os.getenv("API_TOKEN")

            with pytest.raises(CapabilityViolationError):
                os.getenv("DB_PASSWORD")

    def test_audit_logging(self):
        """Test audit log generation."""
        audit_logs = []

        def audit_callback(log):
            audit_logs.append(log)

        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},
            audit_callback=audit_callback,
        )

        with sandbox:
            # Perform some operations
            os.listdir(".")  # Allowed

            with contextlib.suppress(CapabilityViolationError):
                Path("test.txt").open("w").close()  # Denied

        # Check audit logs
        logs = sandbox.get_audit_logs()
        assert len(logs) >= 3  # activation, listdir, write attempt, deactivation

        # Check activation log
        activation_logs = [log for log in logs if log.action == "sandbox_activated"]
        assert len(activation_logs) == 1
        assert activation_logs[0].allowed

        # Check denied operation
        denied_logs = [log for log in logs if not log.allowed]
        assert len(denied_logs) == 1
        assert "filesystem.write" in denied_logs[0].capability

    def test_concurrent_sandboxes_limitation(self):
        """Test that shows the limitation of nested sandboxes.

        This test documents that nested sandboxes are not supported.
        In production, sandboxes should not be nested.
        """
        sandbox1 = PluginSandboxContext(
            plugin_name="plugin1",
            capabilities={"filesystem.read"},
        )

        sandbox2 = PluginSandboxContext(
            plugin_name="plugin2",
            capabilities={"filesystem.write"},
        )

        # Original function references
        original_open = builtins.open

        with sandbox1, pytest.raises(CapabilityViolationError):
            # sandbox1 patches are active
            Path("test.txt").open("w").close()

            # Nested sandboxes are not supported - document this limitation
            # In production, only one sandbox should be active at a time

        # All patches should be restored
        assert builtins.open == original_open

    def test_sandboxes_in_sequence(self):
        """Test that sandboxes work correctly when used in sequence."""
        sandbox1 = PluginSandboxContext(
            plugin_name="plugin1",
            capabilities={"filesystem.read"},
        )

        sandbox2 = PluginSandboxContext(
            plugin_name="plugin2",
            capabilities={"filesystem.write"},
        )

        # Use sandbox1
        with sandbox1:
            # Can read but not write
            os.listdir(".")
            with pytest.raises(CapabilityViolationError):
                Path("test.txt").open("w").close()

        # Use sandbox2
        # Can write but might not be able to do other things
        with sandbox2, tempfile.NamedTemporaryFile(mode="w", delete=True) as f:
            f.write("test")  # Should work with write capability

    def test_restoration_after_error(self):
        """Test that patches are restored even after errors."""
        original_open = builtins.open
        original_socket = socket.socket

        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),
        )

        try:
            with sandbox:
                # Patches should be active
                assert builtins.open != original_open
                assert socket.socket != original_socket
                raise RuntimeError("Test error")
        except RuntimeError:
            pass

        # Patches should be restored
        assert builtins.open == original_open
        assert socket.socket == original_socket

    def test_resource_monitoring(self):
        """Test resource monitoring integration."""
        monitor = ResourceMonitor(
            max_wall_time_seconds=0.1,  # 100ms limit
        )

        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),
            resource_monitor=monitor,
        )

        with sandbox:
            # Should not raise immediately
            sandbox.check_resource_limits()

            # Wait past the limit
            import time

            time.sleep(0.2)

            # Should now raise
            with pytest.raises(ResourceLimitExceededError) as exc_info:
                sandbox.check_resource_limits()

            assert exc_info.value.resource_type == "wall_time"

    @pytest.mark.asyncio()
    async def test_async_context(self):
        """Test async context manager functionality."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},
        )

        async with sandbox.async_context():
            # Should be able to perform operations
            os.listdir(".")

            # Write should still be denied
            with pytest.raises(CapabilityViolationError):
                Path("test.txt").open("w").close()

        # Verify restoration
        logs = sandbox.get_audit_logs()
        deactivation_logs = [log for log in logs if log.action == "sandbox_deactivated"]
        assert len(deactivation_logs) == 1

    @pytest.mark.asyncio()
    async def test_async_resource_monitoring(self):
        """Test async resource monitoring."""
        monitor = ResourceMonitor(
            max_wall_time_seconds=0.1,  # 100ms limit
        )

        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),
            resource_monitor=monitor,
        )

        # The monitoring task checks every 100ms, so we need to ensure
        # we exceed the limit and give it time to detect
        start_time = time.time()
        try:
            async with sandbox.async_context():
                # Wait for the limit to be exceeded
                while time.time() - start_time < 0.25:  # Wait up to 250ms
                    await asyncio.sleep(0.05)
                # If we get here, the monitoring failed
                pytest.fail("Resource limit was not enforced")
        except ResourceLimitExceededError:
            # This is expected
            pass

    def test_pathlib_operations(self):
        """Test that pathlib operations are properly sandboxed."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},
        )

        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write("test content")
            temp_path = Path(f.name)

        try:
            with sandbox:
                # Reading should work
                content = temp_path.read_text()
                assert content == "test content"

                # Writing should be denied
                with pytest.raises(CapabilityViolationError):
                    temp_path.write_text("new content")

                # Opening for write should be denied
                with pytest.raises(CapabilityViolationError), temp_path.open("w") as f:
                    f.write("new content")
        finally:
            temp_path.unlink()

    def test_additional_file_operations(self):
        """Test additional file operations are properly sandboxed."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities={"filesystem.read"},
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.bin"
            test_file.write_bytes(b"binary content")

            with sandbox:
                # Read operations should work
                content = test_file.read_bytes()
                assert content == b"binary content"

                # Write operations should be denied
                with pytest.raises(CapabilityViolationError):
                    test_file.write_bytes(b"new content")

                # Directory operations should be denied
                with pytest.raises(CapabilityViolationError):
                    (Path(tmpdir) / "newdir").mkdir()

                with pytest.raises(CapabilityViolationError):
                    test_file.unlink()

                # OS-level operations should also be denied
                with pytest.raises(CapabilityViolationError):
                    Path(str(test_file)).unlink()

                with pytest.raises(CapabilityViolationError):
                    Path(str(Path(tmpdir) / "newdir2")).mkdir()

    def test_nested_sandbox_warning(self):
        """Test that nested sandboxes generate warnings."""
        sandbox1 = PluginSandboxContext(
            plugin_name="plugin1",
            capabilities={"filesystem.read"},
        )

        sandbox2 = PluginSandboxContext(
            plugin_name="plugin2",
            capabilities={"filesystem.write"},
        )

        with sandbox1:
            logs1 = sandbox1.get_audit_logs()

            with sandbox2:
                logs2 = sandbox2.get_audit_logs()

                # Check for nested warning
                nested_warnings = [
                    log for log in logs2 if log.action == "sandbox_nested_warning"
                ]
                assert len(nested_warnings) == 1
                assert nested_warnings[0].details["parent_sandbox"] == "plugin1"

    def test_thread_local_isolation(self):
        """Test that sandboxes are isolated per thread."""
        import threading

        results = {}
        errors = {}

        def thread_func(thread_id: int):
            try:
                sandbox = PluginSandboxContext(
                    plugin_name=f"plugin_{thread_id}",
                    capabilities={"filesystem.read"} if thread_id % 2 == 0 else set(),
                )

                with sandbox:
                    # Try to read a file
                    try:
                        with tempfile.NamedTemporaryFile() as f:
                            Path(f.name).read_text()
                        results[thread_id] = "read_success"
                    except CapabilityViolationError:
                        results[thread_id] = "read_denied"
            except Exception as e:
                errors[thread_id] = str(e)

        # Run multiple threads
        threads = []
        for i in range(4):
            t = threading.Thread(target=thread_func, args=(i,))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        # Check results
        assert len(errors) == 0, f"Thread errors: {errors}"
        assert results[0] == "read_success"  # Even thread IDs have read capability
        assert results[1] == "read_denied"  # Odd thread IDs don't
        assert results[2] == "read_success"
        assert results[3] == "read_denied"

    def test_comprehensive_network_operations(self):
        """Test comprehensive network operation sandboxing."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No network capabilities
        )

        with sandbox:
            # All network operations should be denied
            with pytest.raises(CapabilityViolationError):
                socket.create_connection(("example.com", 80))

            with pytest.raises(CapabilityViolationError):
                urllib.request.urlretrieve("http://example.com")

    def test_subprocess_variations(self):
        """Test various subprocess operations are sandboxed."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No subprocess capabilities
        )

        with sandbox:
            # All subprocess operations should be denied
            with pytest.raises(CapabilityViolationError):
                subprocess.call(["echo", "test"])

            with pytest.raises(CapabilityViolationError):
                subprocess.check_call(["echo", "test"])

            with pytest.raises(CapabilityViolationError):
                subprocess.check_output(["echo", "test"])

    def test_environment_operations(self):
        """Test environment variable operations."""
        sandbox = PluginSandboxContext(
            plugin_name="test_plugin",
            capabilities=set(),  # No environment capabilities
        )

        with sandbox:
            # Non-sensitive reads should work
            os.getenv("PATH")

            # Sensitive reads should be denied
            with pytest.raises(CapabilityViolationError):
                os.getenv("AWS_SECRET_ACCESS_KEY")

            # Writes should be denied if putenv exists
            if hasattr(os, "putenv"):
                with pytest.raises(CapabilityViolationError):
                    os.putenv("TEST_VAR", "value")

    @pytest.mark.asyncio()
    async def test_overlapping_sandboxes(self):
        """Test that overlapping sandboxes work correctly (with warnings)."""
        sandbox1 = PluginSandboxContext(
            plugin_name="plugin1",
            capabilities={"filesystem.read"},
        )
        sandbox2 = PluginSandboxContext(
            plugin_name="plugin2",
            capabilities={"filesystem.write"},
        )

        # Track audit logs to check for nested warning
        audit_logs1: list = []
        audit_logs2: list = []

        def audit_callback1(log):
            audit_logs1.append(log)

        def audit_callback2(log):
            audit_logs2.append(log)

        sandbox1.audit_callback = audit_callback1
        sandbox2.audit_callback = audit_callback2

        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.txt"
            test_file.write_text("original")

            # Enter first sandbox - read allowed, write denied
            with sandbox1:
                # Can read
                content = test_file.read_text()
                assert content == "original"

                # Cannot write
                with pytest.raises(CapabilityViolationError):
                    test_file.write_text("modified")

                # Enter second sandbox - this should generate a warning
                with sandbox2:
                    # In the nested sandbox, write should work but read should fail
                    # (if we had true isolation, which we don't yet)
                    # For now, we just verify the warning is generated

                    # Check that we got a nested sandbox warning
                    warning_logs = [
                        log
                        for log in audit_logs2
                        if log.action == "sandbox_nested_warning"
                    ]
                    assert len(warning_logs) > 0
                    assert warning_logs[0].details["parent_sandbox"] == "plugin1"

                    # The second sandbox's capabilities take precedence
                    test_file.write_text("modified")

                    # Read should fail because second sandbox doesn't have read capability
                    with pytest.raises(CapabilityViolationError):
                        content = test_file.read_text()

                # Back in first sandbox - should revert to first sandbox's rules
                # But due to global patching, the behavior is unpredictable
                # This test documents current behavior, not ideal behavior
