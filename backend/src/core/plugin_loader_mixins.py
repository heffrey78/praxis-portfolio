"""Mixins for plugin loaders to eliminate code duplication.

This module provides mixins that extract common functionality from plugin loaders,
following the DRY (Don't Repeat Yourself) principle.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Optional, Type

from src.core.plugin_loader_base import PluginManifest
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class FilesystemDiscoveryMixin:
    """Mixin for plugin loaders that discover plugins from filesystem.

    Provides common functionality for:
    - Caching discovered manifests
    - Finding plugin directories
    - Loading manifests from directories
    """

    MANIFEST_FILENAME = "praxis_plugin.yaml"

    def __init__(self) -> None:
        """Initialize filesystem discovery state."""
        self._discovered_manifests: Dict[str, PluginManifest] = {}

    async def _ensure_manifest_discovered_filesystem(
        self, plugin_name: str
    ) -> Optional[PluginManifest]:
        """Ensure manifest is discovered for plugin using filesystem cache.

        Args:
            plugin_name: Name of plugin

        Returns:
            Plugin manifest or None if not found
        """
        if plugin_name not in self._discovered_manifests and hasattr(
            self, "discover_plugins"
        ):
            # Try to rediscover
            await self.discover_plugins()  # type: ignore[attr-defined]

        return self._discovered_manifests.get(plugin_name)

    def _cache_discovered_manifest(self, manifest: PluginManifest) -> None:
        """Cache a discovered manifest.

        Args:
            manifest: Manifest to cache
        """
        self._discovered_manifests[manifest.metadata.name] = manifest


class AuditLoggingMixin:
    """Mixin for standardized audit logging across plugin loaders.

    Provides common functionality for:
    - Creating audit log entries
    - Wrapping finalize_plugin_load with audit logging
    """

    async def _finalize_plugin_load_with_audit(
        self,
        plugin_name: str,
        manifest: PluginManifest,
        plugin_class: Type,
        plugin_path: str,
        lazy: bool,
        audit_details: Optional[Dict] = None,
    ) -> None:
        """Finalize plugin load with audit logging.

        Args:
            plugin_name: Plugin name
            manifest: Plugin manifest
            plugin_class: Loaded plugin class
            plugin_path: Plugin path
            lazy: Whether lazy loading was used
            audit_details: Additional details for audit log
        """
        # Call parent implementation
        if hasattr(super(), "_finalize_plugin_load"):
            await super()._finalize_plugin_load(  # type: ignore[misc]
                plugin_name, manifest, plugin_class, plugin_path, lazy
            )

        # Prepare audit details
        details = audit_details or {}
        if "path" not in details and plugin_path:
            details["path"] = plugin_path
        if "lazy" not in details:
            details["lazy"] = lazy

        # Add audit logging
        if hasattr(self, "_create_audit_log"):
            self._create_audit_log(  # type: ignore[attr-defined]
                action="load_plugin",
                plugin_name=plugin_name,
                success=True,
                details=details,
            )


class ModuleLoadingMixin:
    """Mixin for common module loading patterns.

    Provides common functionality for:
    - Module caching
    - Module name generation
    - Error handling patterns
    """

    def __init__(self) -> None:
        """Initialize module loading state."""
        self._module_cache: Dict[str, Type[PluginBase]] = {}

    def _get_cached_module(
        self, plugin_name: str, enable_hot_reload: bool = False
    ) -> Optional[Type[PluginBase]]:
        """Get cached module if available and hot reload is disabled.

        Args:
            plugin_name: Plugin name
            enable_hot_reload: Whether hot reload is enabled

        Returns:
            Cached plugin class or None
        """
        if plugin_name in self._module_cache and not enable_hot_reload:
            return self._module_cache[plugin_name]
        return None

    def _cache_module(self, plugin_name: str, plugin_class: Type[PluginBase]) -> None:
        """Cache a loaded module.

        Args:
            plugin_name: Plugin name
            plugin_class: Plugin class to cache
        """
        self._module_cache[plugin_name] = plugin_class

    def _generate_module_name(
        self, plugin_name: str, prefix: str = "praxis_plugin"
    ) -> str:
        """Generate a unique module name for a plugin.

        Args:
            plugin_name: Plugin name
            prefix: Module name prefix

        Returns:
            Generated module name
        """
        sanitized_name = plugin_name.replace("-", "_")
        return f"{prefix}_{sanitized_name}"


class ManifestCachingMixin:
    """Mixin for manifest caching patterns common across loaders.

    Provides functionality for:
    - Manifest caching by plugin name
    - Cache invalidation on rediscovery
    """

    def __init__(self) -> None:
        """Initialize manifest caching state."""
        self._manifest_cache: Dict[str, PluginManifest] = {}
        self._cache_timestamp: Optional[datetime] = None

    def _cache_manifest(self, plugin_name: str, manifest: PluginManifest) -> None:
        """Cache a manifest.

        Args:
            plugin_name: Plugin name
            manifest: Manifest to cache
        """
        self._manifest_cache[plugin_name] = manifest
        if not self._cache_timestamp:
            self._cache_timestamp = datetime.now(timezone.utc)

    def _get_cached_manifest(self, plugin_name: str) -> Optional[PluginManifest]:
        """Get cached manifest.

        Args:
            plugin_name: Plugin name

        Returns:
            Cached manifest or None
        """
        return self._manifest_cache.get(plugin_name)

    def _clear_manifest_cache(self) -> None:
        """Clear the manifest cache."""
        self._manifest_cache.clear()
        self._cache_timestamp = None
