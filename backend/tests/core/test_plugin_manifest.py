"""Tests for plugin manifest models and parsing."""

import pytest
from pydantic import ValidationError

from src.core.plugin_capabilities import (
    DANGEROUS_CAPABILITIES,
    validate_capability_name,
)
from src.core.plugin_manifest import (
    PluginCapability,
    PluginCompatibility,
    PluginDependency,
    PluginEntrypoint,
    PluginManifest,
    PluginMetadata,
)
from src.core.plugin_manifest_parser import PluginManifestError, PluginManifestParser


class TestPluginManifest:
    """Test plugin manifest models and parsing."""

    def test_valid_manifest_creation(self):
        """Test creating a valid manifest."""
        manifest = PluginManifest(
            metadata=PluginMetadata(
                name="test-plugin",
                version="1.0.0",
                description="Test plugin",
                author="Test Author",
            ),
            compatibility=PluginCompatibility(praxis=">=1.0.0", python=">=3.8"),
            entrypoints=[
                PluginEntrypoint(
                    name="test", module="test.module", class_name="TestPlugin"
                )
            ],
        )
        assert manifest.metadata.name == "test-plugin"
        assert manifest.api_version == "praxis/v1"

    def test_invalid_plugin_name(self):
        """Test that invalid plugin names are rejected."""
        with pytest.raises(ValidationError, match=r"String should match pattern"):
            PluginMetadata(
                name="Test Plugin",  # Spaces not allowed
                version="1.0.0",
                description="Test",
                author="Author",
            )

    def test_valid_plugin_names(self):
        """Test various valid plugin name formats."""
        valid_names = [
            "my-plugin",
            "plugin123",
            "test-plugin-v2",
            "a",
            "my-awesome-plugin",
        ]

        for name in valid_names:
            metadata = PluginMetadata(
                name=name, version="1.0.0", description="Test", author="Author"
            )
            assert metadata.name == name

    def test_invalid_version_format(self):
        """Test that invalid version formats are rejected."""
        with pytest.raises(ValidationError, match=r"Version must be in format X\.Y\.Z"):
            PluginMetadata(
                name="test-plugin",
                version="1.0",  # Missing patch version
                description="Test",
                author="Author",
            )

        with pytest.raises(ValidationError, match=r"Version must be in format X\.Y\.Z"):
            PluginMetadata(
                name="test-plugin",
                version="1.0.0.0",  # Too many parts
                description="Test",
                author="Author",
            )

        with pytest.raises(ValidationError, match=r"Version parts must be numeric"):
            PluginMetadata(
                name="test-plugin",
                version="1.0.alpha",  # Non-numeric part
                description="Test",
                author="Author",
            )

    def test_capability_validation(self):
        """Test capability validation."""
        cap = PluginCapability(name="network.http", level="required")
        assert cap.level == "required"

        with pytest.raises(
            ValidationError, match=r"Level must be 'required' or 'optional'"
        ):
            PluginCapability(name="network.http", level="invalid")

    def test_capability_with_scope(self):
        """Test capability with scope restriction."""
        cap = PluginCapability(name="filesystem.read", level="optional", scope="/tmp")
        assert cap.scope == "/tmp"

    def test_compatibility_validation(self):
        """Test compatibility version spec validation."""
        # Valid specs
        compat = PluginCompatibility(praxis=">=1.0.0,<2.0.0", python=">=3.8,<4.0")
        assert ">=1.0.0" in compat.praxis

        # Invalid specs
        with pytest.raises(ValidationError, match="Invalid version specification"):
            PluginCompatibility(
                praxis="1.0.0",  # No operator
                python=">=3.8",
            )

    def test_dependency_model(self):
        """Test plugin dependency model."""
        dep = PluginDependency(
            name="requests", version=">=2.28.0", extras=["security", "socks"]
        )
        assert dep.name == "requests"
        assert dep.extras == ["security", "socks"]

    def test_manifest_with_all_fields(self):
        """Test manifest with all optional fields populated."""
        manifest = PluginManifest(
            metadata=PluginMetadata(
                name="full-plugin",
                version="2.1.3",
                description="A fully configured plugin",
                author="Test Author",
                author_email="test@example.com",
                license="MIT",
                homepage="https://example.com",
            ),
            compatibility=PluginCompatibility(
                praxis=">=1.5.0,<3.0.0", python=">=3.9,<3.12"
            ),
            capabilities=[
                PluginCapability(name="network.http", level="required"),
                PluginCapability(
                    name="filesystem.read", level="optional", scope="/data"
                ),
            ],
            dependencies=[
                PluginDependency(name="requests", version=">=2.28.0"),
                PluginDependency(name="pandas", version="~=2.0.0"),
            ],
            entrypoints=[
                PluginEntrypoint(
                    name="main", module="full_plugin.main", class_name="FullPlugin"
                ),
                PluginEntrypoint(
                    name="helper",
                    module="full_plugin.helper",
                    class_name="HelperPlugin",
                ),
            ],
            signature="abc123def456",
        )

        assert len(manifest.capabilities) == 2
        assert len(manifest.dependencies) == 2
        assert len(manifest.entrypoints) == 2
        assert manifest.signature == "abc123def456"


