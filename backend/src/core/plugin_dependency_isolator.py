"""Plugin dependency isolation for managing virtual environments.

This module provides functionality to create and manage isolated Python
environments for each plugin, ensuring dependency conflicts don't occur
between different plugins.
"""

import hashlib
import json
import logging
import os
import shutil
import subprocess  # nosec B404 - Required for virtual environment management
import sys
import venv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional

from .plugin_manifest import PluginManifest

logger = logging.getLogger(__name__)


class PluginEnvironment:
    """Represents an isolated plugin environment."""

    def __init__(self, plugin_id: str, env_path: Path) -> None:
        """Initialize plugin environment.

        Args:
            plugin_id: Unique plugin identifier
            env_path: Path to the virtual environment
        """
        self.plugin_id = plugin_id
        self.env_path = env_path
        self.python_path = self._get_python_path()
        self.pip_path = self._get_pip_path()

    def _get_python_path(self) -> Path:
        """Get Python executable path for this environment."""
        if sys.platform == "win32":
            return self.env_path / "Scripts" / "python.exe"
        return self.env_path / "bin" / "python"

    def _get_pip_path(self) -> Path:
        """Get pip executable path for this environment."""
        if sys.platform == "win32":
            return self.env_path / "Scripts" / "pip.exe"
        return self.env_path / "bin" / "pip"

    def activate(self) -> None:
        """Activate this environment in the current process."""
        # Modify sys.path to use this environment
        site_packages = self._get_site_packages()
        site_packages_str = str(site_packages)
        if site_packages_str not in sys.path:
            sys.path.insert(0, site_packages_str)

    def _get_site_packages(self) -> Path:
        """Get site-packages directory."""
        if sys.platform == "win32":
            return self.env_path / "Lib" / "site-packages"

        # Find the correct site-packages for Unix-like systems
        python_version = f"python{sys.version_info.major}.{sys.version_info.minor}"
        return self.env_path / "lib" / python_version / "site-packages"

    def run_command(self, cmd: List[str]) -> subprocess.CompletedProcess[str]:
        """Run command in this environment.

        Args:
            cmd: Command arguments to run with the environment's Python

        Returns:
            Completed process result
        """
        env = os.environ.copy()
        env["VIRTUAL_ENV"] = str(self.env_path)

        # Adjust PATH based on platform
        if sys.platform == "win32":
            scripts_dir = self.env_path / "Scripts"
        else:
            scripts_dir = self.env_path / "bin"

        env["PATH"] = f"{scripts_dir}{os.pathsep}{env['PATH']}"

        return subprocess.run(  # nosec B603
            # Safe: python_path is controlled by us (from venv creation)
            # and cmd is constructed internally, not from user input
            [str(self.python_path)] + cmd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )


class DependencyError(Exception):
    """Raised when dependency operations fail."""


