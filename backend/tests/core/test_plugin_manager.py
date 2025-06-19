"""Tests for plugin manager."""

import asyncio
from typing import List
from unittest.mock import AsyncMock

import pytest

from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadResult,
    PluginLoadState,
    PluginMetadata,
    PluginSource,
)
from src.core.plugin_manager import PluginManager
from src.core.plugin_manifest import (
    PluginCompatibility,
    PluginEntrypoint,
    PluginManifest,
)
from src.core.plugin_manifest import PluginMetadata as ManifestMetadata
from src.plugins.plugin_base import PluginBase


class MockPluginLoader(PluginLoader):
    """Mock plugin loader for testing."""

    def __init__(self, source: PluginSource, manifests: List[PluginManifest]):
        super().__init__()
        self.source = source
        self.manifests = manifests
        self.loaded_plugins = {}

    async def discover_plugins(self) -> List[PluginManifest]:
        return self.manifests

    async def load_plugin(
        self, plugin_name: str, lazy: bool = False
    ) -> PluginLoadResult:
        # Find manifest
        manifest = next(
            (m for m in self.manifests if m.metadata.name == plugin_name), None
        )
        if not manifest:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error="Not found",
                source=self.source,
            )

        # Create mock plugin
        mock_class = type(f"Mock{plugin_name}", (PluginBase,), {"run": AsyncMock()})
        self.loaded_plugins[plugin_name] = mock_class

        # Record load
        await self._record_plugin_load(manifest, mock_class)

        return PluginLoadResult(
            plugin_name=plugin_name,
            success=True,
            plugin_class=mock_class,
            manifest=manifest,
            source=self.source,
        )

    def get_source_type(self) -> PluginSource:
        return self.source


