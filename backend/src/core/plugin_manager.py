"""Plugin manager for coordinating multiple plugin loaders.

This module provides centralized plugin management across different sources
with unified discovery, loading, and lifecycle management.
"""

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type

from src.core.plugin_dependency_isolator import DependencyIsolator

if TYPE_CHECKING:
    from src.core.plugin_dependency_isolator import PluginEnvironment
from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadError,
    PluginLoadResult,
    PluginLoadState,
    PluginMetadata,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_manifest import PluginManifest
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PluginManager:
    """Manages plugins from multiple sources with unified interface."""

    def __init__(
        self,
        security_context: Optional[SecurityContext] = None,
        enable_dependency_isolation: bool = False,
        dependency_base_path: Optional[Path] = None,
    ) -> None:
        """Initialize plugin manager.

        Args:
            security_context: Default security context for all loaders
            enable_dependency_isolation: Whether to enable dependency isolation
            dependency_base_path: Base path for virtual environments
        """
        self.security_context = security_context or SecurityContext()
        self._loaders: Dict[PluginSource, PluginLoader] = {}
        self._plugin_registry: Dict[str, PluginMetadata] = {}
        self._load_lock = asyncio.Lock()
        self._initialized = False

        # Dependency isolation
        self.enable_dependency_isolation = enable_dependency_isolation
        self.dependency_isolator: Optional[DependencyIsolator] = None
        self._plugin_environments: Dict[str, "PluginEnvironment"] = {}
        if enable_dependency_isolation:
            if not dependency_base_path:
                dependency_base_path = Path.home() / ".praxis" / "environments"
            self.dependency_isolator = DependencyIsolator(dependency_base_path)

    def register_loader(self, loader: PluginLoader) -> None:
        """Register a plugin loader.

        Args:
            loader: Plugin loader to register
        """
        source_type = loader.get_source_type()
        if source_type in self._loaders:
            logger.warning(f"Replacing existing loader for source {source_type}")

        self._loaders[source_type] = loader
        logger.info(f"Registered plugin loader for source {source_type}")

    async def initialize(self, lazy: bool = True) -> None:
        """Initialize the plugin manager and discover plugins.

        Args:
            lazy: If True, defer actual plugin loading
        """
        if self._initialized:
            return

        async with self._load_lock:
            if self._initialized:  # Double-check after acquiring lock
                return

            logger.info("Initializing plugin manager")

            # Discover and load plugins from all sources
            tasks = []
            for source, loader in self._loaders.items():
                logger.info(f"Loading plugins from source: {source}")
                tasks.append(self._load_from_source(loader, lazy))

            if tasks:
                results = await asyncio.gather(*tasks, return_exceptions=True)
                for i, result in enumerate(results):
                    if isinstance(result, Exception):
                        source = list(self._loaders.keys())[i]
                        logger.error(f"Failed to load plugins from {source}: {result}")

            self._initialized = True
            logger.info(
                f"Plugin manager initialized with {len(self._plugin_registry)} plugins"
            )

    async def _load_from_source(self, loader: PluginLoader, lazy: bool) -> None:
        """Load plugins from a specific source.

        Args:
            loader: Plugin loader to use
            lazy: If True, defer actual loading
        """
        try:
            results = await loader.load_all_plugins(lazy=lazy)

            for plugin_name, result in results.items():
                if result.success:
                    # Check for conflicts
                    if plugin_name in self._plugin_registry:
                        existing = self._plugin_registry[plugin_name]
                        logger.warning(
                            f"Plugin {plugin_name} already loaded from {existing.source}. "
                            f"Skipping duplicate from {result.source}"
                        )
                        continue

                    # Register plugin metadata
                    metadata = loader.get_plugin_metadata(plugin_name)
                    if metadata:
                        self._plugin_registry[plugin_name] = metadata
                        logger.info(
                            f"Registered plugin {plugin_name} from {result.source}"
                        )
                else:
                    logger.error(f"Failed to load plugin {plugin_name}: {result.error}")

        except Exception as e:
            logger.error(f"Error loading plugins from {loader.get_source_type()}: {e}")
            raise

    async def discover_all_plugins(self) -> List[PluginManifest]:
        """Discover all available plugins from all sources.

        Returns:
            List of all discovered plugin manifests
        """
        all_manifests = []

        for source, loader in self._loaders.items():
            try:
                manifests = await loader.discover_plugins()
                all_manifests.extend(manifests)
                logger.info(f"Discovered {len(manifests)} plugins from {source}")
            except Exception as e:
                logger.error(f"Failed to discover plugins from {source}: {e}")

        return all_manifests

    async def load_plugin(
        self, plugin_name: str, force: bool = False
    ) -> PluginLoadResult:
        """Load a specific plugin.

        Args:
            plugin_name: Name of plugin to load
            force: If True, reload even if already loaded

        Returns:
            Plugin load result
        """
        # Check if already loaded
        if not force and plugin_name in self._plugin_registry:
            metadata = self._plugin_registry[plugin_name]
            if metadata.state == PluginLoadState.LOADED:
                return PluginLoadResult(
                    plugin_name=plugin_name,
                    success=True,
                    plugin_class=metadata.plugin_class,
                    manifest=metadata.manifest,
                    source=metadata.source,
                    source_path=metadata.source_path,
                )

        # Find which loader can handle this plugin
        for source, loader in self._loaders.items():
            try:
                manifests = await loader.discover_plugins()
                manifest_dict = {m.metadata.name: m for m in manifests}

                if plugin_name in manifest_dict:
                    result = await loader.load_plugin(plugin_name, lazy=False)

                    if result.success:
                        # Apply dependency isolation if enabled
                        if (
                            self.enable_dependency_isolation
                            and self.dependency_isolator
                        ):
                            result = await self._apply_dependency_isolation(result)

                        # Update registry
                        metadata_maybe = loader.get_plugin_metadata(plugin_name)
                        if metadata_maybe is None:
                            raise PluginLoadError(
                                f"No metadata found for loaded plugin '{plugin_name}'",
                                plugin_name,
                                loader.get_source_type(),
                            )
                        plugin_metadata: PluginMetadata = metadata_maybe
                        self._plugin_registry[plugin_name] = plugin_metadata

                    return result

            except Exception as e:
                logger.error(f"Error loading plugin {plugin_name} from {source}: {e}")

        # Plugin not found
        return PluginLoadResult(
            plugin_name=plugin_name,
            success=False,
            error=f"Plugin '{plugin_name}' not found in any source",
        )

    async def unload_plugin(self, plugin_name: str) -> bool:
        """Unload a plugin.

        Args:
            plugin_name: Name of plugin to unload

        Returns:
            True if successful
        """
        if plugin_name not in self._plugin_registry:
            return False

        metadata = self._plugin_registry[plugin_name]

        # Clean up isolated environment if exists
        if (
            self.enable_dependency_isolation
            and self.dependency_isolator
            and plugin_name in self._plugin_environments
        ):
            self.dependency_isolator.cleanup_environment(plugin_name)
            del self._plugin_environments[plugin_name]
            logger.info(f"Cleaned up isolated environment for {plugin_name}")

        # Find the loader that loaded this plugin
        loader = self._loaders.get(metadata.source)
        if loader:
            success = await loader.unload_plugin(plugin_name)
            if success:
                del self._plugin_registry[plugin_name]
                return True

        return False

    async def reload_plugin(self, plugin_name: str) -> PluginLoadResult:
        """Reload a plugin.

        Args:
            plugin_name: Name of plugin to reload

        Returns:
            Plugin load result
        """
        await self.unload_plugin(plugin_name)
        return await self.load_plugin(plugin_name, force=True)

    def get_plugin(self, plugin_name: str) -> Optional[Type[PluginBase]]:
        """Get a plugin class by name.

        Args:
            plugin_name: Plugin name

        Returns:
            Plugin class or None if not found
        """
        metadata = self._plugin_registry.get(plugin_name)
        if metadata and metadata.state == PluginLoadState.LOADED:
            return metadata.plugin_class
        return None

    def get_all_plugins(self) -> Dict[str, Type[PluginBase]]:
        """Get all loaded plugin classes.

        Returns:
            Dictionary mapping plugin names to classes
        """
        return {
            name: metadata.plugin_class
            for name, metadata in self._plugin_registry.items()
            if metadata.state == PluginLoadState.LOADED
        }

    def get_plugin_metadata(self, plugin_name: str) -> Optional[PluginMetadata]:
        """Get metadata for a plugin.

        Args:
            plugin_name: Plugin name

        Returns:
            Plugin metadata or None
        """
        return self._plugin_registry.get(plugin_name)

    async def _apply_dependency_isolation(
        self, result: PluginLoadResult
    ) -> PluginLoadResult:
        """Apply dependency isolation to a loaded plugin.

        Args:
            result: Plugin load result

        Returns:
            Updated plugin load result
        """
        if not result.success or not result.manifest:
            return result

        if self.dependency_isolator is None:
            raise RuntimeError(
                "Dependency isolator is not initialized. This indicates a programming error: "
                "_apply_dependency_isolation should only be called when enable_dependency_isolation=True "
                "and the dependency_isolator has been properly initialized in the constructor."
            )

        try:
            # Create isolated environment
            env = await self.dependency_isolator.create_environment(
                result.plugin_name, result.manifest
            )

            # Activate the environment
            env.activate()

            logger.info(
                f"Created isolated environment for plugin {result.plugin_name} "
                f"at {env.env_path}"
            )

            # Store environment info
            self._plugin_environments[result.plugin_name] = env

        except Exception as e:
            logger.error(
                f"Failed to create isolated environment for {result.plugin_name}: {e}"
            )
            result.warnings.append(f"Dependency isolation failed: {e}")
            # Don't fail the plugin load, just warn

        return result

    def get_plugins_by_capability(self, capability: str) -> List[str]:
        """Get plugins that require a specific capability.

        Args:
            capability: Capability name

        Returns:
            List of plugin names
        """
        plugins = []
        for name, metadata in self._plugin_registry.items():
            if any(cap.name == capability for cap in metadata.manifest.capabilities):
                plugins.append(name)
        return plugins

    def get_plugins_by_source(self, source: PluginSource) -> List[str]:
        """Get plugins loaded from a specific source.

        Args:
            source: Plugin source type

        Returns:
            List of plugin names
        """
        return [
            name
            for name, metadata in self._plugin_registry.items()
            if metadata.source == source
        ]

    def get_plugin_stats(self) -> Dict[str, Any]:
        """Get statistics about loaded plugins.

        Returns:
            Dictionary with plugin statistics
        """
        stats: Dict[str, Any] = {
            "total_plugins": len(self._plugin_registry),
            "by_source": {},
            "by_state": {},
            "total_errors": 0,
            "total_execution_time_ms": 0.0,
        }

        for metadata in self._plugin_registry.values():
            # Count by source
            source_key = metadata.source.value
            stats["by_source"][source_key] = stats["by_source"].get(source_key, 0) + 1

            # Count by state
            state_key = metadata.state.value
            stats["by_state"][state_key] = stats["by_state"].get(state_key, 0) + 1

            # Aggregate errors and execution time
            stats["total_errors"] += metadata.error_count
            stats["total_execution_time_ms"] += metadata.total_execution_time_ms

        return stats

    async def shutdown(self) -> None:
        """Shutdown plugin manager and unload all plugins."""
        logger.info("Shutting down plugin manager")

        # Unload all plugins
        plugin_names = list(self._plugin_registry.keys())
        for plugin_name in plugin_names:
            try:
                await self.unload_plugin(plugin_name)
            except Exception as e:
                logger.error(f"Error unloading plugin {plugin_name}: {e}")

        self._plugin_registry.clear()
        self._initialized = False
        logger.info("Plugin manager shutdown complete")
