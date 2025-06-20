"""Tests for plugin loader mixins."""

from typing import Dict, List, Optional, Type

import pytest

from src.core.plugin_loader_base import (
    PluginLoader,
    PluginSource,
)
from src.core.plugin_loader_mixins import (
    AuditLoggingMixin,
    FilesystemDiscoveryMixin,
    ManifestCachingMixin,
    ModuleLoadingMixin,
)
from src.core.plugin_manifest import (
    PluginCompatibility,
    PluginManifest,
    PluginMetadata,
)
from src.plugins.plugin_base import PluginBase


class MockPluginClass(PluginBase):
    """Mock plugin class for testing."""


# Test loader implementations using mixins
class TestFilesystemLoader(FilesystemDiscoveryMixin, PluginLoader):
    """Test loader using FilesystemDiscoveryMixin."""

    def __init__(self):
        PluginLoader.__init__(self)
        FilesystemDiscoveryMixin.__init__(self)

    def get_source_type(self) -> PluginSource:
        return PluginSource.LOCAL_FOLDER

    async def discover_plugins(self) -> List[PluginManifest]:
        # Mock implementation
        return []

    async def _load_plugin_implementation(
        self, plugin_name: str, manifest: PluginManifest
    ) -> tuple[Type, str]:
        return MockPluginClass, "/test/path"


class TestAuditLoader(AuditLoggingMixin, PluginLoader):
    """Test loader using AuditLoggingMixin."""

    def __init__(self):
        PluginLoader.__init__(self)
        self.audit_logs = []

    def get_source_type(self) -> PluginSource:
        return PluginSource.LOCAL_FOLDER

    async def discover_plugins(self) -> List[PluginManifest]:
        return []

    async def _load_plugin_implementation(
        self, plugin_name: str, manifest: PluginManifest
    ) -> tuple[Type, str]:
        return MockPluginClass, "/test/path"

    def _create_audit_log(
        self,
        action: str,
        plugin_name: str,
        success: bool,
        details: Optional[Dict] = None,
    ) -> None:
        # Capture audit logs for testing
        self.audit_logs.append(
            {
                "action": action,
                "plugin_name": plugin_name,
                "success": success,
                "details": details or {},
            }
        )


class TestModuleLoader(ModuleLoadingMixin):
    """Test loader using ModuleLoadingMixin."""

    def __init__(self):
        ModuleLoadingMixin.__init__(self)


class TestManifestCachingLoader(ManifestCachingMixin):
    """Test loader using ManifestCachingMixin."""

    def __init__(self):
        ManifestCachingMixin.__init__(self)


@pytest.mark.unit()
class TestFilesystemDiscoveryMixin:
    """Test FilesystemDiscoveryMixin functionality."""

    @pytest.mark.asyncio()
    async def test_ensure_manifest_discovered_filesystem(self):
        """Test manifest discovery with filesystem cache."""
        loader = TestFilesystemLoader()

        # Create test manifest
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="test-plugin",
                version="1.0.0",
                description="Test plugin",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        # Cache the manifest
        loader._cache_discovered_manifest(manifest)

        # Should find cached manifest
        result = await loader._ensure_manifest_discovered_filesystem("test-plugin")
        assert result == manifest

        # Should return None for unknown plugin
        result = await loader._ensure_manifest_discovered_filesystem("unknown-plugin")
        assert result is None

    @pytest.mark.asyncio()
    async def test_cache_discovered_manifest(self):
        """Test manifest caching."""
        loader = TestFilesystemLoader()

        # Create test manifest
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="cached-plugin",
                version="1.0.0",
                description="Cached plugin",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        # Cache manifest
        loader._cache_discovered_manifest(manifest)

        # Verify it's cached
        assert "cached-plugin" in loader._discovered_manifests
        assert loader._discovered_manifests["cached-plugin"] == manifest


