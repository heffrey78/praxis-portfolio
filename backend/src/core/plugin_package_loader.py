"""Package-based plugin loader.

This loader discovers plugins that are distributed and installed as
Python packages.  A package declares itself as a Praxis plugin by
exposing an *entry-point* in the ``praxis.plugins`` group pointing to
the module that contains the manifest file and plugin implementation.

Example ``pyproject.toml`` snippet::

    [project.entry-points."praxis.plugins"]
    my-cool-plugin = "my_cool_plugin"

At runtime the loader resolves the entry-points, locates a
``praxis_plugin.yaml`` within that module’s package directory, parses
the manifest, and loads the plugin class specified by the manifest’s
``entrypoints`` section.

Security-wise we reuse the same validation pipeline provided by the
abstract ``PluginLoader`` base class.
"""

from __future__ import annotations

import importlib
import importlib.metadata
import logging
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Type

from src.core.plugin_loader_base import (
    PluginLoader,
    PluginLoadError,
    PluginSource,
)
from src.core.plugin_loader_mixins import (
    AuditLoggingMixin,
    ManifestCachingMixin,
)

if TYPE_CHECKING:
    from types import ModuleType

    from src.core.plugin_loader_base import SecurityContext
    from src.core.plugin_manifest import PluginManifest
    from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PackagePluginLoader(AuditLoggingMixin, ManifestCachingMixin, PluginLoader):
    """Loader that discovers plugins via ``importlib.metadata.entry_points``."""

    MANIFEST_FILENAME = "praxis_plugin.yaml"
    ENTRYPOINT_GROUP = "praxis.plugins"

    def __init__(self, security_context: Optional["SecurityContext"] = None) -> None:
        PluginLoader.__init__(self, security_context)
        ManifestCachingMixin.__init__(self)

    # ---------------------------------------------------------------------
    # PluginLoader abstract API
    # ---------------------------------------------------------------------

    def get_source_type(self) -> PluginSource:  # noqa: D401
        return PluginSource.PACKAGE

    async def discover_plugins(self) -> List["PluginManifest"]:  # noqa: D401
        manifests: List["PluginManifest"] = []

        def _find_manifest(module: "ModuleType") -> Optional[Path]:
            module_path = Path(module.__file__ or "").resolve()
            for parent in [module_path.parent] + list(module_path.parents):
                manifest_path = parent / self.MANIFEST_FILENAME
                if manifest_path.exists():
                    return manifest_path
            return None

        for ep in importlib.metadata.entry_points(group=self.ENTRYPOINT_GROUP):
            plugin_name = ep.name
            cached_manifest = self._get_cached_manifest(plugin_name)
            if cached_manifest:
                manifests.append(cached_manifest)
                continue

            try:
                module = importlib.import_module(ep.value)
                manifest_path = _find_manifest(module)
                if not manifest_path:
                    logger.warning(
                        "Entry-point %s does not ship a %s file",
                        plugin_name,
                        self.MANIFEST_FILENAME,
                    )
                    continue

                manifest = self.manifest_parser.parse_yaml(manifest_path)

                # Cache + collect
                self._cache_manifest(manifest.metadata.name, manifest)
                manifests.append(manifest)

            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "Failed to inspect plugin entry-point %s: %s", plugin_name, exc
                )

        return manifests

    async def _ensure_manifest_discovered(
        self, plugin_name: str
    ) -> Optional["PluginManifest"]:
        """Override to use cached manifests from entry-points.

        Args:
            plugin_name: Name of plugin

        Returns:
            Plugin manifest or None if not found
        """
        cached_manifest = self._get_cached_manifest(plugin_name)
        if not cached_manifest:
            await self.discover_plugins()
            cached_manifest = self._get_cached_manifest(plugin_name)

        return cached_manifest

    async def _load_plugin_implementation(
        self, plugin_name: str, manifest: "PluginManifest"
    ) -> tuple[Type, str]:
        """Load plugin implementation from package.

        Args:
            plugin_name: Name of plugin
            manifest: Plugin manifest

        Returns:
            Tuple of (plugin_class, module_path)

        Raises:
            PluginLoadError: If plugin cannot be loaded
        """
        # Load plugin class – we take the first entrypoint specified in the manifest.
        if not manifest.entrypoints:
            raise PluginLoadError(
                "Manifest does not declare any entrypoints",
                plugin_name,
                self.get_source_type(),
            )

        ep_def = manifest.entrypoints[0]
        try:
            module = importlib.import_module(ep_def.module)
            plugin_class: Type["PluginBase"] = getattr(module, ep_def.class_name)
            return plugin_class, ep_def.module

        except Exception as exc:  # noqa: BLE001
            logger.error("Error loading plugin %s: %s", plugin_name, exc)
            raise PluginLoadError(
                f"Failed to load plugin '{plugin_name}'",
                plugin_name,
                self.get_source_type(),
                exc,
            ) from exc

    async def _finalize_plugin_load(
        self,
        plugin_name: str,
        manifest: "PluginManifest",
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
        # Use mixin method for audit logging
        await self._finalize_plugin_load_with_audit(
            plugin_name,
            manifest,
            plugin_class,
            plugin_path,
            lazy,
            audit_details={"source": "package"},
        )
