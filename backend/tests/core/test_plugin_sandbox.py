"""Tests for plugin security sandbox."""

import asyncio
import os
import socket
import subprocess
import tempfile
import time
import urllib.request
from typing import Any, List

import pytest

from src.core.plugin_capability_enforcer import (
    CapabilityEnforcer,
    get_method_capabilities,
    requires_capability,
    validate_plugin_capabilities,
)
from src.core.plugin_manifest import PluginCapability as Capability
from src.core.plugin_sandbox import (
    AuditLog,
    CapabilityViolationError,
    PluginSandbox,
    ResourceLimitExceededError,
    ResourceMonitor,
    SandboxFactory,
)
from src.plugins.plugin_base import PluginBase


class TestResourceMonitor:
    """Test resource monitoring functionality."""

    def test_init(self):
        """Test resource monitor initialization."""
        monitor = ResourceMonitor(
            max_memory_mb=100, max_cpu_seconds=5.0, max_wall_time_seconds=10.0
        )

        assert monitor.max_memory_mb == 100
        assert monitor.max_cpu_seconds == 5.0
        assert monitor.max_wall_time_seconds == 10.0

    def test_wall_time_limit(self):
        """Test wall time limit enforcement."""
        monitor = ResourceMonitor(max_wall_time_seconds=0.1)
        monitor.start()

        # Should not raise immediately
        monitor.check_limits("test-plugin")

        # Wait for limit to be exceeded
        time.sleep(0.15)

        with pytest.raises(ResourceLimitExceededError) as exc_info:
            monitor.check_limits("test-plugin")

        assert exc_info.value.resource_type == "wall_time"
        assert exc_info.value.plugin_name == "test-plugin"

    def test_cpu_time_limit(self):
        """Test CPU time limit enforcement."""
        monitor = ResourceMonitor(max_cpu_seconds=0.05)
        monitor.start()

        # Burn some CPU
        start = time.process_time()
        while time.process_time() - start < 0.1:
            _ = sum(i * i for i in range(1000))

        with pytest.raises(ResourceLimitExceededError) as exc_info:
            monitor.check_limits("test-plugin")

        assert exc_info.value.resource_type == "cpu_time"

    def test_no_limits(self):
        """Test monitor with no limits set."""
        monitor = ResourceMonitor()
        monitor.start()

        # Should never raise
        monitor.check_limits("test-plugin")
        time.sleep(0.1)
        monitor.check_limits("test-plugin")


