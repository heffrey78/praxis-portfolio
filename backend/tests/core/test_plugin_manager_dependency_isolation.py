"""Integration tests for plugin manager with dependency isolation."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from src.core.plugin_loader_base import (
    PluginLoadResult,
    PluginLoadState,
    PluginManifest,
    PluginMetadata,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_manager import PluginManager
from src.core.plugin_manifest import (
    PluginCompatibility,
    PluginDependency,
)
from src.core.plugin_manifest import (
    PluginMetadata as ManifestMetadata,
)
from src.plugins.plugin_base import PluginBase


class TestPluginManagerDependencyIsolation:
    """Test plugin manager with dependency isolation enabled."""

    @pytest.fixture()
    def temp_dir(self):
        """Create a temporary directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture()
    def manager_with_isolation(self, temp_dir):
        """Create plugin manager with dependency isolation enabled."""
        env_path = temp_dir / "environments"
        return PluginManager(
            security_context=SecurityContext(),
            enable_dependency_isolation=True,
            dependency_base_path=env_path,
        )

    @pytest.mark.asyncio()
    async def test_load_plugin_with_isolation(self, manager_with_isolation):
        """Test loading plugin with dependency isolation."""
        # Create mock loader
        mock_loader = Mock()
        mock_loader.get_source_type.return_value = PluginSource.LOCAL_FOLDER

        # Create manifest with dependencies
        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=ManifestMetadata(
                name="test-plugin",
                version="1.0.0",
                description="Test plugin",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            dependencies=[
                PluginDependency(name="requests", version="==2.28.0"),
                PluginDependency(name="pydantic", version=">=2.0.0"),
            ],
            entrypoints=[],
        )

        # Mock plugin discovery
        async def mock_discover():
            return [manifest]

        mock_loader.discover_plugins = Mock(side_effect=mock_discover)

        # Mock successful plugin load
        plugin_class = type("TestPlugin", (PluginBase,), {})
        load_result = PluginLoadResult(
            plugin_name="test-plugin",
            success=True,
            plugin_class=plugin_class,
            manifest=manifest,
            source=PluginSource.LOCAL_FOLDER,
        )

        async def mock_load(plugin_name, lazy=False):
            return load_result

        mock_loader.load_plugin = Mock(side_effect=mock_load)

        # Mock plugin metadata
        metadata = PluginMetadata(
            name="test-plugin",
            version="1.0.0",
            load_time=Mock(),
            source=PluginSource.LOCAL_FOLDER,
            source_path=None,
            state=PluginLoadState.LOADED,
            manifest=manifest,
            plugin_class=plugin_class,
        )
        mock_loader.get_plugin_metadata = Mock(return_value=metadata)

        # Register loader
        manager_with_isolation.register_loader(mock_loader)

        # Mock environment creation
        with (
            patch("venv.create") as mock_venv_create,
            patch("subprocess.run") as mock_run,
        ):
            # Mock successful pip operations
            mock_run.return_value = Mock(returncode=0, stdout="", stderr="")

            # Create mock environment structure
            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                (env_path / "bin").mkdir(exist_ok=True)
                (env_path / "lib").mkdir(exist_ok=True)

            mock_venv_create.side_effect = create_mock_env

            # Load plugin
            result = await manager_with_isolation.load_plugin("test-plugin")

            assert result.success
            assert result.plugin_name == "test-plugin"

            # Verify environment was created
            assert "test-plugin" in manager_with_isolation._plugin_environments
            env = manager_with_isolation._plugin_environments["test-plugin"]
            assert env.plugin_id == "test-plugin"

    @pytest.mark.asyncio()
    async def test_unload_plugin_cleans_environment(self, manager_with_isolation):
        """Test that unloading plugin cleans up its environment."""
        # First load a plugin with the same setup as above
        mock_loader = Mock()
        mock_loader.get_source_type.return_value = PluginSource.LOCAL_FOLDER

        manifest = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=ManifestMetadata(
                name="test-plugin",
                version="1.0.0",
                description="Test plugin",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            dependencies=[PluginDependency(name="requests", version="==2.28.0")],
            entrypoints=[],
        )

        async def mock_discover():
            return [manifest]

        mock_loader.discover_plugins = Mock(side_effect=mock_discover)
        plugin_class = type("TestPlugin", (PluginBase,), {})
        load_result = PluginLoadResult(
            plugin_name="test-plugin",
            success=True,
            plugin_class=plugin_class,
            manifest=manifest,
            source=PluginSource.LOCAL_FOLDER,
        )

        async def mock_load(plugin_name, lazy=False):
            return load_result

        mock_loader.load_plugin = Mock(side_effect=mock_load)

        metadata = PluginMetadata(
            name="test-plugin",
            version="1.0.0",
            load_time=Mock(),
            source=PluginSource.LOCAL_FOLDER,
            source_path=None,
            state=PluginLoadState.LOADED,
            manifest=manifest,
            plugin_class=plugin_class,
        )
        mock_loader.get_plugin_metadata = Mock(return_value=metadata)

        async def mock_unload(plugin_name):
            return True

        mock_loader.unload_plugin = Mock(side_effect=mock_unload)

        manager_with_isolation.register_loader(mock_loader)

        # Load plugin first
        with (
            patch("venv.create") as mock_venv_create,
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = Mock(returncode=0, stdout="", stderr="")

            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                (env_path / "bin").mkdir(exist_ok=True)

            mock_venv_create.side_effect = create_mock_env

            await manager_with_isolation.load_plugin("test-plugin")
            assert "test-plugin" in manager_with_isolation._plugin_environments

            # Now unload
            result = await manager_with_isolation.unload_plugin("test-plugin")
            assert result is True

            # Environment should be cleaned up
            assert "test-plugin" not in manager_with_isolation._plugin_environments

    @pytest.mark.asyncio()
    async def test_conflicting_dependencies_isolated(self, manager_with_isolation):
        """Test that plugins with conflicting dependencies work with isolation."""
        mock_loader = Mock()
        mock_loader.get_source_type.return_value = PluginSource.LOCAL_FOLDER

        # Plugin 1 with requests 2.28
        manifest1 = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=ManifestMetadata(
                name="plugin1",
                version="1.0.0",
                description="Plugin 1",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            dependencies=[PluginDependency(name="requests", version="==2.28.0")],
            entrypoints=[],
        )

        # Plugin 2 with requests 2.31
        manifest2 = PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=ManifestMetadata(
                name="plugin2",
                version="1.0.0",
                description="Plugin 2",
                author="Test",
                author_email="test@example.com",
            ),
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            dependencies=[PluginDependency(name="requests", version="==2.31.0")],
            entrypoints=[],
        )

        # Mock discovery to return both manifests
        async def mock_discover():
            return [manifest1, manifest2]

        mock_loader.discover_plugins = Mock(side_effect=mock_discover)

        # Create different plugin classes
        plugin_class1 = type("Plugin1", (PluginBase,), {})
        plugin_class2 = type("Plugin2", (PluginBase,), {})

        # Mock load results
        async def mock_load_plugin(plugin_name, lazy=False):
            if plugin_name == "plugin1":
                return PluginLoadResult(
                    plugin_name="plugin1",
                    success=True,
                    plugin_class=plugin_class1,
                    manifest=manifest1,
                    source=PluginSource.LOCAL_FOLDER,
                )
            if plugin_name == "plugin2":
                return PluginLoadResult(
                    plugin_name="plugin2",
                    success=True,
                    plugin_class=plugin_class2,
                    manifest=manifest2,
                    source=PluginSource.LOCAL_FOLDER,
                )
            return None

        mock_loader.load_plugin = Mock(side_effect=mock_load_plugin)

        # Mock metadata
        def mock_get_metadata(plugin_name):
            if plugin_name == "plugin1":
                return PluginMetadata(
                    name="plugin1",
                    version="1.0.0",
                    load_time=Mock(),
                    source=PluginSource.LOCAL_FOLDER,
                    source_path=None,
                    state=PluginLoadState.LOADED,
                    manifest=manifest1,
                    plugin_class=plugin_class1,
                )
            if plugin_name == "plugin2":
                return PluginMetadata(
                    name="plugin2",
                    version="1.0.0",
                    load_time=Mock(),
                    source=PluginSource.LOCAL_FOLDER,
                    source_path=None,
                    state=PluginLoadState.LOADED,
                    manifest=manifest2,
                    plugin_class=plugin_class2,
                )
            return None

        mock_loader.get_plugin_metadata = Mock(side_effect=mock_get_metadata)

        manager_with_isolation.register_loader(mock_loader)

        # Load both plugins
        with (
            patch("venv.create") as mock_venv_create,
            patch("subprocess.run") as mock_run,
        ):
            mock_run.return_value = Mock(returncode=0, stdout="", stderr="")

            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                (env_path / "bin").mkdir(exist_ok=True)

            mock_venv_create.side_effect = create_mock_env

            result1 = await manager_with_isolation.load_plugin("plugin1")
            result2 = await manager_with_isolation.load_plugin("plugin2")

            assert result1.success
            assert result2.success

            # Both plugins should have separate environments
            assert "plugin1" in manager_with_isolation._plugin_environments
            assert "plugin2" in manager_with_isolation._plugin_environments

            env1 = manager_with_isolation._plugin_environments["plugin1"]
            env2 = manager_with_isolation._plugin_environments["plugin2"]

            assert env1.env_path != env2.env_path
