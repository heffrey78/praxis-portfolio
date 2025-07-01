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
import threading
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

# Store original functions at module load time to ensure we always have access to them
_ORIGINAL_FUNCTIONS: Dict[str, Any] = {
    "builtins.open": builtins.open,
    "Path.open": Path.open,
    "Path.read_text": Path.read_text,
    "Path.write_text": Path.write_text,
    "Path.read_bytes": Path.read_bytes,
    "Path.write_bytes": Path.write_bytes,
    "Path.mkdir": Path.mkdir,
    "Path.rmdir": Path.rmdir,
    "Path.unlink": Path.unlink,
    "Path.rename": Path.rename,
    "Path.replace": Path.replace,
    "Path.symlink_to": Path.symlink_to,
    "Path.hardlink_to": Path.hardlink_to,
    "Path.iterdir": Path.iterdir,
    "Path.glob": Path.glob,
    "Path.rglob": Path.rglob,
    "Path.stat": Path.stat,
    "Path.chmod": Path.chmod,
    "Path.exists": Path.exists,
    "os.listdir": os.listdir,
    "os.mkdir": os.mkdir,
    "os.makedirs": os.makedirs,
    "os.remove": os.remove,
    "os.unlink": os.unlink,
    "os.rmdir": os.rmdir,
    "os.rename": os.rename,
    "os.replace": os.replace,
    "os.chmod": os.chmod,
    "os.chown": os.chown,
    "os.stat": os.stat,
    "os.scandir": os.scandir,
    "os.walk": os.walk,
    "os.getenv": os.getenv,
    "os.putenv": getattr(os, "putenv", None),  # May not exist on all platforms
    "os.unsetenv": getattr(os, "unsetenv", None),  # May not exist on all platforms
    "socket.socket": socket.socket,
    "socket.create_connection": socket.create_connection,
    "socket.create_server": socket.create_server,
    "urllib.request.urlopen": urllib.request.urlopen,
    "urllib.request.urlretrieve": urllib.request.urlretrieve,
    "subprocess.run": subprocess.run,
    "subprocess.Popen": subprocess.Popen,
    "subprocess.call": subprocess.call,
    "subprocess.check_call": subprocess.check_call,
    "subprocess.check_output": subprocess.check_output,
}

# Thread-local storage for tracking active sandboxes per thread
_thread_local = threading.local()

# Global re-entrant lock used to ensure at most one sandbox is active in the
# interpreter at a time.  This is a pragmatic compromise that eliminates race
# conditions between overlapping sandboxes without introducing the large amount
# of indirection a full context-local dispatch layer would require.  The lock is
# acquired in ``__enter__`` and released in ``__exit__``.
_SANDBOX_LOCK = threading.RLock()


def _get_active_sandbox() -> Optional["PluginSandboxContext"]:
    """Get the currently active sandbox for this thread."""
    return getattr(_thread_local, "active_sandbox", None)


def _set_active_sandbox(sandbox: Optional["PluginSandboxContext"]) -> None:
    """Set the active sandbox for this thread."""
    _thread_local.active_sandbox = sandbox


class PatchContext:
    """Context manager for patching a single attribute safely."""

    def __init__(self, target: Any, attribute: str, replacement: Any) -> None:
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


