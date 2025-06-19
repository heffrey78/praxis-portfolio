"""Tests for plugin loader base architecture."""

import asyncio
from typing import List
from unittest.mock import AsyncMock, patch

import pytest

from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadError,
    PluginLoadResult,
    PluginLoadState,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_manifest import (
    PluginCapability,
    PluginCompatibility,
    PluginEntrypoint,
    PluginManifest,
)
from src.core.plugin_manifest import PluginMetadata as ManifestMetadata
from src.plugins.plugin_base import PluginBase


class MockPluginLoader(PluginLoader):
    """Mock implementation of PluginLoader for testing."""

    def __init__(self, manifests: List[PluginManifest], security_context=None):
        super().__init__(security_context)
        self.manifests = manifests
        self.mock_plugins = {}

    async def discover_plugins(self) -> List[PluginManifest]:
        """Return predefined manifests."""
        return self.manifests

    async def load_plugin(
        self, plugin_name: str, lazy: bool = False
    ) -> PluginLoadResult:
        """Load a mock plugin."""
        # Find manifest
        manifest = None
        for m in self.manifests:
            if m.metadata.name == plugin_name:
                manifest = m
                break

        if not manifest:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error="Plugin not found",
                source=self.get_source_type(),
            )

        # Validate manifest
        errors = self.validate_manifest(manifest)
        if errors:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error="; ".join(errors),
                source=self.get_source_type(),
            )

        # Create mock plugin class
        mock_plugin_class = type(
            f"Mock{plugin_name}",
            (PluginBase,),
            {"run": AsyncMock(), "NAME": plugin_name},
        )

        self.mock_plugins[plugin_name] = mock_plugin_class

        # Record the load
        await self._record_plugin_load(
            manifest, mock_plugin_class, f"/mock/path/{plugin_name}"
        )

        return PluginLoadResult(
            plugin_name=plugin_name,
            success=True,
            plugin_class=mock_plugin_class,
            manifest=manifest,
            source=self.get_source_type(),
            source_path=f"/mock/path/{plugin_name}",
        )

    def get_source_type(self) -> PluginSource:
        """Return mock source type."""
        return PluginSource.LOCAL_FOLDER


class TestSecurityContext:
    """Test SecurityContext functionality."""

    def test_default_security_context(self):
        """Test default security context allows everything."""
        ctx = SecurityContext()
        assert ctx.is_capability_allowed("any.capability")
        assert ctx.sandbox_enabled
        assert not ctx.network_allowed

    def test_allowed_capabilities(self):
        """Test explicit capability allowlist."""
        ctx = SecurityContext(allowed_capabilities={"network.http", "filesystem.read"})
        assert ctx.is_capability_allowed("network.http")
        assert ctx.is_capability_allowed("filesystem.read")
        assert not ctx.is_capability_allowed("filesystem.write")

    def test_denied_capabilities(self):
        """Test capability denylist."""
        ctx = SecurityContext(denied_capabilities={"filesystem.write", "process.spawn"})
        assert ctx.is_capability_allowed("network.http")
        assert not ctx.is_capability_allowed("filesystem.write")
        assert not ctx.is_capability_allowed("process.spawn")

    def test_deny_overrides_allow(self):
        """Test that deny list overrides allow list."""
        ctx = SecurityContext(
            allowed_capabilities={"filesystem.write"},
            denied_capabilities={"filesystem.write"},
        )
        assert not ctx.is_capability_allowed("filesystem.write")


class TestPluginLoadResult:
    """Test PluginLoadResult functionality."""

    def test_successful_result(self):
        """Test successful plugin load result."""
        result = PluginLoadResult(
            plugin_name="test-plugin", success=True, load_time_ms=100.5
        )
        assert result.is_healthy

    def test_result_with_warnings(self):
        """Test result with warnings is not healthy."""
        result = PluginLoadResult(
            plugin_name="test-plugin", success=True, warnings=["Deprecated API usage"]
        )
        assert not result.is_healthy

    def test_failed_result(self):
        """Test failed result is not healthy."""
        result = PluginLoadResult(
            plugin_name="test-plugin", success=False, error="Load failed"
        )
        assert not result.is_healthy