class TestPluginManifestParser:
    """Test manifest parser functionality."""

    def test_parse_valid_yaml(self):
        """Test parsing valid YAML manifest."""
        yaml_content = """
        api_version: praxis/v1
        kind: PluginManifest
        metadata:
          name: example-plugin
          version: 1.0.0
          description: Example plugin
          author: Example Author
        compatibility:
          praxis: ">=1.0.0,<2.0.0"
          python: ">=3.8"
        entrypoints:
          - name: example
            module: example.plugin
            class_name: ExamplePlugin
        """

        parser = PluginManifestParser()
        manifest = parser.parse_string(yaml_content)
        assert manifest.metadata.name == "example-plugin"
        assert manifest.metadata.version == "1.0.0"
        assert len(manifest.entrypoints) == 1

    def test_parse_invalid_version(self):
        """Test parsing manifest with unsupported version."""
        yaml_content = """
        api_version: praxis/v2
        kind: PluginManifest
        """

        parser = PluginManifestParser()
        with pytest.raises(PluginManifestError, match="Unsupported API version"):
            parser.parse_string(yaml_content)

    def test_parse_invalid_structure(self):
        """Test parsing manifest with invalid structure."""
        yaml_content = """
        api_version: praxis/v1
        kind: PluginManifest
        metadata:
          name: 123  # Invalid - should be string matching pattern
        """

        parser = PluginManifestParser()
        with pytest.raises(PluginManifestError, match="Invalid manifest structure"):
            parser.parse_string(yaml_content)

    def test_parse_file(self, tmp_path):
        """Test parsing manifest from file."""
        manifest_content = """
        api_version: praxis/v1
        kind: PluginManifest
        metadata:
          name: file-plugin
          version: 1.0.0
          description: Plugin from file
          author: Test
        compatibility:
          praxis: ">=1.0.0"
          python: ">=3.8"
        entrypoints:
          - name: test
            module: test.plugin
            class_name: TestPlugin
        """

        manifest_file = tmp_path / "praxis_plugin.yaml"
        manifest_file.write_text(manifest_content)

        parser = PluginManifestParser()
        manifest = parser.parse_file(manifest_file)
        assert manifest.metadata.name == "file-plugin"

    def test_parse_file_not_found(self, tmp_path):
        """Test parsing non-existent file."""
        parser = PluginManifestParser()
        with pytest.raises(PluginManifestError, match="Failed to parse manifest"):
            parser.parse_file(tmp_path / "nonexistent.yaml")

    def test_parse_complex_manifest(self):
        """Test parsing complex manifest with all features."""
        yaml_content = """
        api_version: praxis/v1
        kind: PluginManifest
        metadata:
          name: complex-plugin
          version: 2.5.1
          description: A complex plugin with all features
          author: Complex Author
          author_email: complex@example.com
          license: Apache-2.0
          homepage: https://github.com/example/complex-plugin
        compatibility:
          praxis: ">=1.2.0,<2.0.0"
          python: ">=3.9,<3.12"
        capabilities:
          - name: network.http
            level: required
          - name: network.https
            level: required
          - name: filesystem.read
            level: optional
            scope: /data
          - name: filesystem.write
            level: optional
            scope: /tmp
        dependencies:
          - name: requests
            version: ">=2.28.0,<3.0.0"
          - name: pydantic
            version: "~=2.0.0"
          - name: numpy
            version: ">=1.24.0"
            extras: ["dev", "test"]
        entrypoints:
          - name: main_transformer
            module: complex_plugin.transformers.main
            class_name: MainTransformer
          - name: helper_source
            module: complex_plugin.sources.helper
            class_name: HelperSource
        signature: "SHA256:abcdef1234567890"
        """

        parser = PluginManifestParser()
        manifest = parser.parse_string(yaml_content)

        assert manifest.metadata.name == "complex-plugin"
        assert len(manifest.capabilities) == 4
        assert len(manifest.dependencies) == 3
        assert len(manifest.entrypoints) == 2
        assert manifest.dependencies[2].extras == ["dev", "test"]
        assert manifest.signature == "SHA256:abcdef1234567890"


class TestPluginCapabilities:
    """Test plugin capability definitions and validation."""

    def test_validate_capability_name(self):
        """Test capability name validation."""
        # Valid names
        assert validate_capability_name("network.http") is True
        assert validate_capability_name("filesystem.read") is True
        assert validate_capability_name("process.spawn") is True
        assert validate_capability_name("a.b") is True
        assert validate_capability_name("test123.action456") is True

        # Invalid names
        assert validate_capability_name("network") is False  # Missing action
        assert validate_capability_name("network.http.extra") is False  # Too many parts
        assert (
            validate_capability_name("network.http-test") is False
        )  # Invalid character
        assert validate_capability_name("network.") is False  # Empty action
        assert validate_capability_name(".http") is False  # Empty category
        assert validate_capability_name("") is False  # Empty string

    def test_dangerous_capabilities(self):
        """Test dangerous capability identification."""
        assert "filesystem.write" in DANGEROUS_CAPABILITIES
        assert "process.spawn" in DANGEROUS_CAPABILITIES
        assert "environment.write" in DANGEROUS_CAPABILITIES

        # Non-dangerous capabilities
        assert "filesystem.read" not in DANGEROUS_CAPABILITIES
        assert "network.http" not in DANGEROUS_CAPABILITIES
        assert "logging.write" not in DANGEROUS_CAPABILITIES