class CompositePatcher:
    """Composite context manager that applies multiple patches atomically."""

    def __init__(self, patches: List[PatchContext]) -> None:
        """Initialize composite patcher.

        Args:
            patches: List of patch contexts to apply
        """
        self.patches = patches
        self._exit_stack: Optional[contextlib.ExitStack] = None

    def __enter__(self) -> "CompositePatcher":
        """Apply all patches."""
        self._exit_stack = contextlib.ExitStack()
        self._exit_stack.__enter__()
        try:
            for patch in self.patches:
                self._exit_stack.enter_context(patch)
        except Exception:
            # If any patch fails, restore all previously applied patches
            self._exit_stack.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Restore all patches in reverse order."""
        if self._exit_stack:
            self._exit_stack.__exit__(exc_type, exc_val, exc_tb)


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
    ) -> None:
        """Initialize plugin sandbox context.

        Args:
            plugin_name: Name of plugin being sandboxed
            capabilities: Set of allowed capability names
            resource_monitor: Optional resource monitor
            audit_callback: Optional callback for audit logs

        Raises:
            TypeError: If capabilities is not a set or contains non-string values
        """
        self.plugin_name = plugin_name

        # Validate capabilities parameter
        if not isinstance(capabilities, set):
            raise TypeError(
                f"capabilities must be a set, got {type(capabilities).__name__}"
            )

        for cap in capabilities:
            if not isinstance(cap, str):
                raise TypeError(
                    f"All capabilities must be strings, got {type(cap).__name__} for {cap}"
                )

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

        # Use stored original functions to avoid issues with nested sandboxes
        original_open = _ORIGINAL_FUNCTIONS["builtins.open"]

        # Patch builtins.open
        def wrapped_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
            if "w" in mode or "a" in mode or "x" in mode:
                self._check_capability("filesystem.write", f"open({file}, {mode})")
            else:
                self._check_capability("filesystem.read", f"open({file}, {mode})")
            return original_open(file, mode, *args, **kwargs)

        patches.append(PatchContext(builtins, "open", wrapped_open))

        # Patch Path.open
        original_path_open = _ORIGINAL_FUNCTIONS["Path.open"]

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
        original_read_text = _ORIGINAL_FUNCTIONS["Path.read_text"]

        def wrapped_read_text(path_self: Path, *args: Any, **kwargs: Any) -> str:
            self._check_capability("filesystem.read", f"Path.read_text({path_self})")
            return original_read_text(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "read_text", wrapped_read_text))

        # Patch Path.write_text
        original_write_text = _ORIGINAL_FUNCTIONS["Path.write_text"]

        def wrapped_write_text(
            path_self: Path, data: str, *args: Any, **kwargs: Any
        ) -> int:
            self._check_capability("filesystem.write", f"Path.write_text({path_self})")
            return original_write_text(path_self, data, *args, **kwargs)

        patches.append(PatchContext(Path, "write_text", wrapped_write_text))

        # Patch Path.read_bytes
        original_read_bytes = _ORIGINAL_FUNCTIONS["Path.read_bytes"]

        def wrapped_read_bytes(path_self: Path, *args: Any, **kwargs: Any) -> bytes:
            self._check_capability("filesystem.read", f"Path.read_bytes({path_self})")
            return original_read_bytes(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "read_bytes", wrapped_read_bytes))

        # Patch Path.write_bytes
        original_write_bytes = _ORIGINAL_FUNCTIONS["Path.write_bytes"]

        def wrapped_write_bytes(
            path_self: Path, data: bytes, *args: Any, **kwargs: Any
        ) -> int:
            self._check_capability("filesystem.write", f"Path.write_bytes({path_self})")
            return original_write_bytes(path_self, data, *args, **kwargs)

        patches.append(PatchContext(Path, "write_bytes", wrapped_write_bytes))

        # Patch Path.unlink
        original_unlink = _ORIGINAL_FUNCTIONS["Path.unlink"]

        def wrapped_unlink(path_self: Path, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"Path.unlink({path_self})")
            return original_unlink(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "unlink", wrapped_unlink))

        # Patch Path.mkdir
        original_mkdir = _ORIGINAL_FUNCTIONS["Path.mkdir"]

        def wrapped_mkdir(path_self: Path, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"Path.mkdir({path_self})")
            return original_mkdir(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "mkdir", wrapped_mkdir))

        # Patch Path.rmdir
        original_rmdir = _ORIGINAL_FUNCTIONS["Path.rmdir"]

        def wrapped_rmdir(path_self: Path, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"Path.rmdir({path_self})")
            return original_rmdir(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "rmdir", wrapped_rmdir))

        # Patch os.listdir
        original_listdir = _ORIGINAL_FUNCTIONS["os.listdir"]

        def wrapped_listdir(path: Any = ".") -> List[str]:
            self._check_capability("filesystem.read", f"os.listdir({path})")
            return original_listdir(path)

        patches.append(PatchContext(os, "listdir", wrapped_listdir))

        # Patch os.remove/unlink
        original_remove = _ORIGINAL_FUNCTIONS["os.remove"]

        def wrapped_remove(path: Any) -> None:
            self._check_capability("filesystem.write", f"os.remove({path})")
            return original_remove(path)

        patches.append(PatchContext(os, "remove", wrapped_remove))
        patches.append(
            PatchContext(os, "unlink", wrapped_remove)
        )  # os.unlink is an alias

        # Patch os.mkdir
        original_mkdir_os = _ORIGINAL_FUNCTIONS["os.mkdir"]

        def wrapped_mkdir_os(path: Any, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"os.mkdir({path})")
            return original_mkdir_os(path, *args, **kwargs)

        patches.append(PatchContext(os, "mkdir", wrapped_mkdir_os))

        # Patch os.makedirs
        original_makedirs = _ORIGINAL_FUNCTIONS["os.makedirs"]

        def wrapped_makedirs(path: Any, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"os.makedirs({path})")
            return original_makedirs(path, *args, **kwargs)

        patches.append(PatchContext(os, "makedirs", wrapped_makedirs))

        # Patch additional Path methods
        # Path.iterdir
        original_iterdir = _ORIGINAL_FUNCTIONS["Path.iterdir"]

        def wrapped_iterdir(path_self: Path, *args: Any, **kwargs: Any) -> Any:
            self._check_capability("filesystem.read", f"Path.iterdir({path_self})")
            return original_iterdir(path_self, *args, **kwargs)

        patches.append(PatchContext(Path, "iterdir", wrapped_iterdir))

        # Path.glob
        original_glob = _ORIGINAL_FUNCTIONS["Path.glob"]

        def wrapped_glob(
            path_self: Path, pattern: str, *args: Any, **kwargs: Any
        ) -> Any:
            self._check_capability(
                "filesystem.read", f"Path.glob({path_self}, {pattern})"
            )
            return original_glob(path_self, pattern, *args, **kwargs)

        patches.append(PatchContext(Path, "glob", wrapped_glob))

        # Path.rglob
        original_rglob = _ORIGINAL_FUNCTIONS["Path.rglob"]

        def wrapped_rglob(
            path_self: Path, pattern: str, *args: Any, **kwargs: Any
        ) -> Any:
            self._check_capability(
                "filesystem.read", f"Path.rglob({path_self}, {pattern})"
            )
            return original_rglob(path_self, pattern, *args, **kwargs)

        patches.append(PatchContext(Path, "rglob", wrapped_rglob))

        # os.scandir
        original_scandir = _ORIGINAL_FUNCTIONS["os.scandir"]

        def wrapped_scandir(path: Any = ".", *args: Any, **kwargs: Any) -> Any:
            self._check_capability("filesystem.read", f"os.scandir({path})")
            return original_scandir(path, *args, **kwargs)

        patches.append(PatchContext(os, "scandir", wrapped_scandir))

        # os.walk
        original_walk = _ORIGINAL_FUNCTIONS["os.walk"]

        def wrapped_walk(top: Any, *args: Any, **kwargs: Any) -> Any:
            self._check_capability("filesystem.read", f"os.walk({top})")
            return original_walk(top, *args, **kwargs)

        patches.append(PatchContext(os, "walk", wrapped_walk))

        # os.rename
        original_rename = _ORIGINAL_FUNCTIONS["os.rename"]

        def wrapped_rename(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"os.rename({src}, {dst})")
            return original_rename(src, dst, *args, **kwargs)

        patches.append(PatchContext(os, "rename", wrapped_rename))

        # os.replace
        original_replace = _ORIGINAL_FUNCTIONS["os.replace"]

        def wrapped_replace(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
            self._check_capability("filesystem.write", f"os.replace({src}, {dst})")
            return original_replace(src, dst, *args, **kwargs)

        patches.append(PatchContext(os, "replace", wrapped_replace))

        return patches

    def _create_network_patches(self) -> List[PatchContext]:
        """Create patches for network operations."""
        patches = []

        # Patch socket.socket
        original_socket = _ORIGINAL_FUNCTIONS["socket.socket"]

        def wrapped_socket(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("network.socket", "socket.socket()")
            return original_socket(*args, **kwargs)

        patches.append(PatchContext(socket, "socket", wrapped_socket))

        # Patch socket.create_connection
        original_create_connection = _ORIGINAL_FUNCTIONS["socket.create_connection"]

        def wrapped_create_connection(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("network.socket", "socket.create_connection()")
            return original_create_connection(*args, **kwargs)

        patches.append(
            PatchContext(socket, "create_connection", wrapped_create_connection)
        )

        # Patch urllib.request.urlopen
        original_urlopen = _ORIGINAL_FUNCTIONS["urllib.request.urlopen"]

        def wrapped_urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
            self._check_capability("network.http", f"urllib.request.urlopen({url})")
            return original_urlopen(url, *args, **kwargs)

        patches.append(PatchContext(urllib.request, "urlopen", wrapped_urlopen))

        # Patch urllib.request.urlretrieve
        original_urlretrieve = _ORIGINAL_FUNCTIONS["urllib.request.urlretrieve"]

        def wrapped_urlretrieve(url: Any, *args: Any, **kwargs: Any) -> Any:
            self._check_capability("network.http", f"urllib.request.urlretrieve({url})")
            return original_urlretrieve(url, *args, **kwargs)

        patches.append(PatchContext(urllib.request, "urlretrieve", wrapped_urlretrieve))

        # Try to patch http.client if available
        try:
            import http.client

            # Store original
            original_http_connection = http.client.HTTPConnection

            def wrapped_http_connection(*args: Any, **kwargs: Any) -> Any:
                self._check_capability("network.http", "http.client.HTTPConnection")
                return original_http_connection(*args, **kwargs)

            patches.append(
                PatchContext(http.client, "HTTPConnection", wrapped_http_connection)
            )

            # Also patch HTTPSConnection
            original_https_connection = http.client.HTTPSConnection

            def wrapped_https_connection(*args: Any, **kwargs: Any) -> Any:
                self._check_capability("network.http", "http.client.HTTPSConnection")
                return original_https_connection(*args, **kwargs)

            patches.append(
                PatchContext(http.client, "HTTPSConnection", wrapped_https_connection)
            )
        except ImportError:
            pass

        # Patch asyncio network operations if available
        try:
            import asyncio

            # asyncio.open_connection
            original_open_conn = asyncio.open_connection

            async def wrapped_open_connection(*args: Any, **kwargs: Any) -> Any:
                self._check_capability("network.socket", "asyncio.open_connection")
                return await original_open_conn(*args, **kwargs)

            patches.append(
                PatchContext(asyncio, "open_connection", wrapped_open_connection)
            )
        except ImportError:
            pass

        return patches

    def _create_subprocess_patches(self) -> List[PatchContext]:
        """Create patches for subprocess operations."""
        patches = []

        # Patch subprocess.run
        original_run = _ORIGINAL_FUNCTIONS["subprocess.run"]

        def wrapped_run(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("system.subprocess", f"subprocess.run({args})")
            return original_run(*args, **kwargs)

        patches.append(PatchContext(subprocess, "run", wrapped_run))

        # Patch subprocess.Popen
        original_popen = _ORIGINAL_FUNCTIONS["subprocess.Popen"]

        def wrapped_popen(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("system.subprocess", f"subprocess.Popen({args})")
            return original_popen(*args, **kwargs)

        patches.append(PatchContext(subprocess, "Popen", wrapped_popen))

        # Patch subprocess.call
        original_call = _ORIGINAL_FUNCTIONS["subprocess.call"]

        def wrapped_call(*args: Any, **kwargs: Any) -> Any:
            self._check_capability("system.subprocess", f"subprocess.call({args})")
            return original_call(*args, **kwargs)

        patches.append(PatchContext(subprocess, "call", wrapped_call))

        # Patch subprocess.check_call
        original_check_call = _ORIGINAL_FUNCTIONS["subprocess.check_call"]

        def wrapped_check_call(*args: Any, **kwargs: Any) -> Any:
            self._check_capability(
                "system.subprocess", f"subprocess.check_call({args})"
            )
            return original_check_call(*args, **kwargs)

        patches.append(PatchContext(subprocess, "check_call", wrapped_check_call))

        # Patch subprocess.check_output
        original_check_output = _ORIGINAL_FUNCTIONS["subprocess.check_output"]

        def wrapped_check_output(*args: Any, **kwargs: Any) -> Any:
            self._check_capability(
                "system.subprocess", f"subprocess.check_output({args})"
            )
            return original_check_output(*args, **kwargs)

        patches.append(PatchContext(subprocess, "check_output", wrapped_check_output))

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

        # Capture original mapping and self for proxy implementation
        original_environ = os.environ
        self_outer = self

        # Create a custom environ proxy
        from typing import Iterator, MutableMapping

        class EnvironProxy(MutableMapping):
            """Lazy proxy for ``os.environ`` that enforces capability checks."""

            def __init__(proxy_self, underlying: Any) -> None:
                proxy_self._env = underlying

            # --- MutableMapping interface ---------------------------------

            def __getitem__(proxy_self, key):  # type: ignore[override]
                if is_sensitive_env_var(key):
                    self_outer._check_capability(
                        "environment.read", f"os.environ[{key}]"
                    )
                return proxy_self._env.__getitem__(key)

            def __setitem__(proxy_self: Any, key: Any, value: Any) -> None:
                self_outer._check_capability(
                    "environment.write", f"os.environ[{key}] = …"
                )
                proxy_self._env.__setitem__(key, value)

            def __delitem__(proxy_self: Any, key: Any) -> None:
                self_outer._check_capability(
                    "environment.write", f"del os.environ[{key}]"
                )
                del proxy_self._env[key]

            def __iter__(proxy_self) -> Iterator[str]:  # type: ignore[override]
                return iter(proxy_self._env)

            def __len__(proxy_self) -> int:  # type: ignore[override]
                return len(proxy_self._env)

            def copy(proxy_self):
                """Return a shallow copy of the environment (capability-checked)."""
                self_outer._check_capability("environment.read", "os.environ.copy()")
                return dict(proxy_self._env)

        # Patch os.environ with the proxy
        patches.append(PatchContext(os, "environ", EnvironProxy(original_environ)))

        # Patch os.getenv
        original_getenv = _ORIGINAL_FUNCTIONS["os.getenv"]

        def wrapped_getenv(key: str, default: Any = None) -> Any:
            # Check if it's a potentially sensitive variable
            if is_sensitive_env_var(key):
                self._check_capability("environment.read", f"os.getenv({key})")
            return original_getenv(key, default)

        patches.append(PatchContext(os, "getenv", wrapped_getenv))

        # Patch os.putenv if it exists
        original_putenv = _ORIGINAL_FUNCTIONS.get("os.putenv")
        if original_putenv:

            def wrapped_putenv(key: str, value: str) -> None:
                self._check_capability("environment.write", f"os.putenv({key}, ...)")
                return original_putenv(key, value)

            patches.append(PatchContext(os, "putenv", wrapped_putenv))

        # Patch os.unsetenv if it exists
        original_unsetenv = _ORIGINAL_FUNCTIONS.get("os.unsetenv")
        if original_unsetenv:

            def wrapped_unsetenv(key: str) -> None:
                self._check_capability("environment.write", f"os.unsetenv({key})")
                return original_unsetenv(key)

            patches.append(PatchContext(os, "unsetenv", wrapped_unsetenv))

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
        # Acquire global sandbox lock to prevent overlapping sandboxes which
        # could otherwise interfere with each other's patches.  The lock is
        # re-entrant so nested usage from the same thread still works but will
        # produce an audit warning below.
        # Acquire lock and remember we own it to ensure proper release even if
        # an error is raised during activation.
        self._lock_acquired = False
        _SANDBOX_LOCK.acquire()
        self._lock_acquired = True

        # Check if there's already an active sandbox in this thread
        existing_sandbox = _get_active_sandbox()
        if existing_sandbox:
            self._audit_log(
                "sandbox_nested_warning",
                details={
                    "parent_sandbox": existing_sandbox.plugin_name,
                    "warning": "Nested sandboxes detected - this may cause unexpected behavior",
                },
            )

        # Set this as the active sandbox for the thread
        _set_active_sandbox(self)

        try:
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
        except Exception:
            # On error, make sure to release lock before bubbling up
            if getattr(self, "_lock_acquired", False):
                _SANDBOX_LOCK.release()
                self._lock_acquired = False
            raise

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the sandbox context."""
        # Restore all patches
        if self._patcher:
            self._patcher.__exit__(exc_type, exc_val, exc_tb)

        # Clear the active sandbox for this thread
        if _get_active_sandbox() is self:
            _set_active_sandbox(None)

        self._audit_log("sandbox_deactivated")

        # Release global lock if we acquired it
        if getattr(self, "_lock_acquired", False):
            _SANDBOX_LOCK.release()
            self._lock_acquired = False

    @asynccontextmanager
    async def async_context(self) -> AsyncGenerator["PluginSandboxContext", None]:
        """Async context manager for sandbox enforcement with proper resource monitoring."""
        # Enter synchronous context
        self.__enter__()

        # Track if we're cancelled or an exception occurred
        monitor_task: Optional[asyncio.Task[None]] = None
        monitor_exception: Optional[Exception] = None
        monitoring_stopped = asyncio.Event()

        async def monitor_resources() -> None:
            """Monitor resources in a separate task."""
            nonlocal monitor_exception
            try:
                while True:
                    try:
                        # Check resource limits
                        self.resource_monitor.check_limits(self.plugin_name)
                    except ResourceLimitExceededError as e:
                        monitor_exception = e
                        monitoring_stopped.set()
                        return
                    except Exception as e:
                        # Log unexpected errors but continue monitoring
                        self._audit_log(
                            "resource_monitor_error", details={"error": str(e)}
                        )

                    # Sleep for a short interval
                    await asyncio.sleep(0.1)
            except asyncio.CancelledError:
                # Clean shutdown
                monitoring_stopped.set()
                raise

        try:
            # Start monitoring task
            monitor_task = asyncio.create_task(monitor_resources())

            # Create a future that completes when monitoring stops due to limit exceeded
            async def wait_for_limit_exceeded() -> None:
                await monitoring_stopped.wait()
                if monitor_exception:
                    raise monitor_exception

            limit_check_task = asyncio.create_task(wait_for_limit_exceeded())

            try:
                # Yield control back to the caller
                yield self
            finally:
                # Cancel the limit check task if it's still running
                limit_check_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await limit_check_task

        finally:
            # Cancel monitoring task
            if monitor_task and not monitor_task.done():
                monitor_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await monitor_task

            # Exit synchronous context
            self.__exit__(None, None, None)

            # Re-raise any monitoring exception after cleanup
            if monitor_exception:
                raise monitor_exception

    def get_audit_logs(self) -> List[AuditLog]:
        """Get all audit logs from this sandbox session."""
        return self._audit_logs.copy()

    def check_resource_limits(self) -> None:
        """Manually check resource limits."""
        self.resource_monitor.check_limits(self.plugin_name)
