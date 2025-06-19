"""Base architecture for secure plugin loading.

This module provides the foundation for loading plugins from various sources
with security, validation, and lifecycle management.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Type

from src.core.plugin_manifest import PluginManifest
from src.core.plugin_manifest_parser import PluginManifestParser
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PluginLoadState(Enum):
    """Plugin loading states."""

    UNLOADED = "unloaded"
    LOADING = "loading"
    LOADED = "loaded"
    FAILED = "failed"
    UNLOADING = "unloading"


class PluginSource(Enum):
    """Plugin source types."""

    LOCAL_FOLDER = "local_folder"
    PACKAGE = "package"
    REMOTE = "remote"
    BUILTIN = "builtin"


@dataclass
class SecurityContext:
    """Security context for plugin loading."""

    allowed_capabilities: Set[str] = field(default_factory=set)
    denied_capabilities: Set[str] = field(default_factory=set)
    signature_required: bool = False
    sandbox_enabled: bool = True
    max_memory_mb: int = 512
    max_cpu_percent: int = 50
    network_allowed: bool = False
    filesystem_access: List[str] = field(default_factory=list)

    def is_capability_allowed(self, capability: str) -> bool:
        """Check if a capability is allowed."""
        if capability in self.denied_capabilities:
            return False
        if self.allowed_capabilities:
            return capability in self.allowed_capabilities
        return True


@dataclass
class PluginLoadResult:
    """Result of plugin loading operation."""

    plugin_name: str
    success: bool
    plugin_class: Optional[Type[PluginBase]] = None
    manifest: Optional[PluginManifest] = None
    error: Optional[str] = None
    load_time_ms: float = 0.0
    source: PluginSource = PluginSource.LOCAL_FOLDER
    source_path: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    @property
    def is_healthy(self) -> bool:
        """Check if plugin loaded successfully without warnings."""
        return self.success and not self.warnings


@dataclass
class PluginMetadata:
    """Runtime metadata for loaded plugins."""

    name: str
    version: str
    load_time: datetime
    source: PluginSource
    source_path: Optional[str]
    state: PluginLoadState
    manifest: PluginManifest
    plugin_class: Type[PluginBase]
    instance_count: int = 0
    last_used: Optional[datetime] = None
    error_count: int = 0
    total_execution_time_ms: float = 0.0


class PluginLoadError(Exception):
    """Raised when plugin loading fails."""

    def __init__(
        self,
        message: str,
        plugin_name: str,
        source: PluginSource,
        cause: Optional[Exception] = None,
    ):
        super().__init__(message)
        self.plugin_name = plugin_name
        self.source = source
        self.cause = cause


class PluginLoader(ABC):
    """Abstract base class for plugin loaders.

    Provides secure plugin loading with validation, isolation, and lifecycle management.
    """

    def __init__(self, security_context: Optional[SecurityContext] = None):
        """Initialize plugin loader.

        Args:
            security_context: Security context for plugin validation
        """
        self.security_context = security_context or SecurityContext()
        self.manifest_parser = PluginManifestParser()
        self._load_lock = asyncio.Lock()
        self._loaded_plugins: Dict[str, PluginMetadata] = {}

    @abstractmethod
    async def discover_plugins(self) -> List[PluginManifest]:
        """Discover available plugins from the source.

        Returns:
            List of discovered plugin manifests
        """

    @abstractmethod
    async def load_plugin(
        self, plugin_name: str, lazy: bool = False
    ) -> PluginLoadResult:
        """Load a specific plugin.

        Args:
            plugin_name: Name of plugin to load
            lazy: If True, defer actual loading until first use

        Returns:
            Plugin load result
        """

    @abstractmethod
    def get_source_type(self) -> PluginSource:
        """Get the source type for this loader."""

    async def load_all_plugins(self, lazy: bool = True) -> Dict[str, PluginLoadResult]:
        """Load all discovered plugins.

        Args:
            lazy: If True, defer actual loading until first use

        Returns:
            Dictionary mapping plugin names to load results
        """
        results = {}
        manifests = await self.discover_plugins()

        for manifest in manifests:
            plugin_name = manifest.metadata.name
            try:
                result = await self.load_plugin(plugin_name, lazy=lazy)
                results[plugin_name] = result
            except Exception as e:
                logger.error(f"Failed to load plugin {plugin_name}: {e}")
                results[plugin_name] = PluginLoadResult(
                    plugin_name=plugin_name,
                    success=False,
                    error=str(e),
                    source=self.get_source_type(),
                )

        return results

    async def unload_plugin(self, plugin_name: str) -> bool:
        """Unload a plugin.

        Args:
            plugin_name: Name of plugin to unload

        Returns:
            True if successful
        """
        async with self._load_lock:
            if plugin_name in self._loaded_plugins:
                metadata = self._loaded_plugins[plugin_name]
                metadata.state = PluginLoadState.UNLOADING

                # Cleanup any resources
                if metadata.instance_count > 0:
                    logger.warning(
                        f"Unloading plugin {plugin_name} with {metadata.instance_count} active instances"
                    )

                del self._loaded_plugins[plugin_name]
                logger.info(f"Unloaded plugin {plugin_name}")
                return True

        return False

    async def reload_plugin(self, plugin_name: str) -> PluginLoadResult:
        """Reload a plugin (useful for development).

        Args:
            plugin_name: Name of plugin to reload

        Returns:
            Plugin load result
        """
        await self.unload_plugin(plugin_name)
        return await self.load_plugin(plugin_name, lazy=False)

    def validate_manifest(self, manifest: PluginManifest) -> List[str]:
        """Validate plugin manifest against security context.

        Args:
            manifest: Plugin manifest to validate

        Returns:
            List of validation errors (empty if valid)
        """
        errors = []

        # Check capabilities
        for capability in manifest.capabilities:
            if not self.security_context.is_capability_allowed(capability.name):
                errors.append(f"Capability '{capability.name}' is not allowed")

        # Signature validation
        from src.core.manifest_utils import verify_manifest_signature

        if self.security_context.signature_required and not manifest.signature:
            errors.append("Plugin signature is required but not provided")

        if manifest.signature:
            if not verify_manifest_signature(manifest):
                errors.append("Manifest signature verification failed")

        return errors

    def get_loaded_plugins(self) -> Dict[str, PluginMetadata]:
        """Get metadata for all loaded plugins."""
        return self._loaded_plugins.copy()

    def get_plugin_metadata(self, plugin_name: str) -> Optional[PluginMetadata]:
        """Get metadata for a specific plugin."""
        return self._loaded_plugins.get(plugin_name)

    def is_plugin_loaded(self, plugin_name: str) -> bool:
        """Check if a plugin is loaded."""
        metadata = self._loaded_plugins.get(plugin_name)
        return metadata is not None and metadata.state == PluginLoadState.LOADED

    async def _record_plugin_load(
        self,
        manifest: PluginManifest,
        plugin_class: Type[PluginBase],
        source_path: Optional[str] = None,
    ) -> None:
        """Record successful plugin load in metadata."""
        async with self._load_lock:
            self._loaded_plugins[manifest.metadata.name] = PluginMetadata(
                name=manifest.metadata.name,
                version=manifest.metadata.version,
                load_time=datetime.now(timezone.utc),
                source=self.get_source_type(),
                source_path=source_path,
                state=PluginLoadState.LOADED,
                manifest=manifest,
                plugin_class=plugin_class,
            )

    def _create_audit_log(
        self,
        action: str,
        plugin_name: str,
        success: bool,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Create audit log entry for plugin operations."""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "plugin_name": plugin_name,
            "source": self.get_source_type().value,
            "success": success,
            "details": details or {},
        }

        if success:
            logger.info(f"Plugin audit: {log_entry}")
        else:
            logger.warning(f"Plugin audit (failure): {log_entry}")

        # Emit OpenTelemetry span if instrumentation is available.
        try:
            from opentelemetry import trace  # type: ignore

            tracer = trace.get_tracer(__name__)
            with tracer.start_as_current_span("plugin.audit", attributes=log_entry):
                pass
        except Exception:  # noqa: BLE001
            # OpenTelemetry not installed or misconfigured – ignore.
            pass