class TestPluginManager:
    """Test PluginManager functionality."""

    @pytest.fixture()
    def sample_manifests(self):
        """Create sample plugin manifests."""
        manifests = []
        for i in range(3):
            manifest = PluginManifest(
                metadata=ManifestMetadata(
                    name=f"plugin-{i}",
                    version="1.0.0",
                    description=f"Plugin {i}",
                    author="Test",
                ),
                compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
                entrypoints=[
                    PluginEntrypoint(
                        name=f"plugin{i}",
                        module=f"test.plugin{i}",
                        class_name=f"Plugin{i}",
                    )
                ],
            )
            manifests.append(manifest)
        return manifests

    @pytest.mark.asyncio()
    async def test_register_loader(self):
        """Test registering plugin loaders."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, [])

        manager.register_loader(loader)
        assert PluginSource.LOCAL_FOLDER in manager._loaders

    @pytest.mark.asyncio()
    async def test_initialize(self, sample_manifests):
        """Test manager initialization."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        await manager.initialize(lazy=False)

        assert manager._initialized
        assert len(manager._plugin_registry) == 3

    @pytest.mark.asyncio()
    async def test_discover_all_plugins(self, sample_manifests):
        """Test discovering plugins from all sources."""
        manager = PluginManager()

        # Register multiple loaders
        loader1 = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests[:2])
        loader2 = MockPluginLoader(PluginSource.PACKAGE, sample_manifests[2:])

        manager.register_loader(loader1)
        manager.register_loader(loader2)

        manifests = await manager.discover_all_plugins()
        assert len(manifests) == 3

    @pytest.mark.asyncio()
    async def test_load_specific_plugin(self, sample_manifests):
        """Test loading a specific plugin."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        await manager.initialize()

        result = await manager.load_plugin("plugin-1")
        assert result.success
        assert result.plugin_class is not None

    @pytest.mark.asyncio()
    async def test_plugin_not_found(self):
        """Test loading non-existent plugin."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, [])
        manager.register_loader(loader)

        await manager.initialize()

        result = await manager.load_plugin("nonexistent")
        assert not result.success
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio()
    async def test_duplicate_plugin_handling(self, sample_manifests):
        """Test handling duplicate plugins from different sources."""
        manager = PluginManager()

        # Same plugin in two sources
        loader1 = MockPluginLoader(PluginSource.LOCAL_FOLDER, [sample_manifests[0]])
        loader2 = MockPluginLoader(PluginSource.PACKAGE, [sample_manifests[0]])

        manager.register_loader(loader1)
        manager.register_loader(loader2)

        await manager.initialize(lazy=False)

        # Should only have one instance
        assert len(manager._plugin_registry) == 1
        assert "plugin-0" in manager._plugin_registry

    @pytest.mark.asyncio()
    async def test_unload_plugin(self, sample_manifests):
        """Test unloading a plugin."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        await manager.initialize(lazy=False)

        # Unload plugin
        success = await manager.unload_plugin("plugin-1")
        assert success
        assert "plugin-1" not in manager._plugin_registry

    @pytest.mark.asyncio()
    async def test_reload_plugin(self, sample_manifests):
        """Test reloading a plugin."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        await manager.initialize(lazy=False)

        # Reload plugin
        result = await manager.reload_plugin("plugin-1")
        assert result.success
        assert "plugin-1" in manager._plugin_registry

    def test_get_plugin(self, sample_manifests):
        """Test getting a plugin class."""
        manager = PluginManager()

        # Manually add a plugin to registry
        mock_class = type("MockPlugin", (PluginBase,), {})
        metadata = PluginMetadata(
            name="test-plugin",
            version="1.0.0",
            load_time=datetime.now(),
            source=PluginSource.LOCAL_FOLDER,
            source_path="/test",
            state=PluginLoadState.LOADED,
            manifest=sample_manifests[0],
            plugin_class=mock_class,
        )
        manager._plugin_registry["test-plugin"] = metadata

        # Get plugin
        plugin_class = manager.get_plugin("test-plugin")
        assert plugin_class == mock_class

    def test_get_plugins_by_capability(self, sample_manifests):
        """Test getting plugins by capability."""
        from src.core.plugin_manifest import PluginCapability

        manager = PluginManager()

        # Add capability to manifest
        manifest = sample_manifests[0]
        manifest.capabilities = [PluginCapability(name="test.capability")]

        # Add to registry
        metadata = PluginMetadata(
            name="test-plugin",
            version="1.0.0",
            load_time=datetime.now(),
            source=PluginSource.LOCAL_FOLDER,
            source_path="/test",
            state=PluginLoadState.LOADED,
            manifest=manifest,
            plugin_class=type("Mock", (PluginBase,), {}),
        )
        manager._plugin_registry["test-plugin"] = metadata

        # Get by capability
        plugins = manager.get_plugins_by_capability("test.capability")
        assert "test-plugin" in plugins

    def test_get_plugins_by_source(self, sample_manifests):
        """Test getting plugins by source."""
        manager = PluginManager()

        # Add plugins from different sources
        for i, source in enumerate([PluginSource.LOCAL_FOLDER, PluginSource.PACKAGE]):
            metadata = PluginMetadata(
                name=f"plugin-{i}",
                version="1.0.0",
                load_time=datetime.now(),
                source=source,
                source_path=f"/test/{i}",
                state=PluginLoadState.LOADED,
                manifest=sample_manifests[i],
                plugin_class=type(f"Mock{i}", (PluginBase,), {}),
            )
            manager._plugin_registry[f"plugin-{i}"] = metadata

        # Get by source
        local_plugins = manager.get_plugins_by_source(PluginSource.LOCAL_FOLDER)
        assert "plugin-0" in local_plugins
        assert "plugin-1" not in local_plugins

    def test_get_plugin_stats(self, sample_manifests):
        """Test getting plugin statistics."""
        manager = PluginManager()

        # Add some plugins with different states
        for i, state in enumerate(
            [PluginLoadState.LOADED, PluginLoadState.LOADED, PluginLoadState.FAILED]
        ):
            metadata = PluginMetadata(
                name=f"plugin-{i}",
                version="1.0.0",
                load_time=datetime.now(),
                source=PluginSource.LOCAL_FOLDER,
                source_path=f"/test/{i}",
                state=state,
                manifest=sample_manifests[i],
                plugin_class=type(f"Mock{i}", (PluginBase,), {}),
                error_count=i,
                total_execution_time_ms=100.0 * i,
            )
            manager._plugin_registry[f"plugin-{i}"] = metadata

        stats = manager.get_plugin_stats()

        assert stats["total_plugins"] == 3
        assert stats["by_source"]["local_folder"] == 3
        assert stats["by_state"]["loaded"] == 2
        assert stats["by_state"]["failed"] == 1
        assert stats["total_errors"] == 3  # 0 + 1 + 2
        assert stats["total_execution_time_ms"] == 300.0  # 0 + 100 + 200

    @pytest.mark.asyncio()
    async def test_shutdown(self, sample_manifests):
        """Test manager shutdown."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        await manager.initialize(lazy=False)
        assert len(manager._plugin_registry) > 0

        await manager.shutdown()

        assert len(manager._plugin_registry) == 0
        assert not manager._initialized

    @pytest.mark.asyncio()
    async def test_concurrent_operations(self, sample_manifests):
        """Test thread safety of concurrent operations."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        await manager.initialize()

        # Concurrent loads
        tasks = [
            manager.load_plugin("plugin-0"),
            manager.load_plugin("plugin-1"),
            manager.load_plugin("plugin-2"),
        ]
        results = await asyncio.gather(*tasks)

        assert all(r.success for r in results)

    @pytest.mark.asyncio()
    async def test_initialization_idempotent(self, sample_manifests):
        """Test that initialization is idempotent."""
        manager = PluginManager()
        loader = MockPluginLoader(PluginSource.LOCAL_FOLDER, sample_manifests)
        manager.register_loader(loader)

        # Initialize multiple times
        await manager.initialize()
        initial_count = len(manager._plugin_registry)

        await manager.initialize()
        await manager.initialize()

        # Should not duplicate plugins
        assert len(manager._plugin_registry) == initial_count


# Import datetime for the test
from datetime import datetime