class TestPluginSandbox:
    """Test plugin sandbox functionality."""

    def test_init(self):
        """Test sandbox initialization."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities={"filesystem.read", "network.http"}
        )

        assert sandbox.plugin_name == "test-plugin"
        assert sandbox.capabilities == {"filesystem.read", "network.http"}
        assert not sandbox._is_active

    def test_capability_check(self):
        """Test capability checking."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities={"filesystem.read"}
        )

        # Should pass
        sandbox._check_capability("filesystem.read", "test action")

        # Should fail
        with pytest.raises(CapabilityViolationError) as exc_info:
            sandbox._check_capability("filesystem.write", "test action")

        assert exc_info.value.capability == "filesystem.write"
        assert exc_info.value.plugin_name == "test-plugin"

    def test_filesystem_read_capability(self):
        """Test filesystem read capability enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities={"filesystem.read"}
        )

        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write("test content")
            temp_path = f.name

        try:
            with sandbox.enforce():
                # Read should work
                with open(temp_path, "r") as f:
                    content = f.read()
                assert content == "test content"

                # Write should fail
                with pytest.raises(CapabilityViolationError):
                    with open(temp_path, "w") as f:
                        f.write("new content")
        finally:
            os.unlink(temp_path)

    def test_filesystem_write_capability(self):
        """Test filesystem write capability enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities={"filesystem.write"}
        )

        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            temp_path = f.name

        try:
            with sandbox.enforce():
                # Write should work
                with open(temp_path, "w") as f:
                    f.write("new content")

                # But read should fail (no read capability)
                with pytest.raises(CapabilityViolationError):
                    with open(temp_path, "r") as f:
                        _ = f.read()
        finally:
            os.unlink(temp_path)

    def test_network_socket_capability(self):
        """Test network socket capability enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin",
            capabilities=set(),  # No network capability
        )

        with sandbox.enforce():
            with pytest.raises(CapabilityViolationError):
                socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    def test_network_http_capability(self):
        """Test network HTTP capability enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin",
            capabilities=set(),  # No network capability
        )

        with sandbox.enforce():
            with pytest.raises(CapabilityViolationError):
                urllib.request.urlopen("http://example.com")

    def test_subprocess_capability(self):
        """Test subprocess capability enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin",
            capabilities=set(),  # No subprocess capability
        )

        with sandbox.enforce():
            with pytest.raises(CapabilityViolationError):
                subprocess.run(["echo", "test"])

            with pytest.raises(CapabilityViolationError):
                subprocess.Popen(["echo", "test"])

    def test_environment_capability(self):
        """Test environment variable capability enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin",
            capabilities=set(),  # No environment capability
        )

        with sandbox.enforce():
            with pytest.raises(CapabilityViolationError):
                os.getenv("MY_CUSTOM_VAR")  # Custom var not in allowed list

    def test_audit_logging(self):
        """Test audit log generation."""
        audit_logs: List[AuditLog] = []

        def audit_callback(log: AuditLog) -> None:
            audit_logs.append(log)

        sandbox = PluginSandbox(
            plugin_name="test-plugin",
            capabilities={"filesystem.read"},
            audit_callback=audit_callback,
        )

        with sandbox.enforce():
            # Successful capability check
            sandbox._check_capability("filesystem.read", "test read")

            # Failed capability check
            try:
                sandbox._check_capability("filesystem.write", "test write")
            except CapabilityViolationError:
                pass

        # Check audit logs
        logs = sandbox.get_audit_logs()
        assert len(logs) >= 3  # activate + 2 checks + deactivate

        # Check activation log
        assert any(log.action == "sandbox_activated" for log in logs)

        # Check capability logs
        read_logs = [log for log in logs if log.action == "test read"]
        assert len(read_logs) == 1
        assert read_logs[0].allowed is True
        assert read_logs[0].capability == "filesystem.read"

        write_logs = [log for log in logs if log.action == "test write"]
        assert len(write_logs) == 1
        assert write_logs[0].allowed is False
        assert write_logs[0].capability == "filesystem.write"

    def test_resource_limit_enforcement(self):
        """Test resource limit enforcement in sandbox."""
        monitor = ResourceMonitor(max_wall_time_seconds=0.1)
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities=set(), resource_monitor=monitor
        )

        with sandbox.enforce():
            time.sleep(0.15)

            with pytest.raises(ResourceLimitExceededError):
                sandbox.check_resource_limits()

    @pytest.mark.asyncio()
    async def test_async_sandbox_enforcement(self):
        """Test async sandbox enforcement."""
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities={"filesystem.read"}
        )

        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write("test content")
            temp_path = f.name

        try:
            async with sandbox.enforce_async():
                # Read should work
                with open(temp_path, "r") as f:
                    content = f.read()
                assert content == "test content"

                # Write should fail
                with pytest.raises(CapabilityViolationError):
                    with open(temp_path, "w") as f:
                        f.write("new content")
        finally:
            os.unlink(temp_path)

    @pytest.mark.asyncio()
    async def test_async_resource_monitoring(self):
        """Test resource monitoring in async context."""
        monitor = ResourceMonitor(max_wall_time_seconds=0.2)
        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities=set(), resource_monitor=monitor
        )

        async with sandbox.enforce_async():
            # Should work initially
            await asyncio.sleep(0.05)

            # Wait for limit
            await asyncio.sleep(0.2)

            # The monitor task should have detected the violation
            # and raised it during the context exit