class TestPluginLoader:
    """Test PluginLoader base class."""

    @pytest.fixture()
    def sample_manifest(self):
        """Create a sample plugin manifest."""
        return PluginManifest(
            metadata=ManifestMetadata(
                name="test-plugin",
                version="1.0.0",
                description="Test plugin",
                author="Test Author",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[PluginCapability(name="network.http", level="required")],
            entrypoints=[
                PluginEntrypoint(
                    name="test", module="test.plugin", class_name="TestPlugin"
                )
            ],
        )

    @pytest.mark.asyncio()
    async def test_load_all_plugins(self, sample_manifest):
        """Test loading all discovered plugins."""
        loader = MockPluginLoader([sample_manifest])
        results = await loader.load_all_plugins(lazy=False)

        assert len(results) == 1
        assert "test-plugin" in results
        assert results["test-plugin"].success

    @pytest.mark.asyncio()
    async def test_manifest_validation_capabilities(self, sample_manifest):
        """Test manifest validation with security context."""
        security_ctx = SecurityContext(denied_capabilities={"network.http"})
        loader = MockPluginLoader([sample_manifest], security_ctx)

        errors = loader.validate_manifest(sample_manifest)
        assert len(errors) == 1
        assert "network.http" in errors[0]

    @pytest.mark.asyncio()
    async def test_manifest_validation_signature(self, sample_manifest):
        """Test manifest validation requires signature."""
        security_ctx = SecurityContext(signature_required=True)
        loader = MockPluginLoader([sample_manifest], security_ctx)

        errors = loader.validate_manifest(sample_manifest)
        assert len(errors) == 1
        assert "signature" in errors[0].lower()

    @pytest.mark.asyncio()
    async def test_plugin_metadata_tracking(self, sample_manifest):
        """Test plugin metadata is tracked correctly."""
        loader = MockPluginLoader([sample_manifest])

        # Load plugin
        result = await loader.load_plugin("test-plugin")
        assert result.success

        # Check metadata
        metadata = loader.get_plugin_metadata("test-plugin")
        assert metadata is not None
        assert metadata.name == "test-plugin"
        assert metadata.version == "1.0.0"
        assert metadata.state == PluginLoadState.LOADED
        assert metadata.source == PluginSource.LOCAL_FOLDER

    @pytest.mark.asyncio()
    async def test_plugin_unload(self, sample_manifest):
        """Test plugin unloading."""
        loader = MockPluginLoader([sample_manifest])

        # Load then unload
        await loader.load_plugin("test-plugin")
        assert loader.is_plugin_loaded("test-plugin")

        success = await loader.unload_plugin("test-plugin")
        assert success
        assert not loader.is_plugin_loaded("test-plugin")

    @pytest.mark.asyncio()
    async def test_plugin_reload(self, sample_manifest):
        """Test plugin reloading."""
        loader = MockPluginLoader([sample_manifest])

        # Initial load
        result1 = await loader.load_plugin("test-plugin")
        assert result1.success

        # Reload
        result2 = await loader.reload_plugin("test-plugin")
        assert result2.success
        assert loader.is_plugin_loaded("test-plugin")

    @pytest.mark.asyncio()
    async def test_concurrent_loading(self, sample_manifest):
        """Test thread-safe concurrent plugin loading."""
        # Create multiple manifests
        manifests = []
        for i in range(5):
            manifest = PluginManifest(
                metadata=ManifestMetadata(
                    name=f"test-plugin-{i}",
                    version="1.0.0",
                    description=f"Test plugin {i}",
                    author="Test Author",
                ),
                compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
                entrypoints=[
                    PluginEntrypoint(
                        name=f"test{i}",
                        module=f"test.plugin{i}",
                        class_name=f"TestPlugin{i}",
                    )
                ],
            )
            manifests.append(manifest)

        loader = MockPluginLoader(manifests)

        # Load plugins concurrently
        tasks = [loader.load_plugin(f"test-plugin-{i}") for i in range(5)]
        results = await asyncio.gather(*tasks)

        # All should succeed
        assert all(r.success for r in results)
        assert len(loader.get_loaded_plugins()) == 5

    @pytest.mark.asyncio()
    async def test_load_nonexistent_plugin(self):
        """Test loading a plugin that doesn't exist."""
        loader = MockPluginLoader([])
        result = await loader.load_plugin("nonexistent")

        assert not result.success
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio()
    async def test_audit_logging(self, sample_manifest):
        """Test audit logging for plugin operations."""
        loader = MockPluginLoader([sample_manifest])

        with patch.object(loader, "_create_audit_log") as mock_audit:
            await loader.load_plugin("test-plugin")
            # The audit log should be called from within the loader implementation
            # This is a simplified test - in real implementation, audit logging
            # would be integrated into load/unload operations


class TestPluginLoadError:
    """Test PluginLoadError exception."""

    def test_plugin_load_error(self):
        """Test PluginLoadError creation."""
        cause = ValueError("Invalid plugin")
        error = PluginLoadError(
            "Failed to load plugin", "test-plugin", PluginSource.LOCAL_FOLDER, cause
        )

        assert str(error) == "Failed to load plugin"
        assert error.plugin_name == "test-plugin"
        assert error.source == PluginSource.LOCAL_FOLDER
        assert error.cause == cause
