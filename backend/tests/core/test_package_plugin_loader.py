"""Tests for package-based plugin loader."""

from typing import Any
from unittest.mock import Mock, patch

import pytest

from src.core.plugin_loader_base import PluginLoadError, PluginSource, SecurityContext
from src.core.plugin_manifest import (
    PluginCompatibility,
    PluginEntrypoint,
    PluginManifest,
    PluginMetadata,
)
from src.core.plugin_package_loader import PackagePluginLoader
from src.plugins.plugin_base import PluginBase


class MockPlugin(PluginBase):
    """Mock plugin for testing."""

    NAME = "mock-plugin"
    VERSION = "1.0.0"

    async def run(self, context: Any) -> Any:
        """Mock run method."""
        return {"result": "success"}


@pytest.fixture()
def security_context():
    """Create a security context."""
    return SecurityContext()


@pytest.fixture()
def package_loader(security_context):
    """Create a package plugin loader."""
    return PackagePluginLoader(security_context=security_context)


@pytest.fixture()
def mock_manifest():
    """Create a mock manifest."""
    return PluginManifest(
        api_version="praxis/v1",
        kind="PluginManifest",
        metadata=PluginMetadata(
            name="mock-plugin",
            version="1.0.0",
            description="Mock plugin for testing",
            author="Test Author",
            author_email="test@example.com",
        ),
        compatibility=PluginCompatibility(praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"),
        entrypoints=[
            PluginEntrypoint(
                name="mock-plugin", module="mock_plugin.plugin", class_name="MockPlugin"
            )
        ],
    )


class TestPackagePluginLoader:
    """Test PackagePluginLoader functionality."""

    def test_get_source_type(self, package_loader):
        """Test that loader returns correct source type."""
        assert package_loader.get_source_type() == PluginSource.PACKAGE

    @pytest.mark.asyncio()
    async def test_discover_plugins_empty(self, package_loader):
        """Test plugin discovery with no entry points."""
        with patch("importlib.metadata.entry_points", return_value=[]):
            manifests = await package_loader.discover_plugins()
            assert manifests == []

    @pytest.mark.asyncio()
    async def test_discover_plugins_with_entry_point(
        self, package_loader, mock_manifest, tmp_path
    ):
        """Test plugin discovery with valid entry point."""
        # Create actual manifest file in temp directory
        plugin_dir = tmp_path / "mock_plugin"
        plugin_dir.mkdir()
        manifest_file = plugin_dir / "praxis_plugin.yaml"
        manifest_file.write_text("dummy content")

        # Mock entry point
        mock_ep = Mock()
        mock_ep.name = "mock-plugin"
        mock_ep.value = "mock_plugin"

        # Mock module with __file__ attribute pointing to temp dir
        mock_module = Mock()
        mock_module.__file__ = str(plugin_dir / "__init__.py")

        with (
            patch("importlib.metadata.entry_points", return_value=[mock_ep]),
            patch("importlib.import_module", return_value=mock_module),
            patch.object(
                package_loader.manifest_parser, "parse_yaml", return_value=mock_manifest
            ),
        ):
            manifests = await package_loader.discover_plugins()
            assert len(manifests) == 1
            assert manifests[0].metadata.name == "mock-plugin"

    @pytest.mark.asyncio()
    async def test_discover_plugins_cache(
        self, package_loader, mock_manifest, tmp_path
    ):
        """Test that manifests are cached after discovery."""
        # Create actual manifest file in temp directory
        plugin_dir = tmp_path / "mock_plugin"
        plugin_dir.mkdir()
        manifest_file = plugin_dir / "praxis_plugin.yaml"
        manifest_file.write_text("dummy content")

        # Mock entry point
        mock_ep = Mock()
        mock_ep.name = "mock-plugin"
        mock_ep.value = "mock_plugin"

        # Mock module with __file__ attribute pointing to temp dir
        mock_module = Mock()
        mock_module.__file__ = str(plugin_dir / "__init__.py")

        with (
            patch("importlib.metadata.entry_points", return_value=[mock_ep]),
            patch("importlib.import_module", return_value=mock_module),
            patch.object(
                package_loader.manifest_parser, "parse_yaml", return_value=mock_manifest
            ),
        ):
            # First discovery
            manifests1 = await package_loader.discover_plugins()

            # Second discovery should use cache
            manifests2 = await package_loader.discover_plugins()

            assert manifests1 == manifests2
            # Check that manifest is cached using the mixin's method
            cached_manifest = package_loader._get_cached_manifest("mock-plugin")
            assert cached_manifest is not None
            assert cached_manifest.metadata.name == "mock-plugin"

    @pytest.mark.asyncio()
    async def test_discover_plugins_no_manifest(self, package_loader):
        """Test plugin discovery when manifest file is missing."""
        # Mock entry point
        mock_ep = Mock()
        mock_ep.name = "mock-plugin"
        mock_ep.value = "mock_plugin"

        # Mock module
        mock_module = Mock()
        mock_module.__file__ = "/path/to/mock_plugin/__init__.py"

        with (
            patch("importlib.metadata.entry_points", return_value=[mock_ep]),
            patch("importlib.import_module", return_value=mock_module),
            patch("pathlib.Path.exists", return_value=False),
        ):
            manifests = await package_loader.discover_plugins()
            assert manifests == []

    @pytest.mark.asyncio()
    async def test_load_plugin_not_found(self, package_loader):
        """Test loading a plugin that doesn't exist."""
        result = await package_loader.load_plugin("nonexistent-plugin")
        assert not result.success
        assert "Plugin 'nonexistent-plugin' not found" in result.error

    @pytest.mark.asyncio()
    async def test_load_plugin_success(self, package_loader, mock_manifest, tmp_path):
        """Test successful plugin loading."""
        # Create actual manifest file in temp directory
        plugin_dir = tmp_path / "mock_plugin"
        plugin_dir.mkdir()
        manifest_file = plugin_dir / "praxis_plugin.yaml"
        manifest_file.write_text("dummy content")

        # Mock entry point for discovery
        mock_ep = Mock()
        mock_ep.name = "mock-plugin"
        mock_ep.value = "mock_plugin"

        # Mock module
        mock_module = Mock()
        mock_module.__file__ = str(plugin_dir / "__init__.py")
        mock_module.MockPlugin = MockPlugin

        with (
            patch("importlib.metadata.entry_points", return_value=[mock_ep]),
            patch("importlib.import_module", return_value=mock_module),
            patch.object(
                package_loader.manifest_parser, "parse_yaml", return_value=mock_manifest
            ),
        ):
            # Discover first to populate cache
            await package_loader.discover_plugins()

            # Load plugin
            result = await package_loader.load_plugin("mock-plugin")
            assert result.success
            assert result.plugin_class == MockPlugin
            assert result.manifest == mock_manifest
            assert result.load_time_ms > 0

    @pytest.mark.asyncio()
    async def test_load_plugin_no_entrypoints(self, package_loader, tmp_path):
        """Test loading plugin with no entrypoints in manifest."""
        # Create actual manifest file in temp directory
        plugin_dir = tmp_path / "mock_plugin"
        plugin_dir.mkdir()
        manifest_file = plugin_dir / "praxis_plugin.yaml"
        manifest_file.write_text("dummy content")

        # Create manifest with no entrypoints
        manifest_no_ep = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=PluginMetadata(
                name="mock-plugin",
                version="1.0.0",
                description="Mock plugin for testing",
                author="Test Author",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            entrypoints=[],
        )

        # Mock entry point
        mock_ep = Mock()
        mock_ep.name = "mock-plugin"
        mock_ep.value = "mock_plugin"

        # Mock module
        mock_module = Mock()
        mock_module.__file__ = str(plugin_dir / "__init__.py")

        with (
            patch("importlib.metadata.entry_points", return_value=[mock_ep]),
            patch("importlib.import_module", return_value=mock_module),
            patch.object(
                package_loader.manifest_parser,
                "parse_yaml",
                return_value=manifest_no_ep,
            ),
        ):
            # Discover first
            await package_loader.discover_plugins()

            # Load plugin - should raise PluginLoadError
            with pytest.raises(PluginLoadError) as exc_info:
                await package_loader.load_plugin("mock-plugin")
            assert "does not declare any entrypoints" in str(exc_info.value)

    @pytest.mark.asyncio()
    async def test_load_plugin_import_error(
        self, package_loader, mock_manifest, tmp_path
    ):
        """Test plugin loading with import error."""
        # Create actual manifest file in temp directory
        plugin_dir = tmp_path / "mock_plugin"
        plugin_dir.mkdir()
        manifest_file = plugin_dir / "praxis_plugin.yaml"
        manifest_file.write_text("dummy content")

        # Mock entry point
        mock_ep = Mock()
        mock_ep.name = "mock-plugin"
        mock_ep.value = "mock_plugin"

        # Mock module for discovery
        mock_module = Mock()
        mock_module.__file__ = str(plugin_dir / "__init__.py")

        with (
            patch("importlib.metadata.entry_points", return_value=[mock_ep]),
            patch("importlib.import_module") as mock_import,
        ):
            # First call succeeds (discovery), second fails (loading)
            mock_import.side_effect = [mock_module, ImportError("Module not found")]

            with patch.object(
                package_loader.manifest_parser, "parse_yaml", return_value=mock_manifest
            ):
                # Discover first
                await package_loader.discover_plugins()

                # Load plugin - should raise PluginLoadError
                with pytest.raises(PluginLoadError) as exc_info:
                    await package_loader.load_plugin("mock-plugin")
                assert "Failed to load plugin" in str(exc_info.value)