class TestCapabilityEnforcer:
    """Test capability enforcer functionality."""

    def test_init(self):
        """Test enforcer initialization."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"cap1", "cap2"}
        )

        assert enforcer.plugin_name == "test-plugin"
        assert enforcer.granted_capabilities == {"cap1", "cap2"}

    def test_has_capability(self):
        """Test capability checking."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"cap1", "cap2"}
        )

        assert enforcer.has_capability("cap1")
        assert enforcer.has_capability("cap2")
        assert not enforcer.has_capability("cap3")

    def test_check_capability(self):
        """Test capability enforcement."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"cap1"}
        )

        # Should pass
        enforcer.check_capability("cap1")

        # Should fail
        with pytest.raises(CapabilityViolationError) as exc_info:
            enforcer.check_capability("cap2", "test action")

        assert exc_info.value.capability == "cap2"
        assert "test action" in str(exc_info.value)

    def test_require_capability_decorator(self):
        """Test single capability decorator."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"read"}
        )

        @enforcer.require_capability("read")
        def read_file():
            return "content"

        @enforcer.require_capability("write")
        def write_file():
            return "written"

        # Should work
        assert read_file() == "content"

        # Should fail
        with pytest.raises(CapabilityViolationError):
            write_file()

    def test_require_capability_decorator_async(self):
        """Test async capability decorator."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"read"}
        )

        @enforcer.require_capability("read")
        async def read_file():
            return "content"

        @enforcer.require_capability("write")
        async def write_file():
            return "written"

        # Should work
        assert asyncio.run(read_file()) == "content"

        # Should fail
        with pytest.raises(CapabilityViolationError):
            asyncio.run(write_file())

    def test_require_any_capability_decorator(self):
        """Test any capability decorator."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"read"}
        )

        @enforcer.require_any_capability(["read", "write"])
        def access_file():
            return "accessed"

        @enforcer.require_any_capability(["admin", "superuser"])
        def admin_action():
            return "admin"

        # Should work (has read)
        assert access_file() == "accessed"

        # Should fail (has neither admin nor superuser)
        with pytest.raises(CapabilityViolationError):
            admin_action()

    def test_require_all_capabilities_decorator(self):
        """Test all capabilities decorator."""
        enforcer = CapabilityEnforcer(
            plugin_name="test-plugin", granted_capabilities={"read", "write"}
        )

        @enforcer.require_all_capabilities(["read", "write"])
        def full_access():
            return "full"

        @enforcer.require_all_capabilities(["read", "write", "delete"])
        def admin_access():
            return "admin"

        # Should work (has both)
        assert full_access() == "full"

        # Should fail (missing delete)
        with pytest.raises(CapabilityViolationError):
            admin_access()

    def test_from_capabilities(self):
        """Test creating enforcer from capability objects."""
        caps = [
            Capability(name="read", description="Read files"),
            Capability(name="write", description="Write files"),
        ]

        enforcer = CapabilityEnforcer.from_capabilities("test-plugin", caps)

        assert enforcer.plugin_name == "test-plugin"
        assert enforcer.granted_capabilities == {"read", "write"}


class TestPluginCapabilityHelpers:
    """Test plugin capability helper functions."""

    def test_requires_capability_decorator(self):
        """Test the requires_capability decorator."""

        class TestPlugin:
            @requires_capability("filesystem.read")
            def read_file(self):
                return "content"

            @requires_capability(["network.http", "network.https"])
            def fetch_url(self):
                return "data"

        plugin = TestPlugin()

        # Check stored requirements
        assert hasattr(plugin.read_file, "_required_capabilities")
        assert plugin.read_file._required_capabilities == {"filesystem.read"}

        assert hasattr(plugin.fetch_url, "_required_capabilities")
        assert plugin.fetch_url._required_capabilities == {
            "network.http",
            "network.https",
        }

    def test_get_method_capabilities(self):
        """Test extracting method capabilities."""

        class TestPlugin:
            @requires_capability("filesystem.read")
            def read_file(self):
                pass

            @requires_capability(["network.http", "network.https"])
            def fetch_url(self):
                pass

            def no_requirements(self):
                pass

        plugin = TestPlugin()
        capabilities = get_method_capabilities(plugin)

        assert "read_file" in capabilities
        assert capabilities["read_file"] == {"filesystem.read"}

        assert "fetch_url" in capabilities
        assert capabilities["fetch_url"] == {"network.http", "network.https"}

        assert "no_requirements" not in capabilities

    def test_validate_plugin_capabilities(self):
        """Test plugin capability validation."""

        class TestPlugin:
            @requires_capability("filesystem.read")
            def read_file(self):
                pass

            @requires_capability("network.http")
            def fetch_url(self):
                pass

        # All capabilities granted
        missing = validate_plugin_capabilities(
            TestPlugin, {"filesystem.read", "network.http"}
        )
        assert missing == []

        # Missing network capability
        missing = validate_plugin_capabilities(TestPlugin, {"filesystem.read"})
        assert len(missing) == 1
        assert "fetch_url requires network.http" in missing[0]


