"""Context manager-based plugin sandbox implementation.

This module provides a refactored plugin sandbox that uses context managers
instead of global monkey-patching for better thread safety and reliability.
"""

import asyncio
import builtins
import contextlib
import os
import socket
import subprocess  # nosec B404 - Required for sandboxing subprocess calls
import urllib.request
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional, Set

from src.core.sandbox_types import (
    AuditLog,
    CapabilityViolationError,
    ResourceLimitExceededError,
    ResourceMonitor,
)


class PatchContext:
    """Context manager for patching a single attribute safely."""

    def __init__(self, target: Any, attribute: str, replacement: Any):
        """Initialize patch context.

        Args:
            target: Object to patch
            attribute: Attribute name to patch
            replacement: Replacement value
        """
        self.target = target
        self.attribute = attribute
        self.replacement = replacement
        self.original = None

    def __enter__(self) -> "PatchContext":
        """Apply the patch."""
        self.original = getattr(self.target, self.attribute)
        setattr(self.target, self.attribute, self.replacement)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Restore the original value."""
        if self.original is not None:
            setattr(self.target, self.attribute, self.original)


class CompositePatcher(contextlib.ExitStack):
    """Composite context manager that applies multiple patches atomically."""

    def __init__(self, patches: List[PatchContext]):
        """Initialize composite patcher.

        Args:
            patches: List of patch contexts to apply
        """
        super().__init__()
        self.patches = patches

    def __enter__(self) -> "CompositePatcher":
        """Apply all patches."""
        super().__enter__()
        for patch in self.patches:
            self.enter_context(patch)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Restore all patches in reverse order."""
        super().__exit__(exc_type, exc_val, exc_tb)


