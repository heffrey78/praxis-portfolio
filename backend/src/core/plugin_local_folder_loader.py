"""Local folder plugin loader implementation.

This module implements loading plugins from local filesystem directories,
primarily for development and testing workflows.
"""

import fnmatch
import importlib.util
import logging
import os
import sys
from datetime import datetime, timezone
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

    async def load_plugin(
        self, plugin_name: str, lazy: bool = False
    ) -> PluginLoadResult:
        """Load a specific plugin from the filesystem.

        Args:
            plugin_name: Name of plugin to load
            lazy: If True, defer actual loading until first use

        Returns:
            Plugin load result
        """
        start_time = datetime.now(timezone.utc)

        try:
            # Get manifest
            if plugin_name not in self._discovered_manifests:
                # Try to rediscover
                await self.discover_plugins()

            if plugin_name not in self._discovered_manifests:
                return PluginLoadResult(
                    plugin_name=plugin_name,
                    success=False,
                    error=f"Plugin '{plugin_name}' not found in {self.root_path}",
                    source=self.get_source_type(),
                    source_path=str(self.root_path),
                )

            manifest = self._discovered_manifests[plugin_name]

            # Validate manifest
            validation_errors = self.validate_manifest(manifest)
            if validation_errors:
                return PluginLoadResult(
                    plugin_name=plugin_name,
                    success=False,
                    error="; ".join(validation_errors),
                    manifest=manifest,
                    source=self.get_source_type(),
                    source_path=str(self.root_path),
                )

            # Find plugin directory
            plugin_dir = await self._find_plugin_directory(plugin_name)
            if not plugin_dir:
                return PluginLoadResult(
                    plugin_name=plugin_name,
                    success=False,
                    error=f"Plugin directory not found for '{plugin_name}'",
                    manifest=manifest,
                    source=self.get_source_type(),
                    source_path=str(self.root_path),
                )

            # Load plugin module
            plugin_class = await self._load_plugin_module(
                plugin_name, plugin_dir, manifest
            )

            # Record successful load
            await self._record_plugin_load(manifest, plugin_class, str(plugin_dir))

            # Create audit log
            self._create_audit_log(
                action="load_plugin",
                plugin_name=plugin_name,
                success=True,
                details={"path": str(plugin_dir), "lazy": lazy},
            )

            load_time_ms = (
                datetime.now(timezone.utc) - start_time
            ).total_seconds() * 1000

            return PluginLoadResult(
                plugin_name=plugin_name,
                success=True,
                plugin_class=plugin_class,
                manifest=manifest,
                source=self.get_source_type(),
                source_path=str(plugin_dir),
                load_time_ms=load_time_ms,
            )

        except Exception as e:
            import traceback

            tb = traceback.format_exc()
            logger.error(f"Failed to load plugin {plugin_name}: {e}\n{tb}")
            self._create_audit_log(
                action="load_plugin",
                plugin_name=plugin_name,
                success=False,
                details={"error": str(e), "traceback": tb},
            )

            raise PluginLoadError(
                f"Failed to load plugin '{plugin_name}': {str(e)}",
                plugin_name,
                self.get_source_type(),
                e,
            ) from e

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
                    continue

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

        # Generate unique module name
        module_name = f"praxis_plugin_{plugin_name.replace('-', '_')}"

        # Load module dynamically
        spec = importlib.util.spec_from_file_location(module_name, plugin_module_path)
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
            parent_package_name = "praxis_external_plugins"
            if parent_package_name not in sys.modules:
                parent_module = type(sys)("praxis_external_plugins")
                parent_module.__path__ = [str(plugin_dir.parent)]
                sys.modules[parent_package_name] = parent_module

            # Then create the plugin package
            plugin_package_name = (
                f"{parent_package_name}.{plugin_name.replace('-', '_')}"
            )
            plugin_package = type(sys)(plugin_package_name)
            plugin_package.__path__ = [str(plugin_dir)]
            plugin_package.__file__ = str(plugin_dir / "__init__.py")
            sys.modules[plugin_package_name] = plugin_package

            # Now set up the actual module
            full_module_name = f"{plugin_package_name}.plugin"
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
        plugin_class = None
        for entrypoint in manifest.entrypoints:
            class_name = entrypoint.class_name
            if hasattr(module, class_name):
                candidate_class = getattr(module, class_name)
                if isinstance(candidate_class, type):
                    # Check if it's a PluginBase subclass or has required attributes
                    if issubclass(candidate_class, PluginBase) or (
                        hasattr(candidate_class, "run")
                        and hasattr(candidate_class, "NAME")
                        and hasattr(candidate_class, "VERSION")
                    ):
                        plugin_class = candidate_class
                        break

        if not plugin_class:
            # Try to find any suitable plugin class
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if isinstance(attr, type):
                    # Check PluginBase subclass
                    if (
                        issubclass(attr, PluginBase)
                        and attr is not PluginBase
                        or (
                            hasattr(attr, "run")
                            and hasattr(attr, "NAME")
                            and hasattr(attr, "VERSION")
                            and attr_name.endswith("Plugin")
                        )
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