@pytest.mark.unit()
class TestAuditLoggingMixin:
    """Test AuditLoggingMixin functionality."""

    @pytest.mark.asyncio()
    async def test_finalize_plugin_load_with_audit(self):
        """Test finalize with audit logging."""
        loader = TestAuditLoader()

        # Create test manifest
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="audit-test",
                version="1.0.0",
                description="Audit test plugin",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        # Call finalize with audit
        await loader._finalize_plugin_load_with_audit(
            "audit-test",
            manifest,
            MockPluginClass,
            "/test/path",
            False,
            audit_details={"custom": "value"},
        )

        # Verify audit log was created
        assert len(loader.audit_logs) == 1
        log = loader.audit_logs[0]
        assert log["action"] == "load_plugin"
        assert log["plugin_name"] == "audit-test"
        assert log["success"] is True
        assert log["details"]["custom"] == "value"
        assert log["details"]["path"] == "/test/path"
        assert log["details"]["lazy"] is False

    @pytest.mark.asyncio()
    async def test_finalize_plugin_load_with_audit_minimal(self):
        """Test finalize with minimal audit details."""
        loader = TestAuditLoader()

        # Create test manifest
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="minimal-audit",
                version="1.0.0",
                description="Minimal audit test",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        # Call finalize without custom details
        await loader._finalize_plugin_load_with_audit(
            "minimal-audit",
            manifest,
            MockPluginClass,
            "/test/path",
            True,
        )

        # Verify audit log was created with defaults
        assert len(loader.audit_logs) == 1
        log = loader.audit_logs[0]
        assert log["details"]["path"] == "/test/path"
        assert log["details"]["lazy"] is True


@pytest.mark.unit()
class TestModuleLoadingMixin:
    """Test ModuleLoadingMixin functionality."""

    def test_get_cached_module(self):
        """Test module cache retrieval."""
        loader = TestModuleLoader()

        # Cache a module
        loader._cache_module("test-plugin", MockPluginClass)

        # Should retrieve cached module when hot reload is disabled
        result = loader._get_cached_module("test-plugin", enable_hot_reload=False)
        assert result == MockPluginClass

        # Should return None when hot reload is enabled
        result = loader._get_cached_module("test-plugin", enable_hot_reload=True)
        assert result is None

        # Should return None for unknown plugin
        result = loader._get_cached_module("unknown-plugin", enable_hot_reload=False)
        assert result is None

    def test_cache_module(self):
        """Test module caching."""
        loader = TestModuleLoader()

        # Cache module
        loader._cache_module("cached-plugin", MockPluginClass)

        # Verify it's cached
        assert "cached-plugin" in loader._module_cache
        assert loader._module_cache["cached-plugin"] == MockPluginClass

    def test_generate_module_name(self):
        """Test module name generation."""
        loader = TestModuleLoader()

        # Test with default prefix
        name = loader._generate_module_name("test-plugin")
        assert name == "praxis_plugin_test_plugin"

        # Test with custom prefix
        name = loader._generate_module_name("my-cool-plugin", prefix="custom")
        assert name == "custom_my_cool_plugin"

        # Test hyphen to underscore conversion
        name = loader._generate_module_name("multi-word-plugin")
        assert name == "praxis_plugin_multi_word_plugin"


@pytest.mark.unit()
class TestManifestCachingMixin:
    """Test ManifestCachingMixin functionality."""

    def test_cache_manifest(self):
        """Test manifest caching."""
        loader = TestManifestCachingLoader()

        # Create test manifest
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="test-manifest",
                version="1.0.0",
                description="Test manifest",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        # Cache manifest
        loader._cache_manifest("test-plugin", manifest)

        # Verify it's cached
        cached = loader._get_cached_manifest("test-plugin")
        assert cached == manifest

        # Verify timestamp was set
        assert loader._cache_timestamp is not None

    def test_get_cached_manifest(self):
        """Test manifest retrieval from cache."""
        loader = TestManifestCachingLoader()

        # Should return None for uncached plugin
        result = loader._get_cached_manifest("unknown-plugin")
        assert result is None

        # Create and cache manifest
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="cached",
                version="1.0.0",
                description="Cached",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        loader._cache_manifest("cached", manifest)

        # Should retrieve cached manifest
        result = loader._get_cached_manifest("cached")
        assert result == manifest

    def test_clear_manifest_cache(self):
        """Test clearing manifest cache."""
        loader = TestManifestCachingLoader()

        # Create and cache manifests
        manifest1 = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="plugin1",
                version="1.0.0",
                description="Plugin 1",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        manifest2 = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="plugin2",
                version="1.0.0",
                description="Plugin 2",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            capabilities=[],
            dependencies=[],
            entrypoints=[],
        )

        loader._cache_manifest("plugin1", manifest1)
        loader._cache_manifest("plugin2", manifest2)

        # Verify cache has entries
        assert len(loader._manifest_cache) == 2
        assert loader._cache_timestamp is not None

        # Clear cache
        loader._clear_manifest_cache()

        # Verify cache is empty
        assert len(loader._manifest_cache) == 0
        assert loader._cache_timestamp is None
        assert loader._get_cached_manifest("plugin1") is None
        assert loader._get_cached_manifest("plugin2") is None
