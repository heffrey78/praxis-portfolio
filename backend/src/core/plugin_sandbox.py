"""Plugin security sandbox implementation.

This module provides a security sandbox for plugin execution with capability-based
access control, resource monitoring, and comprehensive audit logging.
"""

import asyncio
import contextlib
import os
import resource
import sys
import time
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Callable, Dict, Generator, List, Optional, Set

from src.core.plugin_manifest import PluginCapability as Capability


class CapabilityViolationError(Exception):
    """Raised when a plugin attempts an action without required capability."""

    def __init__(self, capability: str, action: str, plugin_name: str):
        self.capability = capability
        self.action = action
        self.plugin_name = plugin_name
        super().__init__(
            f"Plugin '{plugin_name}' attempted '{action}' without capability '{capability}'"
        )


class ResourceLimitExceededError(Exception):
    """Raised when a plugin exceeds resource limits."""

    def __init__(self, resource_type: str, limit: Any, current: Any, plugin_name: str):
        self.resource_type = resource_type
        self.limit = limit
        self.current = current
        self.plugin_name = plugin_name
        super().__init__(
            f"Plugin '{plugin_name}' exceeded {resource_type} limit: {current} > {limit}"
        )


class AuditLog:
    """Represents a security audit log entry."""

    def __init__(
        self,
        timestamp: datetime,
        plugin_name: str,
        action: str,
        capability: Optional[str] = None,
        allowed: bool = True,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.timestamp = timestamp
        self.plugin_name = plugin_name
        self.action = action
        self.capability = capability
        self.allowed = allowed
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "plugin_name": self.plugin_name,
            "action": self.action,
            "capability": self.capability,
            "allowed": self.allowed,
            "details": self.details,
        }


class ResourceMonitor:
    """Monitors and enforces resource usage limits."""

    def __init__(
        self,
        max_memory_mb: Optional[int] = None,
        max_cpu_seconds: Optional[float] = None,
        max_wall_time_seconds: Optional[float] = None,
    ):
        self.max_memory_mb = max_memory_mb
        self.max_cpu_seconds = max_cpu_seconds
        self.max_wall_time_seconds = max_wall_time_seconds
        self._start_time: Optional[float] = None
        self._start_cpu_time: Optional[float] = None

    def start(self) -> None:
        """Start resource monitoring."""
        self._start_time = time.time()
        self._start_cpu_time = time.process_time()

    def check_limits(self, plugin_name: str) -> None:
        """Check if any resource limits have been exceeded."""
        if self._start_time is None:
            return

        # Check wall time
        if self.max_wall_time_seconds:
            elapsed = time.time() - self._start_time
            if elapsed > self.max_wall_time_seconds:
                raise ResourceLimitExceededError(
                    "wall_time", self.max_wall_time_seconds, elapsed, plugin_name
                )

        # Check CPU time
        if self.max_cpu_seconds and self._start_cpu_time is not None:
            cpu_elapsed = time.process_time() - self._start_cpu_time
            if cpu_elapsed > self.max_cpu_seconds:
                raise ResourceLimitExceededError(
                    "cpu_time", self.max_cpu_seconds, cpu_elapsed, plugin_name
                )

        # Check memory (RSS)
        if self.max_memory_mb and hasattr(resource, "getrusage"):
            usage = resource.getrusage(resource.RUSAGE_SELF)
            memory_mb = usage.ru_maxrss / 1024  # Convert KB to MB on Linux
            if sys.platform == "darwin":
                memory_mb = usage.ru_maxrss / 1024 / 1024  # macOS reports in bytes

            if memory_mb > self.max_memory_mb:
                raise ResourceLimitExceededError(
                    "memory", self.max_memory_mb, memory_mb, plugin_name
                )


