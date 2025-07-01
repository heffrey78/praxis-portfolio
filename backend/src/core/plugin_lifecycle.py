"""Plugin lifecycle management.

This module provides lifecycle management for plugins including state management,
initialization/cleanup hooks, dependency resolution, and health monitoring.
"""

import asyncio
import contextlib
import enum
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Set, Type

from src.core.plugin_manifest import PluginManifest
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PluginState(enum.Enum):
    """Plugin lifecycle states."""

    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    INITIALIZING = "initializing"
    READY = "ready"
    RUNNING = "running"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"


class LifecycleEventType(enum.Enum):
    """Types of lifecycle events."""

    STATE_CHANGED = "state_changed"
    INITIALIZATION_STARTED = "initialization_started"
    INITIALIZATION_COMPLETED = "initialization_completed"
    INITIALIZATION_FAILED = "initialization_failed"
    HEALTH_CHECK_PASSED = "health_check_passed"
    HEALTH_CHECK_FAILED = "health_check_failed"
    RESTART_TRIGGERED = "restart_triggered"
    CLEANUP_STARTED = "cleanup_started"
    CLEANUP_COMPLETED = "cleanup_completed"
    DEPENDENCY_RESOLVED = "dependency_resolved"
    DEPENDENCY_FAILED = "dependency_failed"


class LifecycleEvent:
    """Represents a lifecycle event."""

    def __init__(
        self,
        plugin_name: str,
        event_type: LifecycleEventType,
        timestamp: datetime,
        old_state: Optional[PluginState] = None,
        new_state: Optional[PluginState] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.plugin_name = plugin_name
        self.event_type = event_type
        self.timestamp = timestamp
        self.old_state = old_state
        self.new_state = new_state
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "plugin_name": self.plugin_name,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "old_state": self.old_state.value if self.old_state else None,
            "new_state": self.new_state.value if self.new_state else None,
            "details": self.details,
        }


class PluginLifecycleConfig:
    """Configuration for plugin lifecycle management."""

    def __init__(
        self,
        initialization_timeout: float = 30.0,
        cleanup_timeout: float = 10.0,
        health_check_interval: float = 60.0,
        health_check_timeout: float = 5.0,
        max_restart_attempts: int = 3,
        restart_delay: float = 5.0,
        enable_auto_restart: bool = True,
    ) -> None:
        self.initialization_timeout = initialization_timeout
        self.cleanup_timeout = cleanup_timeout
        self.health_check_interval = health_check_interval
        self.health_check_timeout = health_check_timeout
        self.max_restart_attempts = max_restart_attempts
        self.restart_delay = restart_delay
        self.enable_auto_restart = enable_auto_restart


class PluginInfo:
    """Information about a managed plugin."""

    def __init__(
        self,
        name: str,
        plugin_class: Type[PluginBase],
        manifest: Optional[PluginManifest] = None,
        instance: Optional[PluginBase] = None,
        dependencies: Optional[Set[str]] = None,
    ) -> None:
        self.name = name
        self.plugin_class = plugin_class
        self.manifest = manifest
        self.instance = instance
        self.dependencies = dependencies or set()
        self.state = PluginState.UNLOADED
        self.error: Optional[Exception] = None
        self.restart_count = 0
        self.last_health_check: Optional[datetime] = None
        self.health_check_task: Optional[asyncio.Task] = None


