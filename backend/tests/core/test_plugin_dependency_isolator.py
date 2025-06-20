"""Tests for plugin dependency isolation."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from src.core.plugin_dependency_isolator import (
    DependencyError,
    DependencyIsolator,
    PluginEnvironment,
)
from src.core.plugin_manifest import (
    PluginCompatibility,
    PluginDependency,
    PluginManifest,
    PluginMetadata,
)


@pytest.fixture()
def temp_dir():
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture()
def isolator(temp_dir):
    """Create a dependency isolator for testing."""
    return DependencyIsolator(temp_dir, cache_enabled=True)


@pytest.fixture()
def mock_manifest():
    """Create a mock plugin manifest."""
    return PluginManifest(
        api_version="praxis/v1",
        kind="PluginManifest",
        metadata=PluginMetadata(
            name="test-plugin",
            version="1.0.0",
            description="Test plugin",
            author="Test Author",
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


class TestPluginEnvironment:
    """Test PluginEnvironment class."""

    def test_initialization(self, temp_dir):
        """Test environment initialization."""
        env_path = temp_dir / "test-env"
        env_path.mkdir()
        
        env = PluginEnvironment("test-plugin", env_path)
        
        assert env.plugin_id == "test-plugin"
        assert env.env_path == env_path
        assert env.python_path.name.startswith("python")
        assert env.pip_path.name.startswith("pip")

    def test_path_construction_windows(self, temp_dir):
        """Test path construction on Windows."""
        env_path = temp_dir / "test-env"
        env_path.mkdir()
        
        with patch("sys.platform", "win32"):
            env = PluginEnvironment("test-plugin", env_path)
            
            assert "Scripts" in str(env.python_path)
            assert "Scripts" in str(env.pip_path)
            assert env.python_path.name == "python.exe"
            assert env.pip_path.name == "pip.exe"

    def test_path_construction_unix(self, temp_dir):
        """Test path construction on Unix."""
        env_path = temp_dir / "test-env"
        env_path.mkdir()
        
        with patch("sys.platform", "linux"):
            env = PluginEnvironment("test-plugin", env_path)
            
            assert "bin" in str(env.python_path)
            assert "bin" in str(env.pip_path)
            assert env.python_path.name == "python"
            assert env.pip_path.name == "pip"

    def test_activate(self, temp_dir):
        """Test environment activation."""
        env_path = temp_dir / "test-env"
        env_path.mkdir()
        
        # Create mock site-packages
        site_packages = env_path / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
        site_packages.mkdir(parents=True)
        
        env = PluginEnvironment("test-plugin", env_path)
        original_path = sys.path.copy()
        
        env.activate()
        
        assert str(site_packages) in sys.path
        assert sys.path.index(str(site_packages)) == 0
        
        # Cleanup
        sys.path[:] = original_path

    def test_run_command(self, temp_dir):
        """Test running command in environment."""
        env_path = temp_dir / "test-env"
        env_path.mkdir()
        
        env = PluginEnvironment("test-plugin", env_path)
        
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = Mock(
                stdout="Hello from env",
                stderr="",
                returncode=0
            )
            
            result = env.run_command(["-c", "print('Hello from env')"])
            
            mock_run.assert_called_once()
            call_args = mock_run.call_args
            
            # Check command
            assert str(env.python_path) in call_args[0][0][0]
            assert "-c" in call_args[0][0]
            
            # Check environment
            assert call_args[1]["env"]["VIRTUAL_ENV"] == str(env_path)
            assert str(env_path) in call_args[1]["env"]["PATH"]


class TestDependencyIsolator:
    """Test DependencyIsolator class."""

    def test_initialization(self, temp_dir):
        """Test isolator initialization."""
        isolator = DependencyIsolator(temp_dir, cache_enabled=True)
        
        assert isolator.base_path == temp_dir
        assert isolator.cache_enabled is True
        assert isolator.cache_path == temp_dir / ".cache"
        assert isolator.cache_path.exists()
        assert len(isolator.environments) == 0

    def test_initialization_no_cache(self, temp_dir):
        """Test isolator initialization without cache."""
        isolator = DependencyIsolator(temp_dir, cache_enabled=False)
        
        assert isolator.cache_enabled is False
        assert not (temp_dir / ".cache").exists()

    @pytest.mark.asyncio()
    async def test_create_environment_success(self, isolator, mock_manifest):
        """Test successful environment creation."""
        with patch("venv.create") as mock_venv_create, \
             patch("subprocess.run") as mock_run:
            
            # Mock successful pip operations
            mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
            
            # Create mock environment directory structure after venv.create
            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                (env_path / "bin").mkdir(exist_ok=True)
                (env_path / "lib").mkdir(exist_ok=True)
                
            mock_venv_create.side_effect = create_mock_env
            
            env = await isolator.create_environment("test-plugin", mock_manifest)
            
            assert env.plugin_id == "test-plugin"
            assert env.env_path == isolator.base_path / "test-plugin"
            assert "test-plugin" in isolator.environments
            
            # Verify venv was created
            mock_venv_create.assert_called_once_with(
                isolator.base_path / "test-plugin",
                with_pip=True,
                clear=True
            )
            
            # Verify pip upgrade and dependency installation
            assert mock_run.call_count >= 2  # pip upgrade + dependencies

    @pytest.mark.asyncio()
    async def test_create_environment_pip_upgrade_failure(self, isolator, mock_manifest):
        """Test environment creation with pip upgrade failure."""
        with patch("venv.create"), \
             patch("subprocess.run") as mock_run:
            
            # Mock pip upgrade failure
            mock_run.return_value = Mock(
                returncode=1,
                stdout="",
                stderr="Failed to upgrade pip"
            )
            
            with pytest.raises(DependencyError) as exc_info:
                await isolator.create_environment("test-plugin", mock_manifest)
            
            assert "Failed to upgrade pip" in str(exc_info.value)
            assert "test-plugin" not in isolator.environments

    @pytest.mark.asyncio()
    async def test_create_environment_dependency_failure(self, isolator, mock_manifest):
        """Test environment creation with dependency installation failure."""
        with patch("venv.create") as mock_venv_create, \
             patch("subprocess.run") as mock_run:
            
            # Create mock environment structure
            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                
            mock_venv_create.side_effect = create_mock_env
            
            # First call succeeds (pip upgrade), second fails (dependencies)
            mock_run.side_effect = [
                Mock(returncode=0, stdout="", stderr=""),
                Mock(returncode=1, stdout="", stderr="Failed to install requests")
            ]
            
            with pytest.raises(DependencyError) as exc_info:
                await isolator.create_environment("test-plugin", mock_manifest)
            
            assert "Failed to install dependencies" in str(exc_info.value)
            assert "test-plugin" not in isolator.environments

    @pytest.mark.asyncio()
    async def test_create_environment_with_cache(self, isolator, mock_manifest):
        """Test environment creation with caching."""
        with patch("venv.create") as mock_venv_create, \
             patch("subprocess.run") as mock_run, \
             patch.object(isolator, "_cache_environment") as mock_cache:
            
            # Create mock environment structure
            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                
            mock_venv_create.side_effect = create_mock_env
            mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
            
            env = await isolator.create_environment("test-plugin", mock_manifest)
            
            # Verify caching was called
            mock_cache.assert_called_once()
            cache_key = isolator._get_cache_key(mock_manifest)
            mock_cache.assert_called_with(env, cache_key)

    @pytest.mark.asyncio()
    async def test_create_environment_from_cache(self, isolator, mock_manifest):
        """Test restoring environment from cache."""
        cache_key = isolator._get_cache_key(mock_manifest)
        cache_dir = isolator.cache_path / cache_key
        cache_dir.mkdir(parents=True)
        
        # Create dummy cached environment
        (cache_dir / "bin").mkdir()
        (cache_dir / "lib").mkdir()
        
        with patch("shutil.copytree") as mock_copytree:
            env = await isolator.create_environment("test-plugin", mock_manifest)
            
            assert env.plugin_id == "test-plugin"
            assert "test-plugin" in isolator.environments
            mock_copytree.assert_called_once()

    def test_get_cache_key(self, isolator, mock_manifest):
        """Test cache key generation."""
        key1 = isolator._get_cache_key(mock_manifest)
        
        # Same manifest should produce same key
        key2 = isolator._get_cache_key(mock_manifest)
        assert key1 == key2
        
        # Different dependencies should produce different key
        mock_manifest.dependencies.append(
            PluginDependency(name="numpy", version=">=1.0.0")
        )
        key3 = isolator._get_cache_key(mock_manifest)
        assert key1 != key3

    def test_cleanup_environment(self, isolator, temp_dir):
        """Test environment cleanup."""
        env_path = temp_dir / "test-plugin"
        env_path.mkdir()
        env = PluginEnvironment("test-plugin", env_path)
        isolator.environments["test-plugin"] = env
        
        isolator.cleanup_environment("test-plugin")
        
        assert not env_path.exists()
        assert "test-plugin" not in isolator.environments

    def test_cleanup_all(self, isolator, temp_dir):
        """Test cleaning up all environments."""
        # Create multiple environments
        for i in range(3):
            env_path = temp_dir / f"plugin-{i}"
            env_path.mkdir()
            env = PluginEnvironment(f"plugin-{i}", env_path)
            isolator.environments[f"plugin-{i}"] = env
        
        isolator.cleanup_all()
        
        assert len(isolator.environments) == 0
        assert not any((temp_dir / f"plugin-{i}").exists() for i in range(3))

    def test_cleanup_cache(self, isolator):
        """Test cache cleanup."""
        # Create some cached environments
        for i in range(3):
            cache_dir = isolator.cache_path / f"cache-{i}"
            cache_dir.mkdir()
            (cache_dir / "dummy").touch()
        
        isolator.cleanup_cache()
        
        assert isolator.cache_path.exists()
        assert len(list(isolator.cache_path.iterdir())) == 0

    @pytest.mark.asyncio()
    async def test_conflicting_dependencies(self, isolator):
        """Test handling plugins with conflicting dependencies."""
        # Plugin 1 needs requests 2.28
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
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            dependencies=[PluginDependency(name="requests", version="==2.28.0")],
            entrypoints=[],
        )
        
        # Plugin 2 needs requests 2.31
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
            compatibility=PluginCompatibility(
                praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0"
            ),
            dependencies=[PluginDependency(name="requests", version="==2.31.0")],
            entrypoints=[],
        )
        
        with patch("venv.create") as mock_venv_create, \
             patch("subprocess.run") as mock_run:
            
            # Create mock environment structure
            def create_mock_env(env_path, **kwargs):
                env_path.mkdir(parents=True, exist_ok=True)
                (env_path / "bin").mkdir(exist_ok=True)
                (env_path / "lib").mkdir(exist_ok=True)
                
            mock_venv_create.side_effect = create_mock_env
            mock_run.return_value = Mock(returncode=0, stdout="", stderr="")
            
            env1 = await isolator.create_environment("plugin1", manifest1)
            env2 = await isolator.create_environment("plugin2", manifest2)
            
            # Both should succeed with different environments
            assert env1.env_path != env2.env_path
            assert env1.plugin_id == "plugin1"
            assert env2.plugin_id == "plugin2"
            
            # Different cache keys due to different dependencies
            key1 = isolator._get_cache_key(manifest1)
            key2 = isolator._get_cache_key(manifest2)
            assert key1 != key2