"""Local folder plugin loader implementation.

This module implements loading plugins from local filesystem directories,
primarily for development and testing workflows.
"""

import fnmatch
import importlib.util
import logging
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Type

from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadError,
    PluginLoadResult,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_manifest import PluginManifest
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class LocalFolderPluginLoader(PluginLoader):
    """Loads plugins from local filesystem directories.

    This loader scans directories for plugins with praxis_plugin.yaml manifests
    and dynamically loads Python modules from folder paths.
    """

    MANIFEST_FILENAME = "praxis_plugin.yaml"
    PLUGIN_MODULE_NAMES = ["plugin.py", "__init__.py"]

    def __init__(
        self,
        root_path: Path,
        include_patterns: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None,
        security_context: Optional[SecurityContext] = None,
        enable_hot_reload: bool = False,
    ):
        """Initialize local folder plugin loader.

        Args:
            root_path: Root directory to scan for plugins
            include_patterns: Optional glob patterns for folders to include
            exclude_patterns: Optional glob patterns for folders to exclude
            security_context: Security context for plugin validation
            enable_hot_reload: Enable module reloading on changes
        """
        super().__init__(security_context)
        self.root_path = Path(root_path).resolve()
        self.include_patterns = include_patterns or ["*"]
        self.exclude_patterns = exclude_patterns or []
        self.enable_hot_reload = enable_hot_reload
        self._module_cache: Dict[str, Type[PluginBase]] = {}
        self._discovered_manifests: Dict[str, PluginManifest] = {}

        if not self.root_path.exists():
            raise ValueError(f"Plugin root path does not exist: {self.root_path}")
        if not self.root_path.is_dir():
            raise ValueError(f"Plugin root path is not a directory: {self.root_path}")

    def get_source_type(self) -> PluginSource:
        """Get the source type for this loader."""
        return PluginSource.LOCAL_FOLDER

    async def discover_plugins(self) -> List[PluginManifest]:
        """Discover available plugins from the filesystem.

        Returns:
            List of discovered plugin manifests
        """
        manifests = []
        self._discovered_manifests.clear()

        logger.info(f"Discovering plugins in: {self.root_path}")

        # Scan for plugin directories
        plugin_dirs = await self._find_plugin_directories()

        # Load manifests from each directory
        for plugin_dir in plugin_dirs:
            try:
                manifest = await self._load_manifest_from_directory(plugin_dir)
                if manifest:
                    manifests.append(manifest)
                    self._discovered_manifests[manifest.metadata.name] = manifest
                    logger.info(
                        f"Discovered plugin: {manifest.metadata.name} at {plugin_dir}"
                    )
            except Exception as e:
                logger.error(f"Failed to load manifest from {plugin_dir}: {e}")

        logger.info(f"Discovered {len(manifests)} plugins")
        return manifests

    async def _ensure_manifest_discovered(
        self, plugin_name: str
    ) -> Optional[PluginManifest]:
        """Override to use cached manifests.

        Args:
            plugin_name: Name of plugin

        Returns:
            Plugin manifest or None if not found
        """
        if plugin_name not in self._discovered_manifests:
            # Try to rediscover
            await self.discover_plugins()

        return self._discovered_manifests.get(plugin_name)

    async def _load_plugin_implementation(
        self, plugin_name: str, manifest: PluginManifest
    ) -> tuple[Type, str]:
        """Load plugin implementation from filesystem.

        Args:
            plugin_name: Name of plugin
            manifest: Plugin manifest

        Returns:
            Tuple of (plugin_class, plugin_path)

        Raises:
            PluginLoadError: If plugin cannot be loaded
        """
        # Find plugin directory
        plugin_dir = await self._find_plugin_directory(plugin_name)
        if not plugin_dir:
            raise PluginLoadError(
                f"Plugin directory not found for '{plugin_name}'",
                plugin_name,
                self.get_source_type(),
            )

        # Load plugin module
        plugin_class = await self._load_plugin_module(plugin_name, plugin_dir, manifest)

        return plugin_class, str(plugin_dir)

    async def _finalize_plugin_load(
        self,
        plugin_name: str,
        manifest: PluginManifest,
        plugin_class: Type,
        plugin_path: str,
        lazy: bool,
    ) -> None:
        """Override to add audit logging.

        Args:
            plugin_name: Plugin name
            manifest: Plugin manifest
            plugin_class: Loaded plugin class
            plugin_path: Plugin path
            lazy: Whether lazy loading was used
        """
        # Call parent implementation
        await super()._finalize_plugin_load(
            plugin_name, manifest, plugin_class, plugin_path, lazy
        )

        # Add audit logging
        self._create_audit_log(
            action="load_plugin",
            plugin_name=plugin_name,
            success=True,
            details={"path": plugin_path, "lazy": lazy},
        )

    async def reload_plugin(self, plugin_name: str) -> PluginLoadResult:
        """Reload a plugin with hot-reload support.

        Args:
            plugin_name: Name of plugin to reload

        Returns:
            Plugin load result
        """
        if self.enable_hot_reload and plugin_name in self._module_cache:
            # Clear module cache
            del self._module_cache[plugin_name]

            # Find and reload module
            plugin_dir = await self._find_plugin_directory(plugin_name)
            if plugin_dir:
                module_name = f"praxis_plugin_{plugin_name.replace('-', '_')}"
                if module_name in sys.modules:
                    # Remove from sys.modules to force reload
                    del sys.modules[module_name]
                    logger.info(f"Cleared module cache for {plugin_name}")

        # Use parent class reload
        return await super().reload_plugin(plugin_name)

    async def _find_plugin_directories(self) -> List[Path]:
        """Find all plugin directories matching patterns.

        Returns:
            List of plugin directory paths
        """
        plugin_dirs = []

        # Walk directory tree
        for root, _dirs, files in os.walk(self.root_path):
            root_path = Path(root)

            # Check if this directory contains a manifest
            if self.MANIFEST_FILENAME in files:
                # Check patterns
                rel_path = root_path.relative_to(self.root_path)

                # Check exclude patterns first
                excluded = any(
                    fnmatch.fnmatch(str(rel_path), pattern)
                    for pattern in self.exclude_patterns
                )

                if excluded:
                    continue

                # Check include patterns
                included = any(
                    fnmatch.fnmatch(str(rel_path), pattern)
                    for pattern in self.include_patterns
                )

                if included:
                    plugin_dirs.append(root_path)

        return sorted(plugin_dirs)

    async def _find_plugin_directory(self, plugin_name: str) -> Optional[Path]:
        """Find the directory for a specific plugin.

        Args:
            plugin_name: Plugin name to find

        Returns:
            Path to plugin directory or None
        """
        plugin_dirs = await self._find_plugin_directories()

        for plugin_dir in plugin_dirs:
            manifest_path = plugin_dir / self.MANIFEST_FILENAME
            if manifest_path.exists():
                try:
                    manifest = self.manifest_parser.parse_file(manifest_path)
                    if manifest.metadata.name == plugin_name:
                        return plugin_dir
                except Exception:
                    continue  # nosec B112 - Expected behavior to skip invalid manifests

        return None

    async def _load_manifest_from_directory(
        self, directory: Path
    ) -> Optional[PluginManifest]:
        """Load plugin manifest from a directory.

        Args:
            directory: Directory to load manifest from

        Returns:
            Parsed manifest or None
        """
        manifest_path = directory / self.MANIFEST_FILENAME

        if not manifest_path.exists():
            return None

        try:
            manifest = self.manifest_parser.parse_file(manifest_path)

            # Validate directory structure
            has_plugin_module = any(
                (directory / module_name).exists()
                for module_name in self.PLUGIN_MODULE_NAMES
            )

            if not has_plugin_module:
                logger.warning(
                    f"Plugin directory {directory} has manifest but no plugin module "
                    f"(expected one of: {', '.join(self.PLUGIN_MODULE_NAMES)})"
                )
                return None

            return manifest

        except Exception as e:
            logger.error(f"Failed to parse manifest at {manifest_path}: {e}")
            return None

    async def _load_plugin_module(
        self, plugin_name: str, plugin_dir: Path, manifest: PluginManifest
    ) -> Type[PluginBase]:
        """Dynamically load plugin module from directory.

        Args:
            plugin_name: Plugin name
            plugin_dir: Plugin directory path
            manifest: Plugin manifest

        Returns:
            Plugin class
        """
        # Check cache first
        if plugin_name in self._module_cache and not self.enable_hot_reload:
            return self._module_cache[plugin_name]

        # Find plugin module file
        plugin_module_path = None
        for module_name in self.PLUGIN_MODULE_NAMES:
            module_path = plugin_dir / module_name
            if module_path.exists():
                plugin_module_path = module_path
                break

        if not plugin_module_path:
            raise PluginLoadError(
                f"No plugin module found in {plugin_dir}",
                plugin_name,
                self.get_source_type(),
            )

        # Generate the full module name that will be used
        parent_package_name = "praxis_external_plugins"
        plugin_package_name = f"{parent_package_name}.{plugin_name.replace('-', '_')}"
        full_module_name = f"{plugin_package_name}.plugin"

        # Load module dynamically with the full name
        spec = importlib.util.spec_from_file_location(
            full_module_name, plugin_module_path
        )
        if not spec or not spec.loader:
            raise PluginLoadError(
                f"Failed to create module spec for {plugin_module_path}",
                plugin_name,
                self.get_source_type(),
            )

        module = importlib.util.module_from_spec(spec)

        # Add plugin directory to sys.path temporarily
        old_path = sys.path.copy()
        try:
            # Add plugin parent directory to handle imports
            sys.path.insert(0, str(plugin_dir.parent))

            # Create a proper package structure in sys.modules
            # First, create the parent package
            if parent_package_name not in sys.modules:
                parent_module = type(sys)("praxis_external_plugins")
                parent_module.__path__ = [str(plugin_dir.parent)]
                sys.modules[parent_package_name] = parent_module

            # Then create the plugin package
            plugin_package = type(sys)(plugin_package_name)
            plugin_package.__path__ = [str(plugin_dir)]
            plugin_package.__file__ = str(plugin_dir / "__init__.py")
            sys.modules[plugin_package_name] = plugin_package

            # Now set up the actual module
            module.__name__ = full_module_name
            module.__file__ = str(plugin_module_path)
            module.__package__ = plugin_package_name

            # Load __init__.py if it exists
            init_path = plugin_dir / "__init__.py"
            if init_path.exists():
                init_spec = importlib.util.spec_from_file_location(
                    plugin_package_name, init_path
                )
                if init_spec and init_spec.loader:
                    init_module = importlib.util.module_from_spec(init_spec)
                    sys.modules[plugin_package_name] = init_module
                    init_spec.loader.exec_module(init_module)

            # Now load the actual plugin module
            sys.modules[full_module_name] = module
            spec.loader.exec_module(module)

            # Update the module reference to use the full name
            module = sys.modules[full_module_name]
        finally:
            sys.path = old_path

        # Find plugin class
        plugin_class: Optional[Type[PluginBase]] = None
        for entrypoint in manifest.entrypoints:
            class_name = entrypoint.class_name
            if hasattr(module, class_name):
                candidate_class = getattr(module, class_name)
                if isinstance(candidate_class, type) and issubclass(
                    candidate_class, PluginBase
                ):
                    plugin_class = candidate_class
                    break

        if not plugin_class:
            # Try to find any suitable plugin class
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (
                    isinstance(attr, type)
                    and issubclass(attr, PluginBase)
                    and attr is not PluginBase
                ):
                    plugin_class = attr
                    break

        if not plugin_class:
            raise PluginLoadError(
                f"No PluginBase subclass found in {plugin_module_path}",
                plugin_name,
                self.get_source_type(),
            )

        # Cache the class
        self._module_cache[plugin_name] = plugin_class

        return plugin_class

    def get_loaded_plugin_paths(self) -> Dict[str, str]:
        """Get mapping of plugin names to their directory paths.

        Returns:
            Dictionary mapping plugin names to paths
        """
        paths = {}
        for name, metadata in self._loaded_plugins.items():
            if metadata.source_path:
                paths[name] = metadata.source_path
        return paths
