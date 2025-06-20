"""Internal plugin loader for built-in plugins.

This module provides a wrapper around PluginDiscovery to make it compatible
with the PluginLoader interface for use with PluginManager.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Type

from src.core.plugin_discovery import PluginDiscovery
from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadError,
    PluginSource,
    SecurityContext,
)
from src.core.plugin_manifest import (
    PluginCompatibility,
    PluginEntrypoint,
    PluginManifest,
    PluginMetadata,
)
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class InternalPluginLoader(PluginLoader):
    """Loads internal plugins using existing PluginDiscovery."""

    def __init__(
        self,
        plugins_dir: Path,
        security_context: Optional[SecurityContext] = None,
    ):
        """Initialize internal plugin loader.

        Args:
            plugins_dir: Directory containing internal plugins
            security_context: Security context for plugin validation
        """
        super().__init__(security_context)
        self.plugins_dir = plugins_dir
        self.discovery = PluginDiscovery(plugins_dir)
        self._discovered_plugins: Dict[str, Type[PluginBase]] = {}
        self._generated_manifests: Dict[str, PluginManifest] = {}

    def get_source_type(self) -> PluginSource:
        """Get the source type for this loader."""
        return PluginSource.BUILTIN

    async def discover_plugins(self) -> List[PluginManifest]:
        """Discover available internal plugins.

        Returns:
            List of generated plugin manifests
        """
        raw_plugins = self.discovery.discover_plugins()
        self._discovered_plugins = {}
        manifests = []

        for plugin_name, plugin_class in raw_plugins.items():
            # Normalize plugin name (convert underscores to hyphens)
            normalized_name = plugin_name.replace("_", "-")

            # Store with normalized name
            self._discovered_plugins[normalized_name] = plugin_class

            # Generate manifest from plugin class
            manifest = self._generate_manifest_from_class(normalized_name, plugin_class)
            self._generated_manifests[normalized_name] = manifest
            manifests.append(manifest)

        logger.info(f"Discovered {len(manifests)} internal plugins")
        return manifests

    async def _ensure_manifest_discovered(
        self, plugin_name: str
    ) -> Optional[PluginManifest]:
        """Override to use internal plugin discovery.

        Args:
            plugin_name: Name of plugin

        Returns:
            Plugin manifest or None if not found
        """
        # Ensure plugins are discovered
        if not self._discovered_plugins:
            await self.discover_plugins()

        return self._generated_manifests.get(plugin_name)

    async def _load_plugin_implementation(
        self, plugin_name: str, manifest: PluginManifest
    ) -> tuple[Type, str]:
        """Load internal plugin implementation.

        Args:
            plugin_name: Name of plugin
            manifest: Plugin manifest

        Returns:
            Tuple of (plugin_class, plugin_path)

        Raises:
            PluginLoadError: If plugin cannot be loaded
        """
        if plugin_name not in self._discovered_plugins:
            raise PluginLoadError(
                f"Internal plugin '{plugin_name}' not found",
                plugin_name,
                self.get_source_type(),
            )

        plugin_class = self._discovered_plugins[plugin_name]
        return plugin_class, str(self.plugins_dir)

    async def _finalize_plugin_load(
        self,
        plugin_name: str,
        manifest: PluginManifest,
        plugin_class: Type,
        plugin_path: str,
        lazy: bool,
    ) -> None:
        """Override to add audit logging for internal plugins.

        Args:
            plugin_name: Plugin name
            manifest: Plugin manifest
            plugin_class: Loaded plugin class
            plugin_path: Plugin path
            lazy: Whether lazy loading was used (ignored for internal)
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
            details={"internal": True},
        )

    def _generate_manifest_from_class(
        self, plugin_name: str, plugin_class: Type[PluginBase]
    ) -> PluginManifest:
        """Generate a manifest from a plugin class.

        Args:
            plugin_name: Plugin name
            plugin_class: Plugin class

        Returns:
            Generated manifest
        """
        # Extract metadata from class
        version = getattr(plugin_class, "VERSION", "1.0.0")
        description = plugin_class.__doc__ or f"Internal {plugin_name} plugin"

        # Clean up description
        if description:
            description = description.strip().split("\n")[0]

        # Create metadata (convert underscores to hyphens for naming convention)
        metadata = PluginMetadata(
            name=plugin_name.replace("_", "-"),
            version=version,
            description=description,
            author="Praxis Team",
            author_email="team@praxis.ai",
        )

        # Create compatibility info
        compatibility = PluginCompatibility(
            praxis=">=1.0.0",
            python=">=3.8",
        )

        # Create entrypoint
        module_path = f"src.plugins.{plugin_class.__module__.split('.')[-2]}.{plugin_class.__module__.split('.')[-1]}"
        entrypoint = PluginEntrypoint(
            name=plugin_name,
            module=module_path,
            class_name=plugin_class.__name__,
        )

        # Create manifest
        return PluginManifest(
            api_version="praxis/v1",
            kind="PluginManifest",
            metadata=metadata,
            compatibility=compatibility,
            capabilities=[],  # Internal plugins have full access
            dependencies=[],
            entrypoints=[entrypoint],
            signature=None,  # Internal plugins don't need signatures
        )
