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
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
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


class PackagePluginLoader(PluginLoader):
    """Loader that discovers plugins via ``importlib.metadata.entry_points``."""

    MANIFEST_FILENAME = "praxis_plugin.yaml"
    ENTRYPOINT_GROUP = "praxis.plugins"

    def __init__(self, security_context: Optional[SecurityContext] = None):
        super().__init__(security_context)

        # Cache of manifest by plugin name
        self._manifests: Dict[str, PluginManifest] = {}

    # ---------------------------------------------------------------------
    # PluginLoader abstract API
    # ---------------------------------------------------------------------

    def get_source_type(self) -> PluginSource:  # noqa: D401
        return PluginSource.PACKAGE

    async def discover_plugins(self) -> List[PluginManifest]:  # noqa: D401
        manifests: List[PluginManifest] = []

        def _find_manifest(module: ModuleType) -> Optional[Path]:
            module_path = Path(module.__file__ or "").resolve()
            for parent in [module_path.parent] + list(module_path.parents):
                manifest_path = parent / self.MANIFEST_FILENAME
                if manifest_path.exists():
                    return manifest_path
            return None

        for ep in importlib.metadata.entry_points(group=self.ENTRYPOINT_GROUP):
            plugin_name = ep.name
            if plugin_name in self._manifests:
                manifests.append(self._manifests[plugin_name])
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
                self._manifests[manifest.metadata.name] = manifest
                manifests.append(manifest)

            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "Failed to inspect plugin entry-point %s: %s", plugin_name, exc
                )

        return manifests

    async def load_plugin(
        self, plugin_name: str, lazy: bool = False
    ) -> PluginLoadResult:  # noqa: D401
        start = datetime.now(timezone.utc)

        if plugin_name not in self._manifests:
            await self.discover_plugins()

        manifest = self._manifests.get(plugin_name)
        if not manifest:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error=f"Plugin '{plugin_name}' not found among entry-points",
                source=self.get_source_type(),
            )

        # Validate
        errors = self.validate_manifest(manifest)
        if errors:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error="; ".join(errors),
                manifest=manifest,
                source=self.get_source_type(),
            )

        # Load plugin class – we take the first entrypoint specified in the manifest.
        if not manifest.entrypoints:
            return PluginLoadResult(
                plugin_name=plugin_name,
                success=False,
                error="Manifest does not declare any entrypoints",
                manifest=manifest,
                source=self.get_source_type(),
            )

        ep_def = manifest.entrypoints[0]
        try:
            module = importlib.import_module(ep_def.module)
            plugin_class: Type[PluginBase] = getattr(module, ep_def.class_name)

            # Record
            await self._record_plugin_load(manifest, plugin_class)

            load_ms = (datetime.now(timezone.utc) - start).total_seconds() * 1000

            return PluginLoadResult(
                plugin_name=plugin_name,
                success=True,
                plugin_class=plugin_class,
                manifest=manifest,
                source=self.get_source_type(),
                load_time_ms=load_ms,
            )

        except Exception as exc:  # noqa: BLE001
            logger.error("Error loading plugin %s: %s", plugin_name, exc)
            raise PluginLoadError(
                f"Failed to load plugin '{plugin_name}'",
                plugin_name,
                self.get_source_type(),
                exc,
            ) from exc