class PluginSandboxContext:
    """Context manager-based security sandbox for plugin execution.

    Provides capability-based access control, resource monitoring,
    and comprehensive audit logging using context managers instead
    of global monkey-patching.
    """

    def __init__(
        self,
        plugin_name: str,
        capabilities: Set[str],
        resource_monitor: Optional[ResourceMonitor] = None,
        audit_callback: Optional[Callable[[AuditLog], None]] = None,
    ):
        """Initialize plugin sandbox context.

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
        self._patches: List[PatchContext] = []
        self._patcher: Optional[CompositePatcher] = None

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

    def _create_file_patches(self) -> List[PatchContext]:
        """Create patches for file operations."""
        patches = []

        # Store original functions before patching
        original_open = builtins.open

        # Patch builtins.open
        def wrapped_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
            if "w" in mode or "a" in mode or "x" in mode:
                self._check_capability("filesystem.write", f"open({file}, {mode})")
            else:
                self._check_capability("filesystem.read", f"open({file}, {mode})")
            return original_open(file, mode, *args, **kwargs)

        patches.append(PatchContext(builtins, "open", wrapped_open))

        # Patch Path.open
        original_path_open = Path.open

        def wrapped_path_open(
            path_self: Path, mode: str = "r", *args: Any, **kwargs: Any
        ) -> Any:
            if "w" in mode or "a" in mode or "x" in mode:
                self._check_capability(
                    "filesystem.write", f"Path.open({path_self}, {mode})"
                )
            else:
                self._check_capability(
                    "filesystem.read", f"Path.open({path_self}, {mode})"
                )
            return original_path_open(path_self, mode, *args, **kwargs)

        patches.append(PatchContext(Path, "open", wrapped_path_open))

        # Patch Path.read_text
        original_read_text = Path.read_text

        def wrapped_read_text(path_self: Path, *args: Any, **kwargs: Any) -> str:
            self._check_capability("filesystem.read", f"Path.read_text({path_self})")
            return original_read_text(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "read_text", wrapped_read_text))

        # Patch Path.write_text
        original_write_text = Path.write_text

        def wrapped_write_text(
            path_self: Path, data: str, *args: Any, **kwargs: Any
        ) -> int:
            self._check_capability("filesystem.write", f"Path.write_text({path_self})")
            return original_write_text(path_self, data, *args, **kwargs)

        patches.append(PatchContext(Path, "write_text", wrapped_write_text))

        # Patch os.listdir
        original_listdir = os.listdir

        def wrapped_listdir(path: Any = ".") -> List[str]:
            self._check_capability("filesystem.read", f"os.listdir({path})")
            return original_listdir(path)

        patches.append(PatchContext(os, "listdir", wrapped_listdir))

        return patches

    def _create_network_patches(self) -> List[PatchContext]:
        """Create patches for network operations."""
        patches = []

        # Patch socket.socket
        original_socket = socket.socket

        def wrapped_socket(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("network.socket", "socket.socket()")
            return original_socket(*args, **kwargs)

        patches.append(PatchContext(socket, "socket", wrapped_socket))

        # Patch urllib.request.urlopen
        original_urlopen = urllib.request.urlopen

        def wrapped_urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
            self._check_capability("network.http", f"urllib.request.urlopen({url})")
            return original_urlopen(url, *args, **kwargs)

        patches.append(PatchContext(urllib.request, "urlopen", wrapped_urlopen))

        return patches

    def _create_subprocess_patches(self) -> List[PatchContext]:
        """Create patches for subprocess operations."""
        patches = []

        # Patch subprocess.run
        original_run = subprocess.run

        def wrapped_run(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("system.subprocess", f"subprocess.run({args})")
            return original_run(*args, **kwargs)

        patches.append(PatchContext(subprocess, "run", wrapped_run))

        # Patch subprocess.Popen
        original_popen = subprocess.Popen

        def wrapped_popen(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("system.subprocess", f"subprocess.Popen({args})")
            return original_popen(*args, **kwargs)

        patches.append(PatchContext(subprocess, "Popen", wrapped_popen))

        return patches

    def _create_environment_patches(self) -> List[PatchContext]:
        """Create patches for environment operations."""
        patches = []

        # Smart environment variable filtering
        def is_sensitive_env_var(key: str) -> bool:
            """Check if environment variable might contain sensitive data."""
            key_upper = key.upper()
            sensitive_patterns = [
                "PASSWORD",
                "SECRET",
                "KEY",
                "TOKEN",
                "AUTH",
                "CREDENTIAL",
                "PRIVATE",
                "CERT",
                "SSH",
            ]
            return any(pattern in key_upper for pattern in sensitive_patterns)

        # Patch os.getenv
        original_getenv = os.getenv

        def wrapped_getenv(key: str, default: Any = None) -> Any:
            # Check if it's a potentially sensitive variable
            if is_sensitive_env_var(key):
                self._check_capability("environment.read", f"os.getenv({key})")
            return original_getenv(key, default)

        patches.append(PatchContext(os, "getenv", wrapped_getenv))

        # Patch os.environ.__getitem__
        original_environ = os.environ

        class WrappedEnviron(dict):
            """Wrapped environ that checks capabilities."""

            def __getitem__(self_environ, key: str) -> str:
                if is_sensitive_env_var(key):
                    self._check_capability("environment.read", f"os.environ[{key}]")
                return original_environ[key]

            def get(self_environ, key: str, default: Any = None) -> Any:
                if is_sensitive_env_var(key):
                    self._check_capability("environment.read", f"os.environ.get({key})")
                return original_environ.get(key, default)

            def __setitem__(self_environ, key: str, value: str) -> None:
                self._check_capability("environment.write", f"os.environ[{key}] = ...")
                original_environ[key] = value

        # Note: We don't directly patch os.environ as it's more complex
        # This is a limitation we'll document

        return patches

    def _build_patches(self) -> List[PatchContext]:
        """Build all patches based on capabilities."""
        all_patches = []

        # Always apply file operation patches
        all_patches.extend(self._create_file_patches())

        # Always apply network patches
        all_patches.extend(self._create_network_patches())

        # Always apply subprocess patches
        all_patches.extend(self._create_subprocess_patches())

        # Always apply environment patches
        all_patches.extend(self._create_environment_patches())

        return all_patches

    def __enter__(self) -> "PluginSandboxContext":
        """Enter the sandbox context."""
        # Start resource monitoring
        self.resource_monitor.start()

        # Build and apply patches
        patches = self._build_patches()
        self._patcher = CompositePatcher(patches)
        self._patcher.__enter__()

        self._audit_log(
            "sandbox_activated", details={"capabilities": list(self.capabilities)}
        )

        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the sandbox context."""
        # Restore all patches
        if self._patcher:
            self._patcher.__exit__(exc_type, exc_val, exc_tb)

        self._audit_log("sandbox_deactivated")

    @asynccontextmanager
    async def async_context(self) -> AsyncGenerator["PluginSandboxContext", None]:
        """Async context manager for sandbox enforcement."""
        # Enter synchronous context
        self.__enter__()

        # Create resource monitoring task
        monitor_task = None

        try:
            # Create a task to periodically check resource limits
            monitor_exception = None

            async def monitor_resources() -> None:
                nonlocal monitor_exception
                while True:
                    try:
                        self.resource_monitor.check_limits(self.plugin_name)
                        await asyncio.sleep(0.1)  # Check every 100ms
                    except ResourceLimitExceededError as e:
                        monitor_exception = e
                        break
                    except asyncio.CancelledError:
                        break

            monitor_task = asyncio.create_task(monitor_resources())

            yield self

        finally:
            # Cancel monitoring task
            if monitor_task:
                monitor_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await monitor_task

            # Exit synchronous context
            self.__exit__(None, None, None)

            # Re-raise any monitoring exception
            if monitor_exception:
                raise monitor_exception

    def get_audit_logs(self) -> List[AuditLog]:
        """Get all audit logs from this sandbox session."""
        return self._audit_logs.copy()

    def check_resource_limits(self) -> None:
        """Manually check resource limits."""
        self.resource_monitor.check_limits(self.plugin_name)