class TestSandboxFactory:
    """Test sandbox factory functionality."""

    def test_init(self):
        """Test factory initialization."""
        factory = SandboxFactory(
            default_resource_limits={"max_memory_mb": 100, "max_cpu_seconds": 5.0}
        )

        assert factory.default_resource_limits["max_memory_mb"] == 100
        assert factory.default_resource_limits["max_cpu_seconds"] == 5.0

    def test_create_sandbox(self):
        """Test sandbox creation."""
        factory = SandboxFactory(
            default_resource_limits={"max_memory_mb": 100, "max_cpu_seconds": 5.0}
        )

        caps = [
            Capability(name="filesystem.read", description="Read files"),
            Capability(name="network.http", description="HTTP access"),
        ]

        sandbox = factory.create_sandbox(plugin_name="test-plugin", capabilities=caps)

        assert sandbox.plugin_name == "test-plugin"
        assert sandbox.capabilities == {"filesystem.read", "network.http"}
        assert sandbox.resource_monitor.max_memory_mb == 100
        assert sandbox.resource_monitor.max_cpu_seconds == 5.0

    def test_create_sandbox_with_overrides(self):
        """Test sandbox creation with resource limit overrides."""
        factory = SandboxFactory(
            default_resource_limits={"max_memory_mb": 100, "max_cpu_seconds": 5.0}
        )

        caps = [Capability(name="filesystem.read", description="Read files")]

        sandbox = factory.create_sandbox(
            plugin_name="test-plugin",
            capabilities=caps,
            resource_limits={
                "max_memory_mb": 200,  # Override
                "max_wall_time_seconds": 10.0,  # New limit
            },
        )

        assert sandbox.resource_monitor.max_memory_mb == 200
        assert sandbox.resource_monitor.max_cpu_seconds == 5.0  # From default
        assert sandbox.resource_monitor.max_wall_time_seconds == 10.0

    def test_audit_callback_propagation(self):
        """Test that audit callback is propagated to sandboxes."""
        audit_logs: List[AuditLog] = []

        def audit_callback(log: AuditLog) -> None:
            audit_logs.append(log)

        factory = SandboxFactory(audit_callback=audit_callback)

        caps = [Capability(name="filesystem.read", description="Read files")]
        sandbox = factory.create_sandbox("test-plugin", caps)

        # Activate sandbox to generate audit log
        sandbox.activate()
        sandbox.deactivate()

        # Check that audit callback was called
        assert len(audit_logs) >= 2  # activate + deactivate
        assert any(log.action == "sandbox_activated" for log in audit_logs)


class TestIntegration:
    """Integration tests for sandbox with real plugin."""

    def test_plugin_with_sandbox(self):
        """Test running a plugin within a sandbox."""

        class SamplePlugin(PluginBase):
            NAME = "sample-plugin"
            DESCRIPTION = "Sample plugin for testing"
            VERSION = "1.0.0"

            async def run(self, input_data: Any) -> Any:
                """Dummy run method."""
                return input_data

            @requires_capability("filesystem.read")
            def read_data(self, path: str) -> str:
                with open(path, "r") as f:
                    return f.read()

            @requires_capability("filesystem.write")
            def write_data(self, path: str, content: str) -> None:
                with open(path, "w") as f:
                    f.write(content)

        plugin = SamplePlugin()

        # Create sandbox with only read capability
        sandbox = PluginSandbox(
            plugin_name="sample-plugin", capabilities={"filesystem.read"}
        )

        with tempfile.NamedTemporaryFile(mode="w", delete=False) as f:
            f.write("test content")
            temp_path = f.name

        try:
            with sandbox.enforce():
                # Read should work
                content = plugin.read_data(temp_path)
                assert content == "test content"

                # Write should fail due to sandbox
                with pytest.raises(CapabilityViolationError):
                    plugin.write_data(temp_path, "new content")
        finally:
            os.unlink(temp_path)

    def test_sandbox_isolation(self):
        """Test that sandbox modifications don't leak."""
        import builtins

        original_open = builtins.open

        sandbox = PluginSandbox(
            plugin_name="test-plugin", capabilities={"filesystem.read"}
        )

        # Use sandbox
        with sandbox.enforce():
            # open should be wrapped
            assert builtins.open != original_open

        # After sandbox, open should be restored
        assert builtins.open == original_open
