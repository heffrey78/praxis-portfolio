"""Tests for local folder plugin loader."""

import asyncio
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional
from unittest.mock import patch

import pytest
import yaml
from pydantic import BaseModel

from src.core.plugin_loader_base import (
    PluginLoadError,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_local_folder_loader import LocalFolderPluginLoader
from src.plugins.plugin_base import PluginBase


class SampleInputModel(BaseModel):
    """Sample input model."""

    value: str


class SampleOutputModel(BaseModel):
    """Sample output model."""

    result: str


class TestLocalFolderPluginLoader:
    """Test LocalFolderPluginLoader functionality."""

    @pytest.fixture()
    def temp_plugin_dir(self):
        """Create temporary plugin directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture()
    def sample_manifest(self) -> Dict[str, Any]:
        """Create sample manifest data."""
        return {
            "api_version": "praxis/v1",
            "kind": "PluginManifest",
            "metadata": {
                "name": "test-plugin",
                "version": "1.0.0",
                "description": "Test plugin",
                "author": "Test Author",
            },
            "compatibility": {"praxis": ">=1.0.0", "python": ">=3.8"},
            "entrypoints": [
                {"name": "test", "module": "plugin", "class_name": "TestPlugin"}
            ],
        }

    def create_plugin_structure(
        self,
        base_dir: Path,
        plugin_name: str,
        manifest_data: Dict[str, Any],
        plugin_code: Optional[str] = None,
    ) -> Path:
        """Create a plugin directory structure.

        Args:
            base_dir: Base directory for plugins
            plugin_name: Plugin directory name
            manifest_data: Manifest data to write
            plugin_code: Plugin Python code

        Returns:
            Path to plugin directory
        """
        plugin_dir = base_dir / plugin_name
        plugin_dir.mkdir(parents=True, exist_ok=True)

        # Write manifest
        manifest_path = plugin_dir / "praxis_plugin.yaml"
        with manifest_path.open("w") as f:
            yaml.dump(manifest_data, f)

        # Write plugin code
        if plugin_code is None:
            plugin_code = '''
from src.plugins.plugin_base import PluginBase
from pydantic import BaseModel

class TestInputModel(BaseModel):
    value: str

class TestOutputModel(BaseModel):
    result: str

class TestPlugin(PluginBase):
    """Test plugin implementation."""

    NAME = "test-plugin"
    DESCRIPTION = "Test plugin"
    VERSION = "1.0.0"
    INPUT_MODEL = TestInputModel
    OUTPUT_MODEL = TestOutputModel

    async def run(self, input_data: TestInputModel) -> TestOutputModel:
        return TestOutputModel(result=f"Processed: {input_data.value}")
'''

        plugin_file = plugin_dir / "plugin.py"
        with plugin_file.open("w") as f:
            f.write(plugin_code)

        return plugin_dir

    @pytest.mark.asyncio()
    async def test_init_with_invalid_path(self):
        """Test initialization with invalid path."""
        with pytest.raises(ValueError, match="does not exist"):
            LocalFolderPluginLoader(Path("/nonexistent/path"))

        with (
            tempfile.NamedTemporaryFile() as f,
            pytest.raises(ValueError, match="not a directory"),
        ):
            LocalFolderPluginLoader(Path(f.name))

    @pytest.mark.asyncio()
    async def test_discover_plugins_empty_directory(self, temp_plugin_dir):
        """Test discovering plugins in empty directory."""
        loader = LocalFolderPluginLoader(temp_plugin_dir)
        manifests = await loader.discover_plugins()
        assert len(manifests) == 0

    @pytest.mark.asyncio()
    async def test_discover_single_plugin(self, temp_plugin_dir, sample_manifest):
        """Test discovering a single plugin."""
        self.create_plugin_structure(temp_plugin_dir, "my-plugin", sample_manifest)

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        manifests = await loader.discover_plugins()

        assert len(manifests) == 1
        assert manifests[0].metadata.name == "test-plugin"

    @pytest.mark.asyncio()
    async def test_discover_nested_plugins(self, temp_plugin_dir, sample_manifest):
        """Test discovering plugins in nested directories."""
        # Create nested structure
        self.create_plugin_structure(
            temp_plugin_dir / "category1",
            "plugin1",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin1"},
            },
        )
        self.create_plugin_structure(
            temp_plugin_dir / "category2",
            "plugin2",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin2"},
            },
        )

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        manifests = await loader.discover_plugins()

        assert len(manifests) == 2
        plugin_names = {m.metadata.name for m in manifests}
        assert plugin_names == {"plugin1", "plugin2"}

    @pytest.mark.asyncio()
    async def test_pattern_filtering(self, temp_plugin_dir, sample_manifest):
        """Test include/exclude pattern filtering."""
        # Create plugins in different categories
        self.create_plugin_structure(
            temp_plugin_dir / "transform",
            "plugin1",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin1"},
            },
        )
        self.create_plugin_structure(
            temp_plugin_dir / "source",
            "plugin2",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin2"},
            },
        )
        self.create_plugin_structure(
            temp_plugin_dir / "sink",
            "plugin3",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin3"},
            },
        )

        # Test include patterns
        loader = LocalFolderPluginLoader(
            temp_plugin_dir, include_patterns=["transform/*", "source/*"]
        )
        manifests = await loader.discover_plugins()
        plugin_names = {m.metadata.name for m in manifests}
        assert plugin_names == {"plugin1", "plugin2"}

        # Test exclude patterns
        loader = LocalFolderPluginLoader(temp_plugin_dir, exclude_patterns=["sink/*"])
        manifests = await loader.discover_plugins()
        plugin_names = {m.metadata.name for m in manifests}
        assert plugin_names == {"plugin1", "plugin2"}

    @pytest.mark.asyncio()
    async def test_load_plugin_success(self, temp_plugin_dir, sample_manifest):
        """Test successfully loading a plugin."""
        self.create_plugin_structure(temp_plugin_dir, "my-plugin", sample_manifest)

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        await loader.discover_plugins()

        result = await loader.load_plugin("test-plugin")

        assert result.success
        assert result.plugin_class is not None
        assert issubclass(result.plugin_class, PluginBase)
        assert result.source == PluginSource.LOCAL_FOLDER
        assert result.source_path is not None

    @pytest.mark.asyncio()
    async def test_load_nonexistent_plugin(self, temp_plugin_dir):
        """Test loading a plugin that doesn't exist."""
        loader = LocalFolderPluginLoader(temp_plugin_dir)

        result = await loader.load_plugin("nonexistent")

        assert not result.success
        assert "not found" in result.error.lower()

    @pytest.mark.asyncio()
    async def test_manifest_without_plugin_module(
        self, temp_plugin_dir, sample_manifest
    ):
        """Test handling manifest without plugin module."""
        plugin_dir = temp_plugin_dir / "broken-plugin"
        plugin_dir.mkdir()

        # Only write manifest, no plugin.py
        manifest_path = plugin_dir / "praxis_plugin.yaml"
        with manifest_path.open("w") as f:
            yaml.dump(sample_manifest, f)

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        manifests = await loader.discover_plugins()

        # Should not discover this plugin
        assert len(manifests) == 0

    @pytest.mark.asyncio()
    async def test_invalid_manifest_handling(self, temp_plugin_dir):
        """Test handling of invalid manifest files."""
        plugin_dir = temp_plugin_dir / "invalid-plugin"
        plugin_dir.mkdir()

        # Write invalid YAML
        manifest_path = plugin_dir / "praxis_plugin.yaml"
        with manifest_path.open("w") as f:
            f.write("invalid: yaml: content: [[[")

        # Write plugin.py so directory is considered
        plugin_file = plugin_dir / "plugin.py"
        with plugin_file.open("w") as f:
            f.write("# Empty plugin")

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        manifests = await loader.discover_plugins()

        # Should handle error gracefully
        assert len(manifests) == 0

    @pytest.mark.asyncio()
    async def test_security_context_validation(self, temp_plugin_dir, sample_manifest):
        """Test plugin validation with security context."""
        # Add capability to manifest
        manifest_with_cap = dict(sample_manifest)
        manifest_with_cap["capabilities"] = [{"name": "network.http"}]

        self.create_plugin_structure(temp_plugin_dir, "my-plugin", manifest_with_cap)

        # Create loader with restricted security context
        security_ctx = SecurityContext(denied_capabilities={"network.http"})
        loader = LocalFolderPluginLoader(temp_plugin_dir, security_context=security_ctx)
        await loader.discover_plugins()

        result = await loader.load_plugin("test-plugin")

        assert not result.success
        assert "network.http" in result.error

    @pytest.mark.asyncio()
    async def test_hot_reload_functionality(self, temp_plugin_dir, sample_manifest):
        """Test hot reload functionality."""
        plugin_dir = self.create_plugin_structure(
            temp_plugin_dir, "my-plugin", sample_manifest
        )

        loader = LocalFolderPluginLoader(temp_plugin_dir, enable_hot_reload=True)
        await loader.discover_plugins()

        # Initial load
        result1 = await loader.load_plugin("test-plugin")
        assert result1.success
        class1 = result1.plugin_class

        # Modify plugin code
        new_code = '''
from src.plugins.plugin_base import PluginBase
from pydantic import BaseModel

class TestInputModel(BaseModel):
    value: str

class TestOutputModel(BaseModel):
    result: str

class TestPlugin(PluginBase):
    """Modified test plugin."""

    NAME = "test-plugin"
    DESCRIPTION = "Modified test plugin"
    VERSION = "2.0.0"
    INPUT_MODEL = TestInputModel
    OUTPUT_MODEL = TestOutputModel

    async def run(self, input_data: TestInputModel) -> TestOutputModel:
        return TestOutputModel(result=f"Modified: {input_data.value}")
'''

        plugin_file = plugin_dir / "plugin.py"
        with plugin_file.open("w") as f:
            f.write(new_code)

        # Reload plugin
        result2 = await loader.reload_plugin("test-plugin")
        assert result2.success
        class2 = result2.plugin_class

        # Classes should be different (reloaded)
        assert class2.VERSION == "2.0.0"

    @pytest.mark.asyncio()
    async def test_concurrent_plugin_loading(self, temp_plugin_dir, sample_manifest):
        """Test concurrent loading of multiple plugins."""
        # Create multiple plugins
        for i in range(5):
            manifest = dict(sample_manifest)
            manifest["metadata"]["name"] = f"plugin-{i}"
            self.create_plugin_structure(
                temp_plugin_dir,
                f"plugin-{i}",
                manifest,
                f"""
from src.plugins.plugin_base import PluginBase
from pydantic import BaseModel

class TestInputModel(BaseModel):
    value: str

class TestOutputModel(BaseModel):
    result: str

class TestPlugin{i}(PluginBase):
    NAME = "plugin-{i}"
    DESCRIPTION = "Test plugin {i}"
    VERSION = "1.0.0"
    INPUT_MODEL = TestInputModel
    OUTPUT_MODEL = TestOutputModel

    async def run(self, input_data: TestInputModel) -> TestOutputModel:
        return TestOutputModel(result=f"Plugin {i}: {{input_data.value}}")
""",
            )

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        await loader.discover_plugins()

        # Load all plugins concurrently
        tasks = [loader.load_plugin(f"plugin-{i}") for i in range(5)]
        results = await asyncio.gather(*tasks)

        # All should succeed
        assert all(r.success for r in results)
        assert len(loader.get_loaded_plugins()) == 5

    @pytest.mark.asyncio()
    async def test_plugin_with_init_py(self, temp_plugin_dir, sample_manifest):
        """Test loading plugin with __init__.py instead of plugin.py."""
        plugin_dir = temp_plugin_dir / "init-plugin"
        plugin_dir.mkdir()

        # Write manifest
        manifest_path = plugin_dir / "praxis_plugin.yaml"
        with manifest_path.open("w") as f:
            yaml.dump(sample_manifest, f)

        # Write __init__.py
        init_file = plugin_dir / "__init__.py"
        with init_file.open("w") as f:
            f.write("""
from src.plugins.plugin_base import PluginBase
from pydantic import BaseModel

class TestInputModel(BaseModel):
    value: str

class TestOutputModel(BaseModel):
    result: str

class TestPlugin(PluginBase):
    NAME = "test-plugin"
    DESCRIPTION = "Test plugin"
    VERSION = "1.0.0"
    INPUT_MODEL = TestInputModel
    OUTPUT_MODEL = TestOutputModel

    async def run(self, input_data: TestInputModel) -> TestOutputModel:
        return TestOutputModel(result=f"Init: {input_data.value}")
""")

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        await loader.discover_plugins()

        result = await loader.load_plugin("test-plugin")
        assert result.success

    @pytest.mark.asyncio()
    async def test_plugin_load_error_handling(self, temp_plugin_dir, sample_manifest):
        """Test handling of plugin load errors."""
        # Create plugin with syntax error
        bad_code = """
from src.plugins.plugin_base import PluginBase

class TestPlugin(PluginBase):
    This is invalid Python syntax
"""

        self.create_plugin_structure(
            temp_plugin_dir, "bad-plugin", sample_manifest, bad_code
        )

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        await loader.discover_plugins()

        with pytest.raises(PluginLoadError) as exc_info:
            await loader.load_plugin("test-plugin")

        assert exc_info.value.plugin_name == "test-plugin"
        assert exc_info.value.source == PluginSource.LOCAL_FOLDER

    @pytest.mark.asyncio()
    async def test_get_loaded_plugin_paths(self, temp_plugin_dir, sample_manifest):
        """Test getting loaded plugin paths."""
        plugin1_dir = self.create_plugin_structure(
            temp_plugin_dir,
            "plugin1",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin1"},
            },
        )
        plugin2_dir = self.create_plugin_structure(
            temp_plugin_dir,
            "plugin2",
            {
                **sample_manifest,
                "metadata": {**sample_manifest["metadata"], "name": "plugin2"},
            },
        )

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        await loader.discover_plugins()

        await loader.load_plugin("plugin1")
        await loader.load_plugin("plugin2")

        paths = loader.get_loaded_plugin_paths()
        assert len(paths) == 2
        assert "plugin1" in paths
        assert "plugin2" in paths
        # Resolve paths for comparison (handles symlinks)
        assert Path(paths["plugin1"]).resolve() == plugin1_dir.resolve()
        assert Path(paths["plugin2"]).resolve() == plugin2_dir.resolve()

    @pytest.mark.asyncio()
    async def test_audit_logging(self, temp_plugin_dir, sample_manifest):
        """Test audit logging for plugin operations."""
        self.create_plugin_structure(temp_plugin_dir, "my-plugin", sample_manifest)

        loader = LocalFolderPluginLoader(temp_plugin_dir)
        await loader.discover_plugins()

        with patch.object(loader, "_create_audit_log") as mock_audit:
            await loader.load_plugin("test-plugin")

            # Verify audit logging was called (check args instead of exact path)
            mock_audit.assert_called_once()
            call_args = mock_audit.call_args
            assert call_args.kwargs["action"] == "load_plugin"
            assert call_args.kwargs["plugin_name"] == "test-plugin"
            assert call_args.kwargs["success"] is True
            assert call_args.kwargs["details"]["lazy"] is False
            # Path should end with /my-plugin
            assert call_args.kwargs["details"]["path"].endswith("/my-plugin")

    def test_source_type(self, temp_plugin_dir):
        """Test source type identification."""
        loader = LocalFolderPluginLoader(temp_plugin_dir)
        assert loader.get_source_type() == PluginSource.LOCAL_FOLDER
