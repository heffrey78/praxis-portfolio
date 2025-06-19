"""Plugin manifest parser for loading and validating manifest files."""

from pathlib import Path
from typing import Any, Dict

import yaml

from .plugin_manifest import PluginManifest


class PluginManifestError(Exception):
    """Raised when manifest parsing or validation fails."""


class PluginManifestParser:
    """Parses and validates plugin manifest files."""

    SUPPORTED_VERSIONS = ["praxis/v1"]

    def parse_file(self, manifest_path: Path) -> PluginManifest:
        """Parse manifest from file path."""
        try:
            with manifest_path.open("r") as f:
                content = yaml.safe_load(f)
            return self.parse_dict(content)
        except Exception as e:
            raise PluginManifestError(
                f"Failed to parse manifest from {manifest_path}: {e}"
            ) from e

    # ------------------------------------------------------------------
    # Backwards-compat helpers
    # ------------------------------------------------------------------

    # Older implementation examples (and some recently added code paths)
    # called a non-existent ``parse_yaml`` helper.  To avoid touching all
    # call-sites we expose this thin alias that simply forwards to
    # ``parse_file``.

    def parse_yaml(self, manifest_path: Path) -> PluginManifest:  # noqa: D401
        """Alias for :py:meth:`parse_file`. Added for backward-compat."""
        return self.parse_file(manifest_path)

    def parse_string(self, manifest_content: str) -> PluginManifest:
        """Parse manifest from YAML string."""
        try:
            content = yaml.safe_load(manifest_content)
            return self.parse_dict(content)
        except Exception as e:
            raise PluginManifestError(f"Failed to parse manifest: {e}") from e

    def parse_dict(self, content: Dict[str, Any]) -> PluginManifest:
        """Parse manifest from dictionary."""
        # Validate API version
        api_version = content.get("api_version", "")
        if api_version not in self.SUPPORTED_VERSIONS:
            raise PluginManifestError(
                f"Unsupported API version: {api_version}. "
                f"Supported versions: {', '.join(self.SUPPORTED_VERSIONS)}"
            )

        try:
            return PluginManifest(**content)
        except Exception as e:
            raise PluginManifestError(f"Invalid manifest structure: {e}") from e