class PluginSandbox:
    """Security sandbox for plugin execution.

    Provides capability-based access control, resource monitoring,
    and comprehensive audit logging for plugin execution.
    """

    def __init__(
        self,
        plugin_name: str,
        capabilities: Set[str],
        resource_monitor: Optional[ResourceMonitor] = None,
        audit_callback: Optional[Callable[[AuditLog], None]] = None,
    ):
        """Initialize plugin sandbox.

        Args:
            plugin_name: Name of plugin being sandboxed
            capabilities: Set of allowed capability names
            resource_monitor: Optional resource monitor
            audit_callback: Optional callback for audit logs
        """
        self.plugin_name = plugin_name
        self.capabilities = capabilities
        self.resource_monitor = resource_monitor or ResourceMonitor()
        self.audit_callback = audit_callback
        self._audit_logs: List[AuditLog] = []
        self._original_functions: Dict[str, Any] = {}
        self._is_active = False

    def _audit_log(
        self,
        action: str,
        capability: Optional[str] = None,
        allowed: bool = True,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Create an audit log entry."""
        log = AuditLog(
            timestamp=datetime.now(timezone.utc),
            plugin_name=self.plugin_name,
            action=action,
            capability=capability,
            allowed=allowed,
            details=details,
        )
        self._audit_logs.append(log)

        if self.audit_callback:
            self.audit_callback(log)

    def _check_capability(self, capability: str, action: str) -> None:
        """Check if plugin has required capability."""
        if capability not in self.capabilities:
            self._audit_log(action, capability, allowed=False)
            raise CapabilityViolationError(capability, action, self.plugin_name)

        self._audit_log(action, capability, allowed=True)

    def _wrap_file_operations(self) -> None:
        """Wrap file operations to enforce filesystem capabilities."""
        import builtins

        original_open = builtins.open

        def wrapped_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
            # Determine required capability based on mode
            if "w" in mode or "a" in mode or "x" in mode:
                self._check_capability("filesystem.write", f"open({file}, {mode})")
            else:
                self._check_capability("filesystem.read", f"open({file}, {mode})")

            return original_open(file, mode, *args, **kwargs)

        self._original_functions["open"] = original_open
        builtins.open = wrapped_open  # type: ignore[assignment]

        # Wrap pathlib.Path.open
        if "Path.open" not in self._original_functions:
            original_path_open = Path.open

            def wrapped_path_open(
                self: Path, mode: str = "r", *args: Any, **kwargs: Any
            ) -> Any:
                # Determine required capability based on mode
                if "w" in mode or "a" in mode or "x" in mode:
                    sandbox._check_capability(
                        "filesystem.write", f"Path.open({self}, {mode})"
                    )
                else:
                    sandbox._check_capability(
                        "filesystem.read", f"Path.open({self}, {mode})"
                    )

                return original_path_open(self, mode, *args, **kwargs)

            # Store reference to current sandbox instance
            sandbox = self
            self._original_functions["Path.open"] = original_path_open
            Path.open = wrapped_path_open  # type: ignore[assignment]

        # Wrap os.path operations
        if "os.listdir" not in self._original_functions:
            original_listdir = os.listdir

            def wrapped_listdir(path: Any = ".") -> List[str]:
                self._check_capability("filesystem.read", f"os.listdir({path})")
                return original_listdir(path)

            self._original_functions["os.listdir"] = original_listdir
            os.listdir = wrapped_listdir  # type: ignore[assignment]

    def _wrap_network_operations(self) -> None:
        """Wrap network operations to enforce network capabilities."""
        import socket

        if "socket.socket" not in self._original_functions:
            original_socket = socket.socket

            def wrapped_socket(*args: Any, **kwargs: Any) -> Any:
                self._check_capability("network.socket", "socket.socket()")
                return original_socket(*args, **kwargs)

            self._original_functions["socket.socket"] = original_socket
            socket.socket = wrapped_socket  # type: ignore[misc,assignment]

        # Wrap urllib for HTTP
        try:
            import urllib.request

            if "urllib.request.urlopen" not in self._original_functions:
                original_urlopen = urllib.request.urlopen

                def wrapped_urlopen(url: str, *args: Any, **kwargs: Any) -> Any:
                    self._check_capability(
                        "network.http", f"urllib.request.urlopen({url})"
                    )
                    return original_urlopen(url, *args, **kwargs)

                self._original_functions["urllib.request.urlopen"] = original_urlopen
                urllib.request.urlopen = wrapped_urlopen  # type: ignore[assignment]
        except ImportError:
            pass

    def _wrap_subprocess_operations(self) -> None:
        """Wrap subprocess operations to enforce system capabilities."""
        import subprocess  # nosec B404 - Importing to wrap/sandbox subprocess operations

        # Wrap subprocess.run
        if "subprocess.run" not in self._original_functions:
            original_run = subprocess.run

            def wrapped_run(*args: Any, **kwargs: Any) -> Any:
                self._check_capability("system.subprocess", f"subprocess.run({args})")
                return original_run(*args, **kwargs)

            self._original_functions["subprocess.run"] = original_run
            subprocess.run = wrapped_run

        # Wrap subprocess.Popen
        if "subprocess.Popen" not in self._original_functions:
            original_popen = subprocess.Popen

            def wrapped_popen(*args: Any, **kwargs: Any) -> Any:
                self._check_capability("system.subprocess", f"subprocess.Popen({args})")
                return original_popen(*args, **kwargs)

            self._original_functions["subprocess.Popen"] = original_popen
            subprocess.Popen = wrapped_popen  # type: ignore[misc,assignment]

    def _wrap_environment_operations(self) -> None:
        """Wrap environment variable operations."""
        # Wrap os.environ access
        if "os.getenv" not in self._original_functions:
            original_getenv = os.getenv

            def wrapped_getenv(key: str, default: Any = None) -> Any:
                # Allow certain internal environment variables without capability check
                # These are needed for Python/library internals
                allowed_internal_vars = {
                    "PYDANTIC_VALIDATE_CORE_SCHEMAS",
                    "PYDANTIC_DISABLE_PLUGINS",
                    "PYDANTIC_PLUGINS",
                    "PYTHONPATH",
                    "PATH",
                    "__PYVENV_LAUNCHER__",
                    "VIRTUAL_ENV",
                    "PYTHONHOME",
                    "PYTHONDONTWRITEBYTECODE",
                    "PYTHONUNBUFFERED",
                }

                if key not in allowed_internal_vars:
                    self._check_capability("environment.read", f"os.getenv({key})")

                return original_getenv(key, default)

            self._original_functions["os.getenv"] = original_getenv
            os.getenv = wrapped_getenv

    def _restore_functions(self) -> None:
        """Restore original functions after sandbox exit."""
        import builtins

        for name, func in self._original_functions.items():
            if name == "open":
                builtins.open = func
            elif name == "Path.open":
                from pathlib import Path

                Path.open = func  # type: ignore[method-assign]
            elif name.startswith("os."):
                attr_name = name.split(".", 1)[1]
                setattr(os, attr_name, func)
            elif name.startswith("socket."):
                import socket

                attr_name = name.split(".", 1)[1]
                setattr(socket, attr_name, func)
            elif name.startswith("urllib.request."):
                import urllib.request

                attr_name = name.split(".", 2)[2]
                setattr(urllib.request, attr_name, func)
            elif name.startswith("subprocess."):
                import subprocess  # nosec B404 - Restoring sandboxed subprocess functions

                attr_name = name.split(".", 1)[1]
                setattr(subprocess, attr_name, func)

        self._original_functions.clear()

    def activate(self) -> None:
        """Activate the sandbox."""
        if self._is_active:
            return

        self._is_active = True
        self.resource_monitor.start()

        # Apply capability-based restrictions
        self._wrap_file_operations()
        self._wrap_network_operations()
        self._wrap_subprocess_operations()
        self._wrap_environment_operations()

        self._audit_log(
            "sandbox_activated", details={"capabilities": list(self.capabilities)}
        )

    def deactivate(self) -> None:
        """Deactivate the sandbox."""
        if not self._is_active:
            return

        self._is_active = False
        self._restore_functions()

        self._audit_log("sandbox_deactivated")

    @contextmanager
    def enforce(self) -> Generator["PluginSandbox", None, None]:
        """Context manager for sandbox enforcement."""
        self.activate()
        try:
            yield self
        finally:
            self.deactivate()

    @asynccontextmanager
    async def enforce_async(self) -> AsyncGenerator["PluginSandbox", None]:
        """Async context manager for sandbox enforcement."""
        self.activate()
        try:
            # Create a task to periodically check resource limits
            async def monitor_resources() -> None:
                while self._is_active:
                    try:
                        self.resource_monitor.check_limits(self.plugin_name)
                        await asyncio.sleep(0.1)  # Check every 100ms
                    except Exception:
                        break

            monitor_task = asyncio.create_task(monitor_resources())

            try:
                yield self
            finally:
                monitor_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await monitor_task
        finally:
            self.deactivate()

    def get_audit_logs(self) -> List[AuditLog]:
        """Get all audit logs from this sandbox session."""
        return self._audit_logs.copy()

    def check_resource_limits(self) -> None:
        """Manually check resource limits."""
        if self._is_active:
            self.resource_monitor.check_limits(self.plugin_name)


class SandboxFactory:
    """Factory for creating plugin sandboxes with consistent configuration."""

    def __init__(
        self,
        default_resource_limits: Optional[Dict[str, Any]] = None,
        audit_callback: Optional[Callable[[AuditLog], None]] = None,
    ):
        """Initialize sandbox factory.

        Args:
            default_resource_limits: Default resource limits for all sandboxes
            audit_callback: Global audit callback
        """
        self.default_resource_limits = default_resource_limits or {}
        self.audit_callback = audit_callback

    def create_sandbox(
        self,
        plugin_name: str,
        capabilities: List[Capability],
        resource_limits: Optional[Dict[str, Any]] = None,
    ) -> PluginSandbox:
        """Create a new plugin sandbox.

        Args:
            plugin_name: Name of plugin
            capabilities: List of capability objects
            resource_limits: Optional resource limit overrides

        Returns:
            Configured plugin sandbox
        """
        # Extract capability names
        capability_names = {cap.name for cap in capabilities}

        # Merge resource limits
        limits = {**self.default_resource_limits}
        if resource_limits:
            limits.update(resource_limits)

        # Create resource monitor
        resource_monitor = ResourceMonitor(
            max_memory_mb=limits.get("max_memory_mb"),
            max_cpu_seconds=limits.get("max_cpu_seconds"),
            max_wall_time_seconds=limits.get("max_wall_time_seconds"),
        )

        return PluginSandbox(
            plugin_name=plugin_name,
            capabilities=capability_names,
            resource_monitor=resource_monitor,
            audit_callback=self.audit_callback,
        )
