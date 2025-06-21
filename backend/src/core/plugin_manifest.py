"""Plugin manifest specification and models.

This module provides Pydantic models for plugin manifest validation and parsing.
"""

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class PluginCapability(BaseModel):
    """Represents a capability required by a plugin."""

    name: str = Field(..., description="Capability name (e.g., 'network.http')")
    level: str = Field("required", description="Capability level: required or optional")
    scope: Optional[str] = Field(
        None, description="Scope restriction (e.g., '/tmp' for filesystem)"
    )

    @field_validator("level")
    @classmethod
    def validate_level(cls, v: str) -> str:
        if v not in ["required", "optional"]:
            raise ValueError("Level must be 'required' or 'optional'")
        return v


class PluginCompatibility(BaseModel):
    """Compatibility requirements for the plugin."""

    praxis: str = Field(
        ..., description="Praxis version constraint (e.g., '>=1.0.0,<2.0.0')"
    )
    python: str = Field(
        ..., description="Python version constraint (e.g., '>=3.8,<4.0')"
    )

    @field_validator("praxis", "python")
    @classmethod
    def validate_version_spec(cls, v: str) -> str:
        # Basic validation for version spec format
        if not v or not any(op in v for op in [">=", "<=", ">", "<", "==", "~=", ","]):
            raise ValueError(f"Invalid version specification: {v}")
        return v


class PluginDependency(BaseModel):
    """Python package dependency."""

    name: str
    version: Optional[str] = None
    extras: Optional[List[str]] = None


class PluginEntrypoint(BaseModel):
    """Plugin class entrypoint."""

    name: str = Field(..., description="Plugin identifier")
    module: str = Field(..., description="Python module path")
    class_name: str = Field(..., description="Plugin class name")


class PluginMetadata(BaseModel):
    """Plugin metadata information."""

    name: str = Field(..., pattern="^[a-z0-9_-]+$", description="Plugin package name")
    version: str = Field(..., description="Semantic version")
    description: str = Field(..., max_length=500)
    author: str
    author_email: Optional[str] = None
    license: Optional[str] = None
    homepage: Optional[str] = None

    @field_validator("version")
    @classmethod
    def validate_version(cls, v: str) -> str:
        # Basic semantic version validation
        parts = v.split(".")
        if len(parts) != 3:
            raise ValueError("Version must be in format X.Y.Z")
        for part in parts:
            if not part.isdigit():
                raise ValueError("Version parts must be numeric")
        return v


class PluginManifest(BaseModel):
    """Complete plugin manifest specification."""

    api_version: str = Field("praxis/v1", description="Manifest API version")
    kind: str = Field("PluginManifest", description="Resource kind")
    metadata: PluginMetadata
    compatibility: PluginCompatibility
    capabilities: List[PluginCapability] = Field(default_factory=list)
    dependencies: List[PluginDependency] = Field(default_factory=list)
    entrypoints: List[PluginEntrypoint]
    signature: Optional[str] = Field(None, description="Cryptographic signature")

    model_config = {
        "json_schema_extra": {
            "example": {
                "api_version": "praxis/v1",
                "kind": "PluginManifest",
                "metadata": {
                    "name": "praxis-plugin-example",
                    "version": "1.0.0",
                    "description": "Example plugin",
                    "author": "Example Author",
                },
                "compatibility": {"praxis": ">=1.0.0,<2.0.0", "python": ">=3.8,<4.0"},
                "capabilities": [
                    {"name": "network.http", "level": "required"},
                    {"name": "filesystem.read", "level": "optional", "scope": "/tmp"},  # nosec B108 - Example data only
                ],
                "entrypoints": [
                    {
                        "name": "example_transformer",
                        "module": "example_plugin.transformers",
                        "class_name": "ExampleTransformer",
                    }
                ],
            }
        }
    }
