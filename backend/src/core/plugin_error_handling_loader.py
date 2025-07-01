"""Example plugin loader demonstrating standardized error handling patterns.

This module shows how the mixins can be used to create consistent error handling
across different plugin loader implementations.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Type

from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadError,
    PluginLoadResult,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_loader_mixins import (
    AuditLoggingMixin,
    FilesystemDiscoveryMixin,
    ModuleLoadingMixin,
)
from src.core.plugin_manifest import PluginManifest
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class ErrorHandlingPluginLoader(
    AuditLoggingMixin, FilesystemDiscoveryMixin, ModuleLoadingMixin, PluginLoader
):
    """Example loader demonstrating standardized error handling with mixins.

    This loader provides enhanced error handling and recovery capabilities
    while leveraging the common mixins for audit logging, filesystem discovery,
    and module loading.
    """

    def __init__(
        self,
        root_path: Path,
        security_context: Optional[SecurityContext] = None,
        max_retries: int = 3,
        continue_on_error: bool = True,
    ) -> None:
        """Initialize error handling plugin loader.

        Args:
            root_path: Root directory containing plugins
            security_context: Security context for plugin validation
            max_retries: Maximum number of retry attempts for failed loads
            continue_on_error: Whether to continue loading other plugins on error
        """
        PluginLoader.__init__(self, security_context)
        FilesystemDiscoveryMixin.__init__(self)
        ModuleLoadingMixin.__init__(self)
        self.root_path = Path(root_path).resolve()
        self.max_retries = max_retries
        self.continue_on_error = continue_on_error
        self._error_count: Dict[str, int] = {}

    def get_source_type(self) -> PluginSource:
        """Get the source type for this loader."""
        return PluginSource.LOCAL_FOLDER

    async def discover_plugins(self) -> List[PluginManifest]:
        """Discover available plugins with enhanced error recovery.

        Returns:
            List of discovered plugin manifests
        """
        manifests = []
        self._discovered_manifests.clear()

        logger.info(f"Discovering plugins in: {self.root_path}")

        # Example simplified discovery (would be more complex in real implementation)
        for plugin_dir in self.root_path.iterdir():
            if not plugin_dir.is_dir():
                continue

            manifest_path = plugin_dir / "praxis_plugin.yaml"
            if not manifest_path.exists():
                continue

            try:
                manifest = self.manifest_parser.parse_file(manifest_path)
                manifests.append(manifest)
                self._cache_discovered_manifest(manifest)
                logger.info(f"Discovered plugin: {manifest.metadata.name}")
            except Exception as e:
                logger.error(f"Failed to parse manifest at {manifest_path}: {e}")
                if not self.continue_on_error:
                    raise

        return manifests

    async def _ensure_manifest_discovered(
        self, plugin_name: str
    ) -> Optional[PluginManifest]:
        """Use mixin for manifest discovery."""
        return await self._ensure_manifest_discovered_filesystem(plugin_name)

    async def _load_plugin_implementation(
        self, plugin_name: str, manifest: PluginManifest
    ) -> tuple[Type, str]:
        """Load plugin implementation with retry logic.

        Args:
            plugin_name: Name of plugin
            manifest: Plugin manifest

        Returns:
            Tuple of (plugin_class, plugin_path)

        Raises:
            PluginLoadError: If plugin cannot be loaded after retries
        """
        # Check cache first
        cached_module = self._get_cached_module(plugin_name)
        if cached_module:
            return cached_module, str(self.root_path / plugin_name)

        # Attempt to load with retries
        last_error = None
        for attempt in range(self.max_retries):
            try:
                # Simplified implementation - real would do actual module loading
                plugin_path = self.root_path / plugin_name
                if not plugin_path.exists():
                    raise PluginLoadError(
                        f"Plugin directory not found: {plugin_path}",
                        plugin_name,
                        self.get_source_type(),
                    )

                # Mock plugin class for demonstration
                plugin_class = type(f"{plugin_name}Plugin", (PluginBase,), {})

                # Cache the loaded module
                self._cache_module(plugin_name, plugin_class)

                # Reset error count on successful load
                self._error_count[plugin_name] = 0

                return plugin_class, str(plugin_path)

            except Exception as e:
                last_error = e
                self._error_count[plugin_name] = (
                    self._error_count.get(plugin_name, 0) + 1
                )

                if attempt < self.max_retries - 1:
                    logger.warning(
                        f"Failed to load plugin {plugin_name} (attempt {attempt + 1}/{self.max_retries}): {e}"
                    )
                    # Could add exponential backoff here
                else:
                    logger.error(
                        f"Failed to load plugin {plugin_name} after {self.max_retries} attempts: {e}"
                    )

        # All retries exhausted
        raise PluginLoadError(
            f"Failed to load plugin '{plugin_name}' after {self.max_retries} attempts",
            plugin_name,
            self.get_source_type(),
            last_error,
        )

    async def _finalize_plugin_load(
        self,
        plugin_name: str,
        manifest: PluginManifest,
        plugin_class: Type,
        plugin_path: str,
        lazy: bool,
    ) -> None:
        """Finalize plugin load with enhanced audit details.

        Args:
            plugin_name: Plugin name
            manifest: Plugin manifest
            plugin_class: Loaded plugin class
            plugin_path: Plugin path
            lazy: Whether lazy loading was used
        """
        # Use mixin method for audit logging with additional details
        await self._finalize_plugin_load_with_audit(
            plugin_name,
            manifest,
            plugin_class,
            plugin_path,
            lazy,
            audit_details={
                "error_count": self._error_count.get(plugin_name, 0),
                "retry_enabled": self.max_retries > 1,
            },
        )

    async def load_all_plugins(self, lazy: bool = True) -> Dict[str, PluginLoadResult]:
        """Load all plugins with enhanced error handling.

        Args:
            lazy: If True, defer actual loading until first use

        Returns:
            Dictionary mapping plugin names to load results
        """
        results = await super().load_all_plugins(lazy)

        # Log summary statistics
        total_plugins = len(results)
        successful = sum(1 for r in results.values() if r.success)
        failed = total_plugins - successful

        logger.info(
            f"Plugin loading complete: {successful}/{total_plugins} successful, "
            f"{failed} failed"
        )

        if self._error_count:
            logger.warning(
                f"Plugins with errors: {', '.join(self._error_count.keys())}"
            )

        return results

    def get_error_statistics(self) -> Dict[str, int]:
        """Get error count statistics for all plugins.

        Returns:
            Dictionary mapping plugin names to error counts
        """
        return self._error_count.copy()