class DependencyIsolator:
    """Manages isolated dependency environments for plugins."""

    def __init__(self, base_path: Path, cache_enabled: bool = True) -> None:
        """Initialize dependency isolator.

        Args:
            base_path: Base directory for virtual environments
            cache_enabled: Whether to cache environments for reuse
        """
        self.base_path = base_path
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.cache_enabled = cache_enabled
        self.cache_path = self.base_path / ".cache"
        if cache_enabled:
            self.cache_path.mkdir(exist_ok=True)
        self.environments: Dict[str, PluginEnvironment] = {}
        self.executor = ThreadPoolExecutor(max_workers=4)

    async def create_environment(
        self, plugin_id: str, manifest: PluginManifest
    ) -> PluginEnvironment:
        """Create isolated environment for a plugin.

        Args:
            plugin_id: Unique plugin identifier
            manifest: Plugin manifest with dependency information

        Returns:
            Created plugin environment

        Raises:
            DependencyError: If environment creation or dependency installation fails
        """
        # Check cache first
        cache_key = self._get_cache_key(manifest)
        if self.cache_enabled and self._is_cached(cache_key):
            logger.info(f"Using cached environment for {plugin_id}")
            return self._restore_from_cache(plugin_id, cache_key)

        # Create new environment
        env_path = self.base_path / plugin_id

        # Clean up old environment if exists
        if env_path.exists():
            shutil.rmtree(env_path)

        logger.info(f"Creating environment for {plugin_id} at {env_path}")

        try:
            # Create virtual environment
            venv.create(env_path, with_pip=True, clear=True)

            env = PluginEnvironment(plugin_id, env_path)

            # Install dependencies
            await self._install_dependencies(env, manifest)

            # Cache if successful
            if self.cache_enabled:
                self._cache_environment(env, cache_key)

            self.environments[plugin_id] = env
            return env

        except Exception as e:
            # Clean up on failure
            if env_path.exists():
                shutil.rmtree(env_path)
            raise DependencyError(
                f"Failed to create environment for {plugin_id}: {e}"
            ) from e

    async def _install_dependencies(
        self, env: PluginEnvironment, manifest: PluginManifest
    ) -> None:
        """Install plugin dependencies in isolated environment.

        Args:
            env: Plugin environment
            manifest: Plugin manifest with dependencies

        Raises:
            DependencyError: If dependency installation fails
        """
        # Upgrade pip first
        logger.info(f"Upgrading pip for {env.plugin_id}")
        result = subprocess.run(  # nosec B603
            # Safe: pip_path is from our controlled venv, not user input
            [str(env.pip_path), "install", "--upgrade", "pip"],
            capture_output=True,
            text=True,
            check=False,
        )

        if result.returncode != 0:
            raise DependencyError(f"Failed to upgrade pip: {result.stderr}")

        # Install Python dependencies
        if manifest.dependencies:
            requirements = []
            for dep in manifest.dependencies:
                if dep.version:
                    requirements.append(f"{dep.name}{dep.version}")
                else:
                    requirements.append(dep.name)

            logger.info(f"Installing dependencies for {env.plugin_id}: {requirements}")

            result = subprocess.run(  # nosec B603
                # Safe: pip_path is from our controlled venv, requirements are
                # from manifest (validated), not arbitrary user input
                [str(env.pip_path), "install"] + requirements,
                capture_output=True,
                text=True,
                check=False,
            )

            if result.returncode != 0:
                raise DependencyError(
                    f"Failed to install dependencies: {result.stderr}"
                )

    def _get_cache_key(self, manifest: PluginManifest) -> str:
        """Generate cache key for environment based on dependencies.

        Args:
            manifest: Plugin manifest

        Returns:
            Cache key string
        """
        deps_data: List[Dict[str, str]] = []
        for dep in manifest.dependencies:
            deps_data.append({"name": dep.name, "version": dep.version or "latest"})

        deps_str = json.dumps(sorted(deps_data, key=lambda x: x["name"]))
        return hashlib.sha256(deps_str.encode()).hexdigest()[:16]

    def _is_cached(self, cache_key: str) -> bool:
        """Check if environment is cached.

        Args:
            cache_key: Cache key to check

        Returns:
            True if cached environment exists
        """
        cache_dir = self.cache_path / cache_key
        return cache_dir.exists()

    def _cache_environment(self, env: PluginEnvironment, cache_key: str) -> None:
        """Cache environment for reuse.

        Args:
            env: Environment to cache
            cache_key: Cache key to store under
        """
        cache_dir = self.cache_path / cache_key
        if not cache_dir.exists():
            logger.info(f"Caching environment {env.plugin_id} as {cache_key}")
            shutil.copytree(env.env_path, cache_dir)

    def _restore_from_cache(self, plugin_id: str, cache_key: str) -> PluginEnvironment:
        """Restore environment from cache.

        Args:
            plugin_id: Plugin identifier
            cache_key: Cache key to restore from

        Returns:
            Restored plugin environment
        """
        cache_dir = self.cache_path / cache_key
        env_path = self.base_path / plugin_id

        if env_path.exists():
            shutil.rmtree(env_path)

        shutil.copytree(cache_dir, env_path)
        env = PluginEnvironment(plugin_id, env_path)
        self.environments[plugin_id] = env
        return env

    def get_environment(self, plugin_id: str) -> Optional[PluginEnvironment]:
        """Get existing environment for a plugin.

        Args:
            plugin_id: Plugin identifier

        Returns:
            Plugin environment if exists, None otherwise
        """
        return self.environments.get(plugin_id)

    def cleanup_environment(self, plugin_id: str) -> None:
        """Clean up plugin environment.

        Args:
            plugin_id: Plugin identifier to clean up
        """
        if plugin_id in self.environments:
            env = self.environments[plugin_id]
            if env.env_path.exists():
                logger.info(f"Cleaning up environment for {plugin_id}")
                shutil.rmtree(env.env_path)
            del self.environments[plugin_id]

    def cleanup_all(self) -> None:
        """Clean up all environments."""
        for plugin_id in list(self.environments.keys()):
            self.cleanup_environment(plugin_id)

    def cleanup_cache(self) -> None:
        """Clean up all cached environments."""
        if self.cache_path.exists():
            logger.info("Cleaning up environment cache")
            shutil.rmtree(self.cache_path)
            self.cache_path.mkdir(exist_ok=True)

    def __del__(self) -> None:
        """Cleanup on deletion."""
        # Shutdown executor gracefully
        if hasattr(self, "executor"):
            self.executor.shutdown(wait=False)