class PluginLifecycleManager:
    """Manages plugin lifecycle including initialization, health checks, and cleanup."""

    # Valid state transitions
    VALID_TRANSITIONS = {
        PluginState.UNLOADED: {PluginState.LOADING},
        PluginState.LOADING: {PluginState.LOADED, PluginState.ERROR},
        PluginState.LOADED: {PluginState.INITIALIZING, PluginState.UNLOADED},
        PluginState.INITIALIZING: {PluginState.READY, PluginState.ERROR},
        PluginState.READY: {
            PluginState.RUNNING,
            PluginState.STOPPING,
            PluginState.ERROR,
        },
        PluginState.RUNNING: {
            PluginState.READY,
            PluginState.STOPPING,
            PluginState.ERROR,
        },
        PluginState.STOPPING: {PluginState.STOPPED, PluginState.ERROR},
        PluginState.STOPPED: {PluginState.UNLOADED, PluginState.LOADING},
        PluginState.ERROR: {PluginState.LOADING, PluginState.UNLOADED},
    }

    def __init__(
        self,
        config: Optional[PluginLifecycleConfig] = None,
        event_callback: Optional[Callable[[LifecycleEvent], None]] = None,
    ) -> None:
        """Initialize lifecycle manager.

        Args:
            config: Lifecycle configuration
            event_callback: Optional callback for lifecycle events
        """
        self.config = config or PluginLifecycleConfig()
        self.event_callback = event_callback
        self._plugins: Dict[str, PluginInfo] = {}
        self._state_lock = asyncio.Lock()
        self._event_history: List[LifecycleEvent] = []

    def _emit_event(
        self,
        plugin_name: str,
        event_type: LifecycleEventType,
        old_state: Optional[PluginState] = None,
        new_state: Optional[PluginState] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Emit a lifecycle event."""
        event = LifecycleEvent(
            plugin_name=plugin_name,
            event_type=event_type,
            timestamp=datetime.now(timezone.utc),
            old_state=old_state,
            new_state=new_state,
            details=details,
        )

        self._event_history.append(event)

        if self.event_callback:
            try:
                self.event_callback(event)
            except Exception as e:
                logger.error(f"Error in event callback: {e}")

    def _validate_transition(self, plugin_name: str, new_state: PluginState) -> None:
        """Validate a state transition.

        Raises:
            ValueError: If transition is invalid
        """
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info:
            raise ValueError(f"Plugin '{plugin_name}' not registered")

        current_state = plugin_info.state
        valid_states = self.VALID_TRANSITIONS.get(current_state, set())

        if new_state not in valid_states:
            raise ValueError(
                f"Invalid state transition for '{plugin_name}': "
                f"{current_state.value} -> {new_state.value}"
            )

    async def _set_state(self, plugin_name: str, new_state: PluginState) -> None:
        """Set plugin state with validation and event emission."""
        async with self._state_lock:
            plugin_info = self._plugins.get(plugin_name)
            if not plugin_info:
                raise ValueError(f"Plugin '{plugin_name}' not registered")

            old_state = plugin_info.state
            self._validate_transition(plugin_name, new_state)

            plugin_info.state = new_state
            logger.info(
                f"Plugin '{plugin_name}' state: {old_state.value} -> {new_state.value}"
            )

            self._emit_event(
                plugin_name, LifecycleEventType.STATE_CHANGED, old_state, new_state
            )

    def register_plugin(
        self,
        name: str,
        plugin_class: Type[PluginBase],
        manifest: Optional[PluginManifest] = None,
        dependencies: Optional[Set[str]] = None,
    ) -> None:
        """Register a plugin with the lifecycle manager.

        Args:
            name: Plugin name
            plugin_class: Plugin class
            manifest: Optional plugin manifest
            dependencies: Optional set of dependency plugin names
        """
        if name in self._plugins:
            raise ValueError(f"Plugin '{name}' already registered")

        plugin_info = PluginInfo(
            name=name,
            plugin_class=plugin_class,
            manifest=manifest,
            dependencies=dependencies,
        )

        self._plugins[name] = plugin_info
        logger.info(f"Registered plugin '{name}' with dependencies: {dependencies}")

    def _topological_sort(self, plugin_names: Set[str]) -> List[str]:
        """Sort plugins by dependencies using topological sort.

        Args:
            plugin_names: Set of plugin names to sort

        Returns:
            List of plugin names in dependency order

        Raises:
            ValueError: If circular dependencies detected
        """
        # Build adjacency list
        graph: Dict[str, Set[str]] = defaultdict(set)
        in_degree: Dict[str, int] = defaultdict(int)

        for name in plugin_names:
            plugin_info = self._plugins.get(name)
            if not plugin_info:
                continue

            # Initialize in-degree
            if name not in in_degree:
                in_degree[name] = 0

            # Add edges for dependencies
            for dep in plugin_info.dependencies:
                if dep in plugin_names:  # Only consider dependencies in our set
                    graph[dep].add(name)
                    in_degree[name] += 1

        # Find nodes with no dependencies
        queue = [name for name in plugin_names if in_degree[name] == 0]
        result = []

        while queue:
            # Process node with no dependencies
            node = queue.pop(0)
            result.append(node)

            # Update neighbors
            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        # Check for cycles
        if len(result) != len(plugin_names):
            cycle_nodes = set(plugin_names) - set(result)
            raise ValueError(f"Circular dependencies detected involving: {cycle_nodes}")

        return result

    async def initialize_plugin(self, plugin_name: str) -> None:
        """Initialize a single plugin.

        Args:
            plugin_name: Name of plugin to initialize
        """
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info:
            raise ValueError(f"Plugin '{plugin_name}' not registered")

        # Check dependencies are ready
        for dep in plugin_info.dependencies:
            dep_info = self._plugins.get(dep)
            if not dep_info or dep_info.state not in {
                PluginState.READY,
                PluginState.RUNNING,
            }:
                raise RuntimeError(
                    f"Cannot initialize '{plugin_name}': "
                    f"dependency '{dep}' not ready"
                )

        await self._set_state(plugin_name, PluginState.INITIALIZING)
        self._emit_event(plugin_name, LifecycleEventType.INITIALIZATION_STARTED)

        try:
            # Create plugin instance if needed
            if not plugin_info.instance:
                plugin_info.instance = plugin_info.plugin_class()

            # Call initialize hook if available
            if hasattr(plugin_info.instance, "initialize"):
                logger.info(f"Initializing plugin '{plugin_name}'")

                # Run with timeout
                await asyncio.wait_for(
                    plugin_info.instance.initialize(),
                    timeout=self.config.initialization_timeout,
                )

            await self._set_state(plugin_name, PluginState.READY)
            self._emit_event(plugin_name, LifecycleEventType.INITIALIZATION_COMPLETED)

            # Start health checks if available
            if (
                hasattr(plugin_info.instance, "health_check")
                and self.config.health_check_interval > 0
            ):
                plugin_info.health_check_task = asyncio.create_task(
                    self._health_check_loop(plugin_name)
                )

        except asyncio.TimeoutError:
            plugin_info.error = TimeoutError(
                f"Plugin initialization timed out after {self.config.initialization_timeout}s"
            )
            await self._set_state(plugin_name, PluginState.ERROR)
            self._emit_event(
                plugin_name,
                LifecycleEventType.INITIALIZATION_FAILED,
                details={"error": str(plugin_info.error)},
            )
            raise
        except Exception as e:
            plugin_info.error = e
            await self._set_state(plugin_name, PluginState.ERROR)
            self._emit_event(
                plugin_name,
                LifecycleEventType.INITIALIZATION_FAILED,
                details={"error": str(e)},
            )
            raise

    async def initialize_all(self, plugin_names: Optional[Set[str]] = None) -> None:
        """Initialize multiple plugins respecting dependencies.

        Args:
            plugin_names: Optional set of plugin names to initialize
                         (defaults to all registered plugins)
        """
        if plugin_names is None:
            plugin_names = set(self._plugins.keys())

        # Sort by dependencies
        sorted_names = self._topological_sort(plugin_names)

        # Initialize in order
        for name in sorted_names:
            await self.initialize_plugin(name)
            self._emit_event(
                name,
                LifecycleEventType.DEPENDENCY_RESOLVED,
                details={
                    "position": sorted_names.index(name) + 1,
                    "total": len(sorted_names),
                },
            )

    async def _health_check_loop(self, plugin_name: str) -> None:
        """Run periodic health checks for a plugin."""
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info or not plugin_info.instance:
            return

        while plugin_info.state in {PluginState.READY, PluginState.RUNNING}:
            try:
                # Wait for next check interval
                await asyncio.sleep(self.config.health_check_interval)

                # Run health check
                logger.debug(f"Running health check for '{plugin_name}'")

                health_result = await asyncio.wait_for(
                    plugin_info.instance.health_check(),
                    timeout=self.config.health_check_timeout,
                )

                plugin_info.last_health_check = datetime.now(timezone.utc)

                if health_result:
                    self._emit_event(
                        plugin_name, LifecycleEventType.HEALTH_CHECK_PASSED
                    )
                    # Reset restart count on successful health check
                    plugin_info.restart_count = 0
                else:
                    raise RuntimeError("Health check returned False")

            except Exception as e:
                logger.error(f"Health check failed for '{plugin_name}': {e}")
                self._emit_event(
                    plugin_name,
                    LifecycleEventType.HEALTH_CHECK_FAILED,
                    details={"error": str(e)},
                )

                # Handle failure with restart if configured
                if self.config.enable_auto_restart:
                    await self._handle_plugin_failure(plugin_name, e)
                else:
                    await self._set_state(plugin_name, PluginState.ERROR)
                    plugin_info.error = e

                break

    async def _handle_plugin_failure(self, plugin_name: str, error: Exception) -> None:
        """Handle plugin failure with optional restart."""
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info:
            return

        plugin_info.error = error

        if plugin_info.restart_count >= self.config.max_restart_attempts:
            logger.error(
                f"Plugin '{plugin_name}' exceeded max restart attempts "
                f"({self.config.max_restart_attempts})"
            )
            await self._set_state(plugin_name, PluginState.ERROR)
            return

        plugin_info.restart_count += 1
        logger.info(
            f"Attempting restart {plugin_info.restart_count}/{self.config.max_restart_attempts} "
            f"for plugin '{plugin_name}'"
        )

        self._emit_event(
            plugin_name,
            LifecycleEventType.RESTART_TRIGGERED,
            details={
                "attempt": plugin_info.restart_count,
                "max_attempts": self.config.max_restart_attempts,
                "error": str(error),
            },
        )

        # Clean up and restart
        try:
            await self.cleanup_plugin(plugin_name)
            await asyncio.sleep(self.config.restart_delay)

            # Reset to LOADED state for re-initialization
            await self._set_state(plugin_name, PluginState.UNLOADED)
            await self._set_state(plugin_name, PluginState.LOADING)
            await self._set_state(plugin_name, PluginState.LOADED)

            await self.initialize_plugin(plugin_name)
        except Exception as e:
            logger.error(f"Failed to restart plugin '{plugin_name}': {e}")
            await self._set_state(plugin_name, PluginState.ERROR)

    async def cleanup_plugin(self, plugin_name: str) -> None:
        """Clean up a single plugin.

        Args:
            plugin_name: Name of plugin to clean up
        """
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info:
            return

        # Cancel health check if running
        if plugin_info.health_check_task:
            plugin_info.health_check_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await plugin_info.health_check_task
            plugin_info.health_check_task = None

        # Only cleanup if in appropriate state
        if plugin_info.state not in {
            PluginState.READY,
            PluginState.RUNNING,
            PluginState.ERROR,
        }:
            return

        await self._set_state(plugin_name, PluginState.STOPPING)
        self._emit_event(plugin_name, LifecycleEventType.CLEANUP_STARTED)

        try:
            # Call cleanup hook if available
            if plugin_info.instance and hasattr(plugin_info.instance, "cleanup"):
                logger.info(f"Cleaning up plugin '{plugin_name}'")

                await asyncio.wait_for(
                    plugin_info.instance.cleanup(), timeout=self.config.cleanup_timeout
                )

            await self._set_state(plugin_name, PluginState.STOPPED)
            self._emit_event(plugin_name, LifecycleEventType.CLEANUP_COMPLETED)

        except asyncio.TimeoutError:
            logger.error(
                f"Plugin cleanup timed out after {self.config.cleanup_timeout}s "
                f"for '{plugin_name}'"
            )
            await self._set_state(plugin_name, PluginState.ERROR)
        except Exception as e:
            logger.error(f"Error during cleanup of plugin '{plugin_name}': {e}")
            await self._set_state(plugin_name, PluginState.ERROR)
            plugin_info.error = e

    async def cleanup_all(self, plugin_names: Optional[Set[str]] = None) -> None:
        """Clean up multiple plugins in reverse dependency order.

        Args:
            plugin_names: Optional set of plugin names to clean up
                         (defaults to all registered plugins)
        """
        if plugin_names is None:
            plugin_names = set(self._plugins.keys())

        # Sort by dependencies and reverse for cleanup
        sorted_names = self._topological_sort(plugin_names)
        sorted_names.reverse()

        # Cleanup in reverse order
        for name in sorted_names:
            await self.cleanup_plugin(name)

    async def start_plugin(self, plugin_name: str) -> None:
        """Start a plugin (transition from READY to RUNNING)."""
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info:
            raise ValueError(f"Plugin '{plugin_name}' not registered")

        if plugin_info.state != PluginState.READY:
            raise RuntimeError(
                f"Cannot start plugin '{plugin_name}': "
                f"not in READY state (current: {plugin_info.state.value})"
            )

        await self._set_state(plugin_name, PluginState.RUNNING)

    async def stop_plugin(self, plugin_name: str) -> None:
        """Stop a plugin (transition to cleanup)."""
        await self.cleanup_plugin(plugin_name)

    def get_plugin_state(self, plugin_name: str) -> PluginState:
        """Get current state of a plugin."""
        plugin_info = self._plugins.get(plugin_name)
        if not plugin_info:
            raise ValueError(f"Plugin '{plugin_name}' not registered")

        return plugin_info.state

    def get_plugin_info(self, plugin_name: str) -> Optional[PluginInfo]:
        """Get full plugin information."""
        return self._plugins.get(plugin_name)

    def get_all_states(self) -> Dict[str, PluginState]:
        """Get states of all registered plugins."""
        return {name: info.state for name, info in self._plugins.items()}

    def get_event_history(
        self,
        plugin_name: Optional[str] = None,
        event_type: Optional[LifecycleEventType] = None,
        limit: Optional[int] = None,
    ) -> List[LifecycleEvent]:
        """Get filtered event history.

        Args:
            plugin_name: Optional filter by plugin name
            event_type: Optional filter by event type
            limit: Optional limit on number of events

        Returns:
            List of lifecycle events
        """
        events = self._event_history

        if plugin_name:
            events = [e for e in events if e.plugin_name == plugin_name]

        if event_type:
            events = [e for e in events if e.event_type == event_type]

        if limit:
            events = events[-limit:]

        return events
