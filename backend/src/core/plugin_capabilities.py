"""Plugin capability definitions and validation."""

from enum import Enum
from typing import Set


class PluginCapabilityType(str, Enum):
    """Standard plugin capability types."""

    NETWORK_HTTP = "network.http"
    NETWORK_HTTPS = "network.https"
    FILESYSTEM_READ = "filesystem.read"
    FILESYSTEM_WRITE = "filesystem.write"
    PROCESS_SPAWN = "process.spawn"
    ENVIRONMENT_READ = "environment.read"
    ENVIRONMENT_WRITE = "environment.write"
    METRICS_EXPORT = "metrics.export"
    LOGGING_WRITE = "logging.write"


# Define which capabilities are dangerous
DANGEROUS_CAPABILITIES: Set[str] = {
    PluginCapabilityType.FILESYSTEM_WRITE,
    PluginCapabilityType.PROCESS_SPAWN,
    PluginCapabilityType.ENVIRONMENT_WRITE,
}


def validate_capability_name(name: str) -> bool:
    """Validate capability name format."""
    # Must be in format: category.action
    parts = name.split(".")
    return len(parts) == 2 and all(part.isalnum() for part in parts)
