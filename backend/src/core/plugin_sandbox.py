"""Plugin security sandbox implementation using context managers.

This module provides a security sandbox for plugin execution with capability-based
access control, resource monitoring, and comprehensive audit logging using context
managers for better thread safety and guaranteed cleanup.
"""

from contextlib import asynccontextmanager, contextmanager
from typing import Any, AsyncGenerator, Callable, Dict, Generator, List, Optional, Set

from src.core.plugin_manifest import PluginCapability as Capability
from src.core.plugin_sandbox_context import PluginSandboxContext
from src.core.sandbox_types import (
    AuditLog,
    CapabilityViolationError,
    ResourceLimitExceededError,
    ResourceMonitor,
)

# Re-export types for convenience
__all__ = [
    "PluginSandbox",
    "SandboxFactory",
    "AuditLog",
    "CapabilityViolationError",
    "ResourceLimitExceededError",
    "ResourceMonitor",
]


class PluginSandbox:
    """Security sandbox for plugin execution using context managers.

    Provides capability-based access control, resource monitoring,
    and comprehensive audit logging for plugin execution.
    """

    def __init__(
        self,
        plugin_name: str,
        capabilities: Set[str],
        resource_monitor: Optional[ResourceMonitor] = None,
        audit_callback: Optional[Callable[[AuditLog], None]] = None,
    ) -> None:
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
        self._is_active = False
        self._context: Optional[PluginSandboxContext] = None

    def _handle_audit_callback(self, log: AuditLog) -> None:
        """Handle audit log from context."""
        self._audit_logs.append(log)
        if self.audit_callback:
            self.audit_callback(log)

    @contextmanager
    def enforce(self) -> Generator["PluginSandbox", None, None]:
        """Context manager for sandbox enforcement.

        Example:
            with sandbox.enforce():
                # Plugin code runs with sandbox protections
                plugin.execute()
        """
        context = PluginSandboxContext(
            plugin_name=self.plugin_name,
            capabilities=self.capabilities,
            resource_monitor=self.resource_monitor,
            audit_callback=self._handle_audit_callback,
        )

        try:
            with context:
                self._context = context
                yield self
        finally:
            self._context = None

    @asynccontextmanager
    async def enforce_async(self) -> AsyncGenerator["PluginSandbox", None]:
        """Async context manager for sandbox enforcement.

        Example:
            async with sandbox.enforce_async():
                # Plugin code runs with sandbox protections
                await plugin.execute()
        """
        context = PluginSandboxContext(
            plugin_name=self.plugin_name,
            capabilities=self.capabilities,
            resource_monitor=self.resource_monitor,
            audit_callback=self._handle_audit_callback,
        )

        try:
            async with context.async_context():
                self._context = context
                yield self
        finally:
            self._context = None

    def get_audit_logs(self) -> List[AuditLog]:
        """Get all audit logs from this sandbox session."""
        return self._audit_logs.copy()

    def check_resource_limits(self) -> None:
        """Manually check resource limits."""
        self.resource_monitor.check_limits(self.plugin_name)

    def _check_capability(self, capability: str, action: str) -> None:
        """Check if capability is allowed.

        Args:
            capability: Capability to check
            action: Action being performed

        Raises:
            CapabilityViolationError: If capability is not allowed
        """
        from datetime import datetime, timezone

        # Create audit log
        audit_log = AuditLog(
            plugin_name=self.plugin_name,
            capability=capability,
            action=action,
            allowed=capability in self.capabilities,
            timestamp=datetime.now(timezone.utc),
        )
        self._handle_audit_callback(audit_log)

        if capability not in self.capabilities:
            raise CapabilityViolationError(
                capability=capability, plugin_name=self.plugin_name, action=action
            )

    def activate(self) -> None:
        """Activate sandbox (for backward compatibility)."""
        if self._is_active:
            raise RuntimeError("Sandbox is already active")

        from datetime import datetime, timezone

        # Generate activation audit log
        audit_log = AuditLog(
            plugin_name=self.plugin_name,
            capability="sandbox.activate",
            action="sandbox_activated",
            allowed=True,
            timestamp=datetime.now(timezone.utc),
        )
        self._handle_audit_callback(audit_log)

        # For backward compatibility, create a context but don't use it
        self._context = PluginSandboxContext(
            plugin_name=self.plugin_name,
            capabilities=self.capabilities,
            resource_monitor=self.resource_monitor,
            audit_callback=self._handle_audit_callback,
        )
        self._is_active = True

    def deactivate(self) -> None:
        """Deactivate sandbox (for backward compatibility)."""
        if not self._is_active:
            raise RuntimeError("Sandbox is not active")

        from datetime import datetime, timezone

        # Generate deactivation audit log
        audit_log = AuditLog(
            plugin_name=self.plugin_name,
            capability="sandbox.deactivate",
            action="sandbox_deactivated",
            allowed=True,
            timestamp=datetime.now(timezone.utc),
        )
        self._handle_audit_callback(audit_log)

        self._context = None
        self._is_active = False


class SandboxFactory:
    """Factory for creating plugin sandboxes with consistent configuration."""

    def __init__(
        self,
        default_resource_limits: Optional[Dict[str, Any]] = None,
        audit_callback: Optional[Callable[[AuditLog], None]] = None,
    ) -> None:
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
