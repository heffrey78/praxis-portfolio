"""Sandboxed plugin executor with security enforcement.

This module provides a plugin executor that runs plugins within
a security sandbox with capability-based access control.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Type

from src.core.plugin_manifest import PluginCapability as Capability
from src.core.plugin_sandbox import (
    AuditLog,
    SandboxFactory,
)
from src.core.plugin_sandbox_context import _ORIGINAL_FUNCTIONS
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class SandboxedPluginExecutor:
    """Plugin executor with security sandbox support.

    Uses composition to wrap a PluginExecutor and add security
    sandbox enforcement with capability restrictions and resource limits.
    """

    def __init__(
        self,
        executor: Any,  # Type is Any to avoid circular import
        default_resource_limits: Optional[Dict[str, Any]] = None,
        audit_log_path: Optional[Path] = None,
    ) -> None:
        """Initialize sandboxed executor.

        Args:
            executor: The PluginExecutor instance to wrap
            default_resource_limits: Default resource limits for plugins
            audit_log_path: Optional path to write audit logs
        """
        self.executor = executor

        # Set default resource limits if not provided
        # Baseline sensible defaults
        baseline_limits = {
            "max_memory_mb": 500,
            "max_cpu_seconds": 30.0,
            "max_wall_time_seconds": 60.0,
        }

        # If caller supplied custom limits, merge while preserving the more
        # restrictive (smaller) value for each numeric limit.
        if default_resource_limits:
            merged = baseline_limits.copy()
            for key, value in default_resource_limits.items():
                # Only keep the smaller (more restrictive) limit if both are numbers
                if (
                    key in merged
                    and isinstance(value, (int, float))
                    and isinstance(merged[key], (int, float))
                ):
                    merged[key] = min(merged[key], value)
                else:
                    merged[key] = value
            self.default_resource_limits = merged
        else:
            self.default_resource_limits = baseline_limits

        self.audit_log_path = audit_log_path
        self._audit_logs: List[AuditLog] = []

        # Create sandbox factory
        self.sandbox_factory = SandboxFactory(
            default_resource_limits=self.default_resource_limits,
            audit_callback=self._handle_audit_log,
        )

    def _handle_audit_log(self, log: AuditLog) -> None:
        """Handle audit log entries."""
        self._audit_logs.append(log)

        # Log to standard logger
        level = logging.INFO if log.allowed else logging.WARNING
        logger.log(
            level,
            f"Security audit: {log.plugin_name} - {log.action} - "
            f"{'ALLOWED' if log.allowed else 'DENIED'}",
        )

        # Optionally write to file
        if self.audit_log_path:
            self._write_audit_log(log)

    def _write_audit_log(self, log: AuditLog) -> None:
        """Write audit log to file."""
        if not self.audit_log_path:
            return
        try:
            import json

            # Use the original file operations from the central storage
            original_open = _ORIGINAL_FUNCTIONS["builtins.open"]
            with original_open(str(self.audit_log_path), "a") as f:
                f.write(json.dumps(log.to_dict()) + "\n")
        except Exception as e:
            logger.error(f"Failed to write audit log: {e}")

    def _get_plugin_capabilities(
        self, plugin_name: str, plugin_class: Type[PluginBase]
    ) -> List[Capability]:
        """Get capabilities for a plugin.

        This method should be extended to load capabilities from
        plugin manifests or configuration.

        Args:
            plugin_name: Name of plugin
            plugin_class: Plugin class

        Returns:
            List of capabilities
        """
        # Attempt to locate the plugin manifest on disk.  We assume the
        # manifest file (``praxis_plugin.yaml``) lives in the same
        # directory _or_ an ancestor directory of the plugin's module
        # file.  This is compatible with the LocalFolderPluginLoader
        # convention.

        import inspect
        from pathlib import Path

        try:
            # Determine the file system location of the plugin class.
            plugin_file = Path(inspect.getfile(plugin_class)).resolve()

            # Walk up the directory tree until we hit the repository
            # root (or a safety depth limit) looking for the manifest
            # file.
            current_dir = plugin_file.parent
            for _ in range(5):  # Depth-limit to avoid infinite loop.
                manifest_path = current_dir / "praxis_plugin.yaml"
                if manifest_path.exists():
                    from src.core.plugin_manifest_parser import PluginManifestParser

                    parser = PluginManifestParser()
                    try:
                        manifest = parser.parse_yaml(manifest_path)
                        return manifest.capabilities
                    except Exception as e:  # noqa: BLE001
                        logger.warning(
                            "Failed to parse manifest for %s at %s: %s",
                            plugin_name,
                            manifest_path,
                            e,
                        )
                        break  # Stop walking upwards

                # Move one directory up
                if current_dir.parent == current_dir:
                    break  # Reached filesystem root
                current_dir = current_dir.parent

        except Exception as err:  # noqa: BLE001
            logger.debug("Capability extraction failed for %s: %s", plugin_name, err)

        # Fallback – no declared capabilities.
        return []

    async def execute_plugin_sandboxed(
        self,
        plugin_name: str,
        params: Dict[str, Any],
        artifacts_dir: Optional[str] = None,
        capabilities: Optional[List[Capability]] = None,
        resource_limits: Optional[Dict[str, Any]] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a plugin within a security sandbox.

        Args:
            plugin_name: Name of plugin to execute
            params: Plugin input parameters
            artifacts_dir: Optional artifacts directory
            capabilities: Optional list of capabilities to grant
            resource_limits: Optional resource limit overrides
            config: Optional plugin configuration

        Returns:
            Plugin execution result
        """
        # Ensure plugins are initialized
        await self.executor._ensure_plugins_initialized()

        # Get plugin class
        plugin_class = self.executor.plugins.get(plugin_name)
        if not plugin_class:
            raise ValueError(f"Plugin '{plugin_name}' not found")

        # Get capabilities if not provided
        if capabilities is None:
            capabilities = self._get_plugin_capabilities(plugin_name, plugin_class)

        # Create sandbox
        sandbox = self.sandbox_factory.create_sandbox(
            plugin_name=plugin_name,
            capabilities=capabilities,
            resource_limits=resource_limits,
        )

        # Default artifacts dir if not provided
        if artifacts_dir is None:
            import tempfile

            artifacts_dir = tempfile.mkdtemp(prefix="plugin_sandbox_")

        # We need to handle artifact saving specially for sandboxed execution
        # The plugin may not have filesystem.write capability, but we still need
        # to save the outputs.json artifact

        # First, we'll run the plugin with a modified execute method
        plugin_class = self.executor.plugins[plugin_name]

        # Process parameters
        processed_params = await self.executor._process_parameters(plugin_class, params)

        # Create context
        context = await self.executor._create_context(processed_params, artifacts_dir)

        # Execute plugin within sandbox
        async with sandbox.enforce_async():
            # Initialize plugin instance
            plugin = plugin_class(
                artifact_manager=context.artifact_manager,
                config=config,
            )

            # Execute plugin
            plugin_output_model = await plugin.run(context)

        # Process outputs outside sandbox
        result = {}
        if hasattr(plugin_output_model, "model_dump"):
            result = plugin_output_model.model_dump(mode="json")

        # Save outputs artifact outside sandbox context
        await context.save_artifact("outputs.json", json.dumps(result, indent=2))

        # Add audit summary to result
        result["sandbox_audit"] = {
            "capabilities_used": list(sandbox.capabilities),
            "violations": len(
                [log for log in sandbox.get_audit_logs() if not log.allowed]
            ),
            "total_operations": len(sandbox.get_audit_logs()),
        }

        return result

    def get_audit_logs(self) -> List[AuditLog]:
        """Get all audit logs from this session."""
        return self._audit_logs.copy()

    def clear_audit_logs(self) -> None:
        """Clear audit logs."""
        self._audit_logs.clear()


def create_sandboxed_executor(
    config_path: Optional[Path] = None,
) -> SandboxedPluginExecutor:
    """Create a sandboxed plugin executor with configuration.

    Args:
        config_path: Optional path to security configuration

    Returns:
        Configured sandboxed executor
    """
    # Import PluginExecutor here to avoid circular import
    from src.core.plugin_executor import PluginExecutor

    # Load configuration if provided
    config = {}
    if config_path and config_path.exists():
        import yaml

        with config_path.open("r") as f:
            config = yaml.safe_load(f)

    # Extract settings
    resource_limits = config.get("resource_limits", {})
    audit_log_path = config.get("audit_log_path")
    if audit_log_path:
        audit_log_path = Path(audit_log_path)

    # Create base executor with sandbox disabled to avoid recursion
    base_executor = PluginExecutor(use_plugin_manager=True, enable_sandbox=False)

    executor_wrapper = SandboxedPluginExecutor(
        executor=base_executor,
        default_resource_limits=None,  # start with baseline
        audit_log_path=audit_log_path,
    )

    # Apply resource limits from config verbatim (override baseline)
    if resource_limits:
        executor_wrapper.default_resource_limits.update(resource_limits)

    return executor_wrapper
