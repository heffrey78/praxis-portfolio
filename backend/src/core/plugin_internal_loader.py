"""Internal plugin loader for built-in plugins.

This module provides a wrapper around PluginDiscovery to make it compatible
with the PluginLoader interface for use with PluginManager.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Type

from src.core.plugin_discovery import PluginDiscovery
from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadResult,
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

    async def load_plugin(
        self, plugin_name: str, lazy: bool = False
    ) -> PluginLoadResult:
        """Load a specific internal plugin.

        Args:
            plugin_name: Name of plugin to load
            lazy: Ignored for internal plugins (always loaded)

        Returns:
            Plugin load result
        """
        start_time = datetime.now(timezone.utc)

        # Ensure plugins are discovered
        if not self._discovered_plugins:
            await self.discover_plugins()

        if plugin_name not in self._discovered_plugins:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error=f"Internal plugin '{plugin_name}' not found",
                source=self.get_source_type(),
                source_path=str(self.plugins_dir),
            )

        plugin_class = self._discovered_plugins[plugin_name]
        manifest = self._generated_manifests.get(plugin_name)

        # Record successful load
        await self._record_plugin_load(manifest, plugin_class, str(self.plugins_dir))

        # Create audit log
        self._create_audit_log(
            action="load_plugin",
            plugin_name=plugin_name,
            success=True,
            details={"internal": True},
        )

        load_time_ms = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        return PluginLoadResult(
            plugin_name=plugin_name,
            success=True,
            plugin_class=plugin_class,
            manifest=manifest,
            source=self.get_source_type(),
            source_path=str(self.plugins_dir),
            load_time_ms=load_time_ms,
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
        )