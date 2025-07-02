"""Tests for plugin lifecycle management."""

import asyncio
from typing import List

import pytest
from pydantic import BaseModel

from src.core.context import PipelineContext
from src.core.plugin_lifecycle import (
    LifecycleEvent,
    LifecycleEventType,
    PluginInfo,
    PluginLifecycleConfig,
    PluginLifecycleManager,
    PluginState,
)
from src.plugins.plugin_base import PluginBase


class LifecycleTestInputModel(BaseModel):
    """Test input model."""

    value: str


class LifecycleTestOutputModel(BaseModel):
    """Test output model."""

    result: str


class LifecycleTestPlugin(PluginBase):
    """Test plugin for lifecycle testing."""

    NAME = "test-plugin"
    DESCRIPTION = "Test plugin"
    VERSION = "1.0.0"
    InputModel = LifecycleTestInputModel
    OutputModel = LifecycleTestOutputModel

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initialized = False
        self.cleaned_up = False
        self.health_check_count = 0
        self.run_count = 0

    async def initialize(self) -> None:
        """Initialize the plugin."""
        await asyncio.sleep(0.01)  # Simulate work
        self.initialized = True

    async def cleanup(self) -> None:
        """Clean up the plugin."""
        await asyncio.sleep(0.01)  # Simulate work
        self.cleaned_up = True

    async def health_check(self) -> bool:
        """Check plugin health."""
        self.health_check_count += 1
        return True

    async def run(self, context: PipelineContext) -> LifecycleTestOutputModel:
        """Run the plugin."""
        self.run_count += 1
        return LifecycleTestOutputModel(result="test")


