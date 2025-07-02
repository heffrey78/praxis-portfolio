"""Core types for the plugin sandbox system."""

import resource
import sys
import time
from datetime import datetime
from typing import Any, Dict, Optional


class CapabilityViolationError(Exception):
    """Raised when a plugin attempts an action without required capability."""

    def __init__(self, capability: str, action: str, plugin_name: str) -> None:
        self.capability = capability
        self.action = action
        self.plugin_name = plugin_name
        super().__init__(
            f"Plugin '{plugin_name}' attempted '{action}' without capability '{capability}'"
        )


class ResourceLimitExceededError(Exception):
    """Raised when a plugin exceeds resource limits."""

    def __init__(
        self, resource_type: str, limit: Any, current: Any, plugin_name: str
    ) -> None:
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
    ) -> None:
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
    ) -> None:
        self.max_memory_mb = max_memory_mb
        self.max_cpu_seconds = max_cpu_seconds
        self.max_wall_time_seconds = max_wall_time_seconds
        self._start_time: Optional[float] = None
        self._start_cpu_time: Optional[float] = None
        self._baseline_memory_mb: Optional[float] = None

    def start(self) -> None:
        """Start resource monitoring."""
        self._start_time = time.time()
        self._start_cpu_time = time.process_time()

        # Capture baseline memory usage so that a limit smaller than the current
        # process footprint does not immediately fail.  Subsequent checks will
        # compare *incremental* usage against the configured ceiling.
        if self.max_memory_mb and hasattr(resource, "getrusage"):
            usage = resource.getrusage(resource.RUSAGE_SELF)
            baseline_mb = usage.ru_maxrss / 1024
            if sys.platform == "darwin":
                baseline_mb = usage.ru_maxrss / 1024 / 1024
            self._baseline_memory_mb = baseline_mb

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

            # If we captured a baseline, compare against the *increase* in
            # memory usage rather than the absolute value.  This prevents
            # false-positives when the limit is lower than the interpreter's
            # initial footprint.
            effective_baseline = self._baseline_memory_mb or 0.0
            if (memory_mb - effective_baseline) > self.max_memory_mb:
                raise ResourceLimitExceededError(
                    "memory", self.max_memory_mb, memory_mb, plugin_name
                )