class FailingPlugin(LifecycleTestPlugin):
    """Plugin that fails in various ways."""

    def __init__(self, *args, fail_on_init=False, fail_on_health=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fail_on_init = fail_on_init
        self.fail_on_health = fail_on_health

    async def initialize(self) -> None:
        """Initialize with potential failure."""
        if self.fail_on_init:
            raise RuntimeError("Initialization failed")
        await super().initialize()

    async def health_check(self) -> bool:
        """Health check with potential failure."""
        if self.fail_on_health:
            return False
        return await super().health_check()


class TestPluginState:
    """Test plugin state enum and transitions."""

    def test_state_values(self):
        """Test state enum values."""
        assert PluginState.UNLOADED.value == "unloaded"
        assert PluginState.READY.value == "ready"
        assert PluginState.ERROR.value == "error"

    def test_valid_transitions(self):
        """Test valid state transitions."""
        transitions = PluginLifecycleManager.VALID_TRANSITIONS

        # Check some key transitions
        assert PluginState.LOADING in transitions[PluginState.UNLOADED]
        assert PluginState.READY in transitions[PluginState.INITIALIZING]
        assert PluginState.ERROR in transitions[PluginState.READY]


class TestPluginLifecycleManager:
    """Test plugin lifecycle manager."""

    @pytest.fixture()
    def manager(self):
        """Create test lifecycle manager."""
        config = PluginLifecycleConfig(
            initialization_timeout=1.0,
            health_check_interval=0.1,
            health_check_timeout=0.5,
            max_restart_attempts=2,
            restart_delay=0.01,
        )
        return PluginLifecycleManager(config)

    @pytest.fixture()
    def event_collector(self):
        """Create event collector."""
        events: List[LifecycleEvent] = []

        def collect_event(event: LifecycleEvent) -> None:
            events.append(event)

        return events, collect_event

    def test_init(self, manager):
        """Test manager initialization."""
        assert manager.config.initialization_timeout == 1.0
        assert manager.config.health_check_interval == 0.1
        assert len(manager._plugins) == 0

    def test_register_plugin(self, manager):
        """Test plugin registration."""
        manager.register_plugin("test", LifecycleTestPlugin)

        assert "test" in manager._plugins
        info = manager.get_plugin_info("test")
        assert info is not None
        assert info.name == "test"
        assert info.plugin_class == LifecycleTestPlugin
        assert info.state == PluginState.UNLOADED

    def test_register_duplicate(self, manager):
        """Test registering duplicate plugin."""
        manager.register_plugin("test", LifecycleTestPlugin)

        with pytest.raises(ValueError, match="already registered"):
            manager.register_plugin("test", LifecycleTestPlugin)

    def test_register_with_dependencies(self, manager):
        """Test registering plugin with dependencies."""
        manager.register_plugin("base", LifecycleTestPlugin)
        manager.register_plugin("dependent", LifecycleTestPlugin, dependencies={"base"})

        info = manager.get_plugin_info("dependent")
        assert info is not None
        assert "base" in info.dependencies

    @pytest.mark.asyncio()
    async def test_state_transitions(self, manager):
        """Test valid state transitions."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # UNLOADED -> LOADING
        await manager._set_state("test", PluginState.LOADING)
        assert manager.get_plugin_state("test") == PluginState.LOADING

        # LOADING -> LOADED
        await manager._set_state("test", PluginState.LOADED)
        assert manager.get_plugin_state("test") == PluginState.LOADED

        # LOADED -> INITIALIZING
        await manager._set_state("test", PluginState.INITIALIZING)
        assert manager.get_plugin_state("test") == PluginState.INITIALIZING

        # INITIALIZING -> READY
        await manager._set_state("test", PluginState.READY)
        assert manager.get_plugin_state("test") == PluginState.READY

    @pytest.mark.asyncio()
    async def test_invalid_state_transition(self, manager):
        """Test invalid state transitions."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # UNLOADED -> READY (invalid)
        with pytest.raises(ValueError, match="Invalid state transition"):
            await manager._set_state("test", PluginState.READY)

    @pytest.mark.asyncio()
    async def test_initialize_plugin(self, manager):
        """Test plugin initialization."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # Need to set state to LOADED first
        await manager._set_state("test", PluginState.LOADING)
        await manager._set_state("test", PluginState.LOADED)

        await manager.initialize_plugin("test")

        info = manager.get_plugin_info("test")
        assert info is not None
        assert info.state == PluginState.READY
        assert info.instance is not None
        assert info.instance.initialized is True

    @pytest.mark.asyncio()
    async def test_initialize_with_failure(self, manager):
        """Test plugin initialization failure."""
        manager.register_plugin("failing", FailingPlugin)

        # Set up plugin to fail on init
        await manager._set_state("failing", PluginState.LOADING)
        await manager._set_state("failing", PluginState.LOADED)

        # Manually create instance with fail flag
        info = manager.get_plugin_info("failing")
        info.instance = FailingPlugin(fail_on_init=True)

        with pytest.raises(RuntimeError, match="Initialization failed"):
            await manager.initialize_plugin("failing")

        assert manager.get_plugin_state("failing") == PluginState.ERROR
        assert info.error is not None

    @pytest.mark.asyncio()
    async def test_initialize_with_timeout(self, manager):
        """Test plugin initialization timeout."""

        class SlowPlugin(LifecycleTestPlugin):
            async def initialize(self):
                await asyncio.sleep(2.0)  # Longer than timeout

        manager.register_plugin("slow", SlowPlugin)
        await manager._set_state("slow", PluginState.LOADING)
        await manager._set_state("slow", PluginState.LOADED)

        with pytest.raises(asyncio.TimeoutError):
            await manager.initialize_plugin("slow")

        assert manager.get_plugin_state("slow") == PluginState.ERROR

    def test_topological_sort_simple(self, manager):
        """Test topological sort with simple dependencies."""
        manager.register_plugin("a", LifecycleTestPlugin)
        manager.register_plugin("b", LifecycleTestPlugin, dependencies={"a"})
        manager.register_plugin("c", LifecycleTestPlugin, dependencies={"b"})

        sorted_names = manager._topological_sort({"a", "b", "c"})

        # a must come before b, b must come before c
        assert sorted_names.index("a") < sorted_names.index("b")
        assert sorted_names.index("b") < sorted_names.index("c")

    def test_topological_sort_diamond(self, manager):
        """Test topological sort with diamond dependencies."""
        manager.register_plugin("a", LifecycleTestPlugin)
        manager.register_plugin("b", LifecycleTestPlugin, dependencies={"a"})
        manager.register_plugin("c", LifecycleTestPlugin, dependencies={"a"})
        manager.register_plugin("d", LifecycleTestPlugin, dependencies={"b", "c"})

        sorted_names = manager._topological_sort({"a", "b", "c", "d"})

        # a must come first
        assert sorted_names[0] == "a"
        # d must come last
        assert sorted_names[-1] == "d"
        # b and c must come between a and d
        assert sorted_names.index("b") > sorted_names.index("a")
        assert sorted_names.index("c") > sorted_names.index("a")
        assert sorted_names.index("b") < sorted_names.index("d")
        assert sorted_names.index("c") < sorted_names.index("d")

    def test_topological_sort_circular(self, manager):
        """Test topological sort with circular dependencies."""
        manager.register_plugin("a", LifecycleTestPlugin, dependencies={"b"})
        manager.register_plugin("b", LifecycleTestPlugin, dependencies={"c"})
        manager.register_plugin("c", LifecycleTestPlugin, dependencies={"a"})

        with pytest.raises(ValueError, match="Circular dependencies"):
            manager._topological_sort({"a", "b", "c"})

    @pytest.mark.asyncio()
    async def test_initialize_all_with_dependencies(self, manager):
        """Test initializing multiple plugins with dependencies."""
        manager.register_plugin("base", LifecycleTestPlugin)
        manager.register_plugin("mid", LifecycleTestPlugin, dependencies={"base"})
        manager.register_plugin("top", LifecycleTestPlugin, dependencies={"mid"})

        # Set all to LOADED state
        for name in ["base", "mid", "top"]:
            await manager._set_state(name, PluginState.LOADING)
            await manager._set_state(name, PluginState.LOADED)

        await manager.initialize_all()

        # All should be ready
        assert manager.get_plugin_state("base") == PluginState.READY
        assert manager.get_plugin_state("mid") == PluginState.READY
        assert manager.get_plugin_state("top") == PluginState.READY

    @pytest.mark.asyncio()
    async def test_health_check_success(self, manager):
        """Test successful health checks."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # Initialize plugin
        await manager._set_state("test", PluginState.LOADING)
        await manager._set_state("test", PluginState.LOADED)
        await manager.initialize_plugin("test")

        # Wait for a health check
        await asyncio.sleep(0.2)

        info = manager.get_plugin_info("test")
        assert info.instance.health_check_count > 0
        assert info.state == PluginState.READY

    @pytest.mark.asyncio()
    async def test_health_check_failure_with_restart(self, manager):
        """Test health check failure with auto-restart."""
        manager.register_plugin("failing", FailingPlugin)

        # Initialize plugin
        await manager._set_state("failing", PluginState.LOADING)
        await manager._set_state("failing", PluginState.LOADED)

        # Create instance that will fail health checks
        info = manager.get_plugin_info("failing")
        info.instance = FailingPlugin(fail_on_health=True)
        info.state = PluginState.READY

        # Start health check manually
        info.health_check_task = asyncio.create_task(
            manager._health_check_loop("failing")
        )

        # Wait for health check and restart attempt
        await asyncio.sleep(0.3)

        # Should have attempted restart
        assert info.restart_count > 0

    @pytest.mark.asyncio()
    async def test_cleanup_plugin(self, manager):
        """Test plugin cleanup."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # Initialize plugin
        await manager._set_state("test", PluginState.LOADING)
        await manager._set_state("test", PluginState.LOADED)
        await manager.initialize_plugin("test")

        info = manager.get_plugin_info("test")
        assert info.instance.cleaned_up is False

        # Cleanup
        await manager.cleanup_plugin("test")

        assert info.state == PluginState.STOPPED
        assert info.instance.cleaned_up is True

    @pytest.mark.asyncio()
    async def test_cleanup_all_reverse_order(self, manager):
        """Test cleaning up multiple plugins in reverse dependency order."""
        manager.register_plugin("base", LifecycleTestPlugin)
        manager.register_plugin("mid", LifecycleTestPlugin, dependencies={"base"})
        manager.register_plugin("top", LifecycleTestPlugin, dependencies={"mid"})

        # Initialize all
        for name in ["base", "mid", "top"]:
            await manager._set_state(name, PluginState.LOADING)
            await manager._set_state(name, PluginState.LOADED)
        await manager.initialize_all()

        # Track cleanup order
        cleanup_order = []

        # Create wrapper function
        def make_cleanup_wrapper(plugin_name):
            async def cleanup():
                cleanup_order.append(plugin_name)

            return cleanup

        # Patch cleanup methods
        for name in ["base", "mid", "top"]:
            info = manager.get_plugin_info(name)
            info.instance.NAME = name
            info.instance.cleanup = make_cleanup_wrapper(name)

        await manager.cleanup_all()

        # Should cleanup in reverse order: top, mid, base
        assert cleanup_order == ["top", "mid", "base"]

    @pytest.mark.asyncio()
    async def test_start_stop_plugin(self, manager):
        """Test starting and stopping a plugin."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # Initialize
        await manager._set_state("test", PluginState.LOADING)
        await manager._set_state("test", PluginState.LOADED)
        await manager.initialize_plugin("test")

        # Start
        await manager.start_plugin("test")
        assert manager.get_plugin_state("test") == PluginState.RUNNING

        # Stop
        await manager.stop_plugin("test")
        assert manager.get_plugin_state("test") == PluginState.STOPPED

    def test_event_system(self, manager, event_collector):
        """Test event system."""
        events, collect_event = event_collector
        manager.event_callback = collect_event

        manager.register_plugin("test", LifecycleTestPlugin)

        # Check event was emitted
        assert len(events) == 0  # No events for registration

        # State change should emit event
        asyncio.run(manager._set_state("test", PluginState.LOADING))

        assert len(events) == 1
        event = events[0]
        assert event.plugin_name == "test"
        assert event.event_type == LifecycleEventType.STATE_CHANGED
        assert event.old_state == PluginState.UNLOADED
        assert event.new_state == PluginState.LOADING

    def test_get_event_history(self, manager):
        """Test event history filtering."""
        manager.register_plugin("test1", LifecycleTestPlugin)
        manager.register_plugin("test2", LifecycleTestPlugin)

        # Generate some events
        asyncio.run(manager._set_state("test1", PluginState.LOADING))
        asyncio.run(manager._set_state("test2", PluginState.LOADING))
        asyncio.run(manager._set_state("test1", PluginState.LOADED))

        # Get all events
        all_events = manager.get_event_history()
        assert len(all_events) == 3

        # Filter by plugin
        test1_events = manager.get_event_history(plugin_name="test1")
        assert len(test1_events) == 2
        assert all(e.plugin_name == "test1" for e in test1_events)

        # Filter by type
        state_events = manager.get_event_history(
            event_type=LifecycleEventType.STATE_CHANGED
        )
        assert len(state_events) == 3

        # Limit
        limited = manager.get_event_history(limit=2)
        assert len(limited) == 2

    def test_get_all_states(self, manager):
        """Test getting all plugin states."""
        manager.register_plugin("test1", LifecycleTestPlugin)
        manager.register_plugin("test2", LifecycleTestPlugin)

        asyncio.run(manager._set_state("test1", PluginState.LOADING))

        states = manager.get_all_states()
        assert states == {"test1": PluginState.LOADING, "test2": PluginState.UNLOADED}

    @pytest.mark.asyncio()
    async def test_max_restart_attempts(self, manager):
        """Test maximum restart attempts."""
        manager.config.max_restart_attempts = 2
        manager.register_plugin("failing", FailingPlugin)

        info = manager.get_plugin_info("failing")
        info.state = PluginState.READY

        # Simulate multiple failures
        for i in range(3):
            await manager._handle_plugin_failure(
                "failing", RuntimeError(f"Failure {i}")
            )

            if i < 2:
                # Should attempt restart
                assert info.restart_count == i + 1
            else:
                # Should give up
                assert info.state == PluginState.ERROR
                assert info.restart_count == 2

    @pytest.mark.asyncio()
    async def test_concurrent_state_changes(self, manager):
        """Test concurrent state changes are serialized."""
        manager.register_plugin("test", LifecycleTestPlugin)

        # Track state changes
        state_changes = []

        # Monkey-patch _set_state to track calls
        original_set_state = manager._set_state

        async def tracked_set_state(plugin_name, new_state):
            state_changes.append(new_state)
            await original_set_state(plugin_name, new_state)

        manager._set_state = tracked_set_state

        # Try to change state concurrently
        tasks = [
            asyncio.create_task(manager._set_state("test", PluginState.LOADING)),
            asyncio.create_task(manager._set_state("test", PluginState.LOADING)),
        ]

        # One should succeed, one should fail
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # At least one should have succeeded
        assert any(result is None for result in results)

        # Should have recorded state changes
        assert len(state_changes) >= 1
        assert manager.get_plugin_state("test") == PluginState.LOADING


class TestLifecycleEvent:
    """Test lifecycle event class."""

    def test_event_creation(self):
        """Test creating lifecycle event."""
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        event = LifecycleEvent(
            plugin_name="test",
            event_type=LifecycleEventType.STATE_CHANGED,
            timestamp=now,
            old_state=PluginState.UNLOADED,
            new_state=PluginState.LOADING,
            details={"key": "value"},
        )

        assert event.plugin_name == "test"
        assert event.event_type == LifecycleEventType.STATE_CHANGED
        assert event.timestamp == now
        assert event.old_state == PluginState.UNLOADED
        assert event.new_state == PluginState.LOADING
        assert event.details == {"key": "value"}

    def test_event_to_dict(self):
        """Test converting event to dictionary."""
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        event = LifecycleEvent(
            plugin_name="test",
            event_type=LifecycleEventType.INITIALIZATION_STARTED,
            timestamp=now,
        )

        data = event.to_dict()
        assert data["plugin_name"] == "test"
        assert data["event_type"] == "initialization_started"
        assert data["timestamp"] == now.isoformat()
        assert data["old_state"] is None
        assert data["new_state"] is None
        assert data["details"] == {}


class TestPluginInfo:
    """Test plugin info class."""

    def test_plugin_info_creation(self):
        """Test creating plugin info."""
        info = PluginInfo(
            name="test", plugin_class=LifecycleTestPlugin, dependencies={"dep1", "dep2"}
        )

        assert info.name == "test"
        assert info.plugin_class == LifecycleTestPlugin
        assert info.dependencies == {"dep1", "dep2"}
        assert info.state == PluginState.UNLOADED
        assert info.instance is None
        assert info.error is None
        assert info.restart_count == 0
