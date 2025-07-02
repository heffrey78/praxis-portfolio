"""Plugin developer CLI commands for creating, testing, and managing plugins."""

import asyncio
import json
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import questionary
import typer
import yaml
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, Prompt
from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from src.cli.utils import add_debug_option
from src.core.logging import setup_logging
from src.core.plugin_executor import PluginExecutor
from src.core.plugin_manifest_parser import PluginManifestError, PluginManifestParser

app = typer.Typer(
    help="Plugin developer tools for creating and testing plugins", no_args_is_help=True
)
console = Console()

add_debug_option(app)


class PluginReloadHandler(FileSystemEventHandler):
    """Handles file system events for plugin hot-reload."""

    def __init__(self, plugin_path: Path, reload_callback: Any) -> None:
        self.plugin_path = plugin_path
        self.reload_callback = reload_callback
        self.last_reload = 0.0
        self.reload_delay = 1.0  # Debounce reloads (float)

    def on_modified(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return

        # Check if the modified file is a Python file in our plugin
        src_path = (
            event.src_path.decode()
            if isinstance(event.src_path, bytes)
            else event.src_path
        )
        event_path = Path(src_path)
        if event_path.suffix == ".py" and self.plugin_path in event_path.parents:
            current_time = time.time()
            if current_time - self.last_reload > self.reload_delay:
                self.last_reload = current_time
                console.print(
                    f"[yellow]Detected change in {event_path.name}, reloading...[/yellow]"
                )
                self.reload_callback()


# The *plugin_type* argument is currently unused but kept for future
# template variations.  We prefix it with an underscore to silence the
# unused-arg linter.


def create_plugin_structure(
    plugin_path: Path, plugin_name: str, _plugin_type: str
) -> None:
    """Create the basic plugin directory structure."""
    # Create directories
    plugin_path.mkdir(parents=True, exist_ok=True)

    # Create __init__.py
    init_content = f'"""Plugin package for {plugin_name}."""\n\nfrom .plugin import {plugin_name.title().replace("-", "")}Plugin\n\n__all__ = ["{plugin_name.title().replace("-", "")}Plugin"]'
    (plugin_path / "__init__.py").write_text(init_content)


def create_types_file(plugin_path: Path, plugin_name: str) -> None:
    """Create types.py with internal dataclasses."""
    content = f'''"""Internal type definitions for {plugin_name} plugin."""

from dataclasses import dataclass
from typing import Dict, Any, Optional


@dataclass
class {plugin_name.title().replace("-", "")}Result:
    """Internal result type for {plugin_name} plugin."""

    processed_data: Any
    metadata: Dict[str, Any]
    success: bool = True
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {{
            "processed_data": self.processed_data,
            "metadata": self.metadata,
            "success": self.success,
            "error_message": self.error_message
        }}
'''
    (plugin_path / "types.py").write_text(content)


def create_models_file(plugin_path: Path, plugin_name: str, _plugin_type: str) -> None:
    """Create models.py with Pydantic models."""
    content = f'''"""Pydantic models for {plugin_name} plugin interface."""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field


class {plugin_name.title().replace("-", "")}Input(BaseModel):
    """Input interface for {plugin_name} plugin."""

    # Example input field - customize based on your plugin's needs
    data: Any = Field(..., description="Input data to process")
    options: Dict[str, Any] = Field(default_factory=dict, description="Processing options")


class {plugin_name.title().replace("-", "")}Config(BaseModel):
    """Configuration for {plugin_name} plugin."""

    # Example configuration fields
    mode: str = Field("default", description="Processing mode")
    verbose: bool = Field(False, description="Enable verbose logging")
    timeout: float = Field(30.0, description="Operation timeout in seconds")


class {plugin_name.title().replace("-", "")}Output(BaseModel):
    """Output interface for {plugin_name} plugin."""

    # Example output fields - customize based on what your plugin produces
    result: Any = Field(..., description="Processed result")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Processing metadata")
    success: bool = Field(True, description="Whether processing was successful")
    error_message: Optional[str] = Field(None, description="Error message if processing failed")
'''
    (plugin_path / "models.py").write_text(content)


def create_plugin_file(plugin_path: Path, plugin_name: str, plugin_type: str) -> None:
    """Create the main plugin.py file."""
    class_name = plugin_name.title().replace("-", "")

    content = f'''"""{plugin_name.title()} plugin implementation."""

import logging
from typing import Any

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase
from src.core.plugin_types import PluginType

from .models import {class_name}Input, {class_name}Output, {class_name}Config
from .types import {class_name}Result

logger = logging.getLogger(__name__)


class {class_name}Plugin(PluginBase):
    """{plugin_name.title()} plugin for Praxis pipelines.

    This plugin demonstrates the basic structure for a {plugin_type} plugin.
    Customize the implementation based on your specific needs.
    """

    # Modern declarative interface
    InputModel = {class_name}Input
    OutputModel = {class_name}Output
    ConfigModel = {class_name}Config

    # Plugin metadata
    plugin_type = PluginType.DEFAULT  # All plugins use DEFAULT type
    NAME = "{plugin_name}"
    VERSION = "0.1.0"
    DESCRIPTION = "A {plugin_type} plugin that processes data"

    async def run(self, context: PipelineContext) -> Any:
        """Execute the plugin's main functionality.

        Args:
            context: Pipeline context containing input/output data

        Returns:
            Plugin output as {class_name}Output instance
        """
        logger.info(f"Running {{self.NAME}} plugin")

        # Get input data from context
        input_data = context.get("data")
        options = context.get("options", {{}})

        # Get configuration
        mode = self.get_config("mode", "default")
        verbose = self.get_config("verbose", False)

        if verbose:
            logger.info(f"Processing with mode: {{mode}}")
            logger.info(f"Input data type: {{type(input_data).__name__}}")

        try:
            # TODO: Implement your plugin logic here
            # This is where you would process the input data

            # Example processing
            result = {class_name}Result(
                processed_data=input_data,  # Replace with actual processing
                metadata={{
                    "mode": mode,
                    "timestamp": context.get("timestamp", ""),
                    "plugin_version": self.VERSION
                }}
            )

            # Create output
            output = {class_name}Output(
                result=result.processed_data,
                metadata=result.metadata,
                success=result.success,
                error_message=result.error_message
            )

            # Set output in context for downstream steps
            context["result"] = result.processed_data
            context["{plugin_name}_output"] = output.model_dump()

            # Save result as artifact if needed
            if self.artifact_manager:
                await context.save_artifact(
                    "{plugin_name}_result.json",
                    output.model_dump_json(indent=2)
                )

            logger.info(f"{{self.NAME}} plugin completed successfully")
            return output

        except Exception as e:
            logger.error(f"Error in {{self.NAME}} plugin: {{e}}")

            # Return error output
            output = {class_name}Output(
                result=None,
                metadata={{"error": str(e)}},
                success=False,
                error_message=str(e)
            )

            context["error"] = str(e)
            return output
'''
    (plugin_path / "plugin.py").write_text(content)


def create_test_file(plugin_path: Path, plugin_name: str) -> None:
    """Create a test file for the plugin."""
    # Note: The assert statements below are in test file templates, where they are appropriate
    # nosec B101 - assert statements are expected in test files
    test_dir = (
        plugin_path.parent.parent.parent
        / "tests"
        / "plugins"
        / plugin_path.parent.name
        / plugin_name
    )
    test_dir.mkdir(parents=True, exist_ok=True)

    class_name = plugin_name.title().replace("-", "")

    content = f'''"""Tests for {plugin_name} plugin."""

import pytest
from unittest.mock import Mock, AsyncMock
from pathlib import Path

from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from src.plugins.{plugin_path.parent.name}.{plugin_name}.plugin import {class_name}Plugin
from src.plugins.{plugin_path.parent.name}.{plugin_name}.models import (
    {class_name}Input,
    {class_name}Output,
    {class_name}Config
)


@pytest.fixture
def mock_artifact_manager():
    """Create a mock artifact manager."""
    return Mock(spec=ArtifactManager)


@pytest.fixture
def plugin_config():
    """Create test plugin configuration."""
    return {{
        "mode": "test",
        "verbose": True,
        "timeout": 10.0
    }}


@pytest.fixture
def plugin(mock_artifact_manager, plugin_config):
    """Create plugin instance for testing."""
    return {class_name}Plugin(
        artifact_manager=mock_artifact_manager,
        config=plugin_config
    )


@pytest.fixture
def pipeline_context():
    """Create a test pipeline context."""
    context = PipelineContext(
        task_id="test-task-123",
        step_id="test-step",
        artifacts_dir=Path("/tmp/test-artifacts")
    )

    # Add test data
    context["data"] = {{"test": "data"}}
    context["options"] = {{"process": True}}
    context["timestamp"] = "2024-01-01T00:00:00Z"

    # Mock save_artifact method
    context.save_artifact = AsyncMock()

    return context


class Test{class_name}Plugin:
    """Test cases for {class_name}Plugin."""

    def test_plugin_metadata(self, plugin):
        """Test plugin has correct metadata."""
        assert plugin.NAME == "{plugin_name}"
        assert plugin.VERSION == "0.1.0"
        assert plugin.InputModel == {class_name}Input
        assert plugin.OutputModel == {class_name}Output
        assert plugin.ConfigModel == {class_name}Config

    def test_config_loading(self, plugin):
        """Test plugin configuration is loaded correctly."""
        assert plugin.get_config("mode") == "test"
        assert plugin.get_config("verbose") is True
        assert plugin.get_config("timeout") == 10.0
        assert plugin.get_config("nonexistent", "default") == "default"

    @pytest.mark.asyncio
    async def test_successful_run(self, plugin, pipeline_context):
        """Test successful plugin execution."""
        # Run plugin
        output = await plugin.run(pipeline_context)

        # Verify output
        assert isinstance(output, {class_name}Output)
        assert output.success is True
        assert output.error_message is None
        assert output.metadata["mode"] == "test"
        assert output.metadata["plugin_version"] == "0.1.0"

        # Verify context updates
        assert "result" in pipeline_context
        assert "{plugin_name}_output" in pipeline_context

        # Verify artifact was saved
        pipeline_context.save_artifact.assert_called_once()

    @pytest.mark.asyncio
    async def test_error_handling(self, plugin, pipeline_context):
        """Test plugin error handling."""
        # Inject an error condition
        pipeline_context["data"] = None  # This might cause an error

        # Run plugin - it should handle the error gracefully
        output = await plugin.run(pipeline_context)

        # Verify error output
        assert isinstance(output, {class_name}Output)
        # Note: Current implementation doesn't fail on None data
        # Update test based on actual error conditions

    def test_input_model_validation(self):
        """Test input model validation."""
        # Valid input
        valid_input = {class_name}Input(
            data={{"key": "value"}},
            options={{"opt1": True}}
        )
        assert valid_input.data == {{"key": "value"}}

        # Test required fields
        with pytest.raises(ValueError):
            {class_name}Input()  # Missing required 'data' field

    def test_output_model_validation(self):
        """Test output model validation."""
        # Valid output
        output = {class_name}Output(
            result={{"processed": True}},
            metadata={{"key": "value"}},
            success=True
        )
        assert output.success is True
        assert output.error_message is None

        # Test with error
        error_output = {class_name}Output(
            result=None,
            metadata={{}},
            success=False,
            error_message="Test error"
        )
        assert error_output.success is False
        assert error_output.error_message == "Test error"


# Add more test cases as needed for your specific plugin functionality
'''

    (test_dir / f"test_{plugin_name}.py").write_text(content)
    console.print(
        f"[green]Created test file:[/green] {test_dir / f'test_{plugin_name}.py'}"
    )


def create_manifest_file(
    plugin_path: Path, plugin_name: str, metadata: Dict[str, str]
) -> None:
    """Create praxis_plugin.yaml manifest file."""
    class_name = plugin_name.title().replace("-", "")

    manifest = {
        "api_version": "praxis/v1",
        "kind": "PluginManifest",
        "metadata": {
            "name": plugin_name,
            "version": "0.1.0",
            "description": metadata.get(
                "description", f"A Praxis plugin for {plugin_name}"
            ),
            "author": metadata.get("author", "Your Name"),
            "author_email": metadata.get("email", "your.email@example.com"),
            "license": metadata.get("license", "MIT"),
        },
        "compatibility": {"praxis": ">=1.0.0,<2.0.0", "python": ">=3.8,<4.0"},
        "capabilities": [],
        "dependencies": [],
        "entrypoints": [
            {
                "name": plugin_name.replace("-", "_"),
                "module": f"src.plugins.{plugin_path.parent.name}.{plugin_name}.plugin",
                "class_name": f"{class_name}Plugin",
            }
        ],
    }

    yaml_content = yaml.dump(manifest, default_flow_style=False, sort_keys=False)
    (plugin_path / "praxis_plugin.yaml").write_text(yaml_content)


def create_readme_file(
    plugin_path: Path, plugin_name: str, metadata: Dict[str, str]
) -> None:
    """Create README.md for the plugin."""
    content = f"""# {plugin_name.title()} Plugin

{metadata.get('description', f'A Praxis plugin for {plugin_name}')}

## Overview

This plugin provides [describe what your plugin does].

## Installation

This plugin is automatically discovered when placed in the Praxis plugins directory.

## Usage

### In a Pipeline

```yaml
steps:
  - name: {plugin_name.replace('-', '_')}_step
    plugin: {plugin_name.replace('-', '_')}
    config:
      mode: default
      verbose: true
    connections:
      - from: previous_step.output
        to: data
```

### CLI Testing

```bash
# Run the plugin with sample data
praxis plugin run {plugin_name.replace('-', '_')} --param data=@input.json

# Run with custom configuration
praxis plugin run {plugin_name.replace('-', '_')} --param data=@input.json --config '{{"mode": "advanced"}}'
```

## Configuration

The plugin accepts the following configuration options:

- `mode` (str): Processing mode (default: "default")
- `verbose` (bool): Enable verbose logging (default: false)
- `timeout` (float): Operation timeout in seconds (default: 30.0)

## Input/Output

### Input
- `data` (Any): Input data to process
- `options` (Dict[str, Any]): Processing options

### Output
- `result` (Any): Processed result
- `metadata` (Dict[str, Any]): Processing metadata
- `success` (bool): Whether processing was successful
- `error_message` (Optional[str]): Error message if processing failed

## Development

### Running Tests

```bash
pdm run pytest tests/plugins/{plugin_path.parent.name}/{plugin_name}/
```

### Hot Reload Development

```bash
praxis plugin dev {plugin_name.replace('-', '_')}
```

## License

{metadata.get('license', 'MIT')}
"""
    (plugin_path / "README.md").write_text(content)


@app.command("create")
def create_plugin(
    name: Optional[str] = typer.Option(
        None, "--name", "-n", help="Plugin name (kebab-case)"
    ),
    plugin_type: Optional[str] = typer.Option(
        None, "--type", "-t", help="Plugin type: source, transform, sink"
    ),
    path: Optional[Path] = typer.Option(
        None, "--path", "-p", help="Parent directory for the plugin"
    ),
    interactive: bool = typer.Option(
        True, "--interactive/--no-interactive", "-i/-I", help="Interactive mode"
    ),
) -> None:
    """Create a new plugin with scaffolding and templates.

    Example:
        praxis plugin-dev create --name my-awesome-plugin --type transform
        praxis plugin-dev create -i  # Interactive mode
    """
    # Setup logging
    setup_logging(False)

    # Collect plugin information
    if interactive or not all([name, plugin_type]):
        console.print("[bold cyan]Plugin Creation Wizard[/bold cyan]\n")

        if not name:
            while True:
                name = Prompt.ask("Plugin name (kebab-case)", default="")
                if name and re.match("^[a-z0-9-]+$", name):
                    break
                console.print(
                    "[red]Invalid name. Use only lowercase letters, numbers and hyphens.[/red]"
                )

        if not plugin_type:
            plugin_type = questionary.select(
                "Plugin type:", choices=["source", "transform", "sink", "core"]
            ).ask()

        # Collect additional metadata
        description = Prompt.ask(
            "Brief description", default=f"A {plugin_type} plugin for Praxis"
        )
        author = Prompt.ask("Author name", default="Your Name")
        email = Prompt.ask("Author email", default="your.email@example.com")
        license_type = questionary.select(
            "License:",
            choices=["MIT", "Apache-2.0", "GPL-3.0", "BSD-3-Clause", "Other"],
        ).ask()

        if license_type == "Other":
            license_type = Prompt.ask("License name")

        metadata = {
            "description": description,
            "author": author,
            "email": email,
            "license": license_type,
        }
    else:
        metadata = {}

    # Ensure required variables are not None
    if name is None:
        raise ValueError("Plugin name is required")
    if plugin_type is None:
        raise ValueError("Plugin type is required")

    # Determine plugin path
    if not path:
        path = Path("src/plugins") / plugin_type

    plugin_path = path / name

    # Check if plugin already exists
    if plugin_path.exists():
        if not Confirm.ask(
            f"[yellow]Plugin directory {plugin_path} already exists. Overwrite?[/yellow]",
            default=False,
        ):
            console.print("[red]Plugin creation cancelled.[/red]")
            raise typer.Exit(1)
        shutil.rmtree(plugin_path)

    # Create plugin structure
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task("Creating plugin structure...", total=6)

        # Create directory structure
        create_plugin_structure(plugin_path, name, plugin_type)
        progress.advance(task)

        # Create types.py
        create_types_file(plugin_path, name)
        progress.advance(task)

        # Create models.py
        create_models_file(plugin_path, name, plugin_type)
        progress.advance(task)

        # Create plugin.py
        create_plugin_file(plugin_path, name, plugin_type)
        progress.advance(task)

        # Create manifest
        create_manifest_file(plugin_path, name, metadata)
        progress.advance(task)

        # Create README
        create_readme_file(plugin_path, name, metadata)
        progress.advance(task)

        # Create test file
        create_test_file(plugin_path, name)

    console.print(f"\n[green]✓ Plugin '{name}' created successfully![/green]")
    console.print(f"[dim]Location: {plugin_path}[/dim]")

    # Show next steps
    console.print("\n[bold]Next steps:[/bold]")
    console.print(
        f"1. Implement your plugin logic in [cyan]{plugin_path}/plugin.py[/cyan]"
    )
    console.print(f"2. Update the models in [cyan]{plugin_path}/models.py[/cyan]")
    console.print(
        f"3. Run tests: [yellow]pdm run pytest tests/plugins/{plugin_type}/{name}/[/yellow]"
    )
    console.print(
        f"4. Test your plugin: [yellow]praxis plugin run {name.replace('-', '_')}[/yellow]"
    )
    console.print(
        f"5. Start development mode: [yellow]praxis plugin-dev dev {name.replace('-', '_')}[/yellow]"
    )


@app.command("validate")
def validate_plugin(
    path: Path = typer.Argument(..., help="Path to plugin directory or manifest file"),
    strict: bool = typer.Option(
        False, "--strict", "-s", help="Enable strict validation"
    ),
) -> None:
    """Validate a plugin's manifest and structure.

    Example:
        praxis plugin-dev validate ./src/plugins/transform/my-plugin
        praxis plugin-dev validate ./src/plugins/transform/my-plugin/praxis_plugin.yaml --strict
    """
    # Setup logging
    setup_logging(False)

    # Determine manifest path
    if path.is_file() and path.name == "praxis_plugin.yaml":
        manifest_path = path
        plugin_path = path.parent
    elif path.is_dir():
        plugin_path = path
        manifest_path = path / "praxis_plugin.yaml"
    else:
        console.print(f"[red]Error: Invalid path {path}[/red]")
        raise typer.Exit(1)

    # Check manifest exists
    if not manifest_path.exists():
        console.print(f"[red]Error: Manifest file not found at {manifest_path}[/red]")
        raise typer.Exit(1)

    console.print(f"[cyan]Validating plugin at {plugin_path}...[/cyan]\n")

    errors = []
    warnings = []

    try:
        # Parse manifest
        parser = PluginManifestParser()
        manifest = parser.parse_file(manifest_path)
        console.print("[green]✓[/green] Manifest syntax is valid")

        # Validate manifest content
        console.print(
            f"[green]✓[/green] Plugin: {manifest.metadata.name} v{manifest.metadata.version}"
        )
        console.print(
            f"[green]✓[/green] Compatibility: Praxis {manifest.compatibility.praxis}, Python {manifest.compatibility.python}"
        )

        # Check entrypoints
        for entrypoint in manifest.entrypoints:
            module_path = entrypoint.module.replace(".", "/") + ".py"

            # Try different possible locations
            possible_paths = [
                plugin_path / "plugin.py",
                Path(module_path),
                Path("src") / module_path.removeprefix("src/"),
            ]

            found = False
            for possible_path in possible_paths:
                if possible_path.exists():
                    found = True
                    console.print(
                        f"[green]✓[/green] Entrypoint found: {entrypoint.name}"
                    )
                    break

            if not found:
                errors.append(f"Entrypoint module not found: {entrypoint.module}")

        # Check required files
        required_files = ["__init__.py", "plugin.py", "models.py"]
        for file in required_files:
            if (plugin_path / file).exists():
                console.print(f"[green]✓[/green] Required file: {file}")
            else:
                errors.append(f"Missing required file: {file}")

        # Check optional files
        optional_files = ["types.py", "README.md", "requirements.txt"]
        for file in optional_files:
            if (plugin_path / file).exists():
                console.print(f"[green]✓[/green] Optional file: {file}")
            else:
                warnings.append(f"Missing optional file: {file}")

        # Validate capabilities
        if manifest.capabilities:
            from src.core.plugin_capabilities import (
                DANGEROUS_CAPABILITIES,
                validate_capability_name,
            )

            for capability in manifest.capabilities:
                if validate_capability_name(capability.name):
                    status = (
                        "[yellow]⚠[/yellow]"
                        if capability.name in DANGEROUS_CAPABILITIES
                        else "[green]✓[/green]"
                    )
                    console.print(
                        f"{status} Capability: {capability.name} ({capability.level})"
                    )
                    if capability.name in DANGEROUS_CAPABILITIES:
                        warnings.append(
                            f"Plugin requires dangerous capability: {capability.name}"
                        )
                else:
                    errors.append(f"Invalid capability name format: {capability.name}")

        # In strict mode, run additional checks
        if strict:
            console.print("\n[cyan]Running strict validation...[/cyan]")

            # Try to import the plugin
            try:
                # Add plugin path to Python path temporarily
                sys.path.insert(0, str(plugin_path.parent.parent.parent))

                # Import plugin module
                import importlib

                module_name = manifest.entrypoints[0].module
                module = importlib.import_module(module_name)

                # Check for plugin class
                class_name = manifest.entrypoints[0].class_name
                if hasattr(module, class_name):
                    console.print(
                        f"[green]✓[/green] Plugin class {class_name} found and importable"
                    )
                else:
                    errors.append(f"Plugin class {class_name} not found in module")

            except Exception as e:
                errors.append(f"Failed to import plugin: {e}")
            finally:
                sys.path.pop(0)

    except PluginManifestError as e:
        errors.append(f"Manifest parsing error: {e}")
    except Exception as e:
        errors.append(f"Unexpected error: {e}")

    # Display results
    console.print("\n[bold]Validation Summary:[/bold]")

    if warnings:
        console.print(f"\n[yellow]Warnings ({len(warnings)}):[/yellow]")
        for warning in warnings:
            console.print(f"  [yellow]⚠[/yellow] {warning}")

    if errors:
        console.print(f"\n[red]Errors ({len(errors)}):[/red]")
        for error in errors:
            console.print(f"  [red]✗[/red] {error}")
        console.print("\n[red]Plugin validation failed![/red]")
        raise typer.Exit(1)
    console.print("\n[green]✓ Plugin validation passed![/green]")


@app.command("test")
def test_plugin(
    plugin_path: Path = typer.Argument(
        ..., help="Path to plugin directory", exists=True, dir_okay=True
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
    coverage: bool = typer.Option(
        True, "--coverage/--no-coverage", help="Generate coverage report"
    ),
    generate_template: bool = typer.Option(
        False, "--generate", "-g", help="Generate test template if tests don't exist"
    ),
) -> None:
    """Run tests for a plugin with coverage reporting.

    Example:
        praxis plugin-dev test ./my-plugin
        praxis plugin-dev test ./my-plugin --verbose
        praxis plugin-dev test ./my-plugin --no-coverage
        praxis plugin-dev test ./my-plugin --generate
    """
    from src.testing.plugin_test_runner import PluginTestGenerator, PluginTestRunner

    console = Console()

    # Check if tests directory exists
    test_dir = plugin_path / "tests"
    if not test_dir.exists() and generate_template:
        console.print("[yellow]No tests found. Generating test template...[/yellow]")

        # Find plugin.py file
        plugin_file = plugin_path / "plugin.py"
        if not plugin_file.exists():
            console.print("[red]Error: plugin.py not found![/red]")
            raise typer.Exit(1)

        # Extract plugin class name
        import ast

        with plugin_file.open() as f:
            tree = ast.parse(f.read())

        plugin_class_name = None
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and any(
                isinstance(base, ast.Name) and base.id == "PluginBase"
                for base in node.bases
            ):
                plugin_class_name = node.name
                break

        if not plugin_class_name:
            console.print("[red]Error: Could not find plugin class![/red]")
            raise typer.Exit(1)

        # Create tests directory
        test_dir.mkdir(parents=True)
        (test_dir / "__init__.py").touch()

        # Generate test file
        test_content = PluginTestGenerator.generate_test_file(
            plugin_path.name, plugin_class_name
        )
        test_file = test_dir / f"test_{plugin_path.name.replace('-', '_')}.py"
        test_file.write_text(test_content)

        # Generate conftest.py
        conftest_content = PluginTestGenerator.generate_conftest_file()
        (test_dir / "conftest.py").write_text(conftest_content)

        console.print(f"[green]✓ Generated test template at {test_file}[/green]")
        console.print("[yellow]Please edit the test file and run tests again.[/yellow]")
        return

    if not test_dir.exists():
        console.print("[red]Error: No tests directory found![/red]")
        console.print("Use --generate to create a test template.")
        raise typer.Exit(1)

    # Run tests
    runner = PluginTestRunner(plugin_path)
    console.print(f"[cyan]Running tests for {plugin_path.name}...[/cyan]\n")

    with console.status("Running tests..."):
        results = runner.run_tests(verbose=verbose, coverage_enabled=coverage)

    # Display results
    if results["success"]:
        console.print("[green]✓ All tests passed![/green]\n")
    else:
        console.print("[red]✗ Tests failed![/red]\n")

    # Show output
    if verbose or not results["success"]:
        console.print("[bold]Test output:[/bold]")
        console.print(results["stdout"])
        if results["stderr"]:
            console.print("\n[bold red]Errors:[/bold red]")
            console.print(results["stderr"])

    # Show coverage if enabled
    if coverage and results["coverage"]:
        cov = results["coverage"]
        console.print("\n[bold]Coverage Report:[/bold]")
        console.print(f"  Total Coverage: {cov['percent']:.1f}%")
        console.print(
            f"  Lines Covered: {cov['lines'] - cov['missing']}/{cov['lines']}"
        )

        # Color code coverage percentage
        if cov["percent"] >= 90:
            color = "green"
        elif cov["percent"] >= 70:
            color = "yellow"
        else:
            color = "red"

        console.print(f"\n[{color}]Coverage: {cov['percent']:.1f}%[/{color}]")

    # Exit with appropriate code
    if not results["success"]:
        raise typer.Exit(1)


@app.command("dev")
def dev_mode(
    plugin_name: str = typer.Argument(..., help="Plugin name to develop"),
    watch: bool = typer.Option(
        True, "--watch/--no-watch", "-w/-W", help="Enable file watching"
    ),
    test_data: Optional[Path] = typer.Option(
        None, "--data", "-d", help="Path to test data JSON file"
    ),
    config: Optional[str] = typer.Option(
        None, "--config", "-c", help="Plugin configuration as JSON"
    ),
) -> None:
    """Start development mode with hot-reload for a plugin.

    Example:
        praxis plugin-dev dev my_plugin
        praxis plugin-dev dev my_plugin --data test_input.json --config '{"verbose": true}'
    """
    # Setup logging
    setup_logging(True)  # Enable debug for development

    console.print(f"[cyan]Starting development mode for plugin: {plugin_name}[/cyan]\n")

    # Find plugin directory
    plugin_dir = None
    for category in ["source", "transform", "sink", "core"]:
        potential_path = Path(f"src/plugins/{category}/{plugin_name.replace('_', '-')}")
        if potential_path.exists():
            plugin_dir = potential_path
            break

    if not plugin_dir:
        console.print(f"[red]Error: Plugin '{plugin_name}' not found[/red]")
        raise typer.Exit(1)

    # Prepare test data
    if test_data and test_data.exists():
        with test_data.open() as f:
            test_data_dict = json.load(f)
    else:
        test_data_dict = {
            "data": {"test": "sample data for development"},
            "options": {"dev_mode": True},
        }

    async def run_plugin_async() -> None:
        """Run the plugin asynchronously."""
        executor = PluginExecutor()

        # Parse config
        config_data = None
        if config:
            try:
                config_data = json.loads(config)
            except json.JSONDecodeError:
                console.print("[red]Invalid config JSON[/red]")
                return

        try:
            result = await executor.execute_plugin(
                plugin_name, test_data_dict, "./artifacts/dev", config_data
            )

            console.print("\n[bold green]Plugin executed successfully![/bold green]")
            console.print("[bold]Output:[/bold]")
            console.print_json(json.dumps(result, indent=2))

        except Exception as e:
            console.print("\n[bold red]Plugin execution failed:[/bold red]")
            console.print(f"[red]{e}[/red]")
            import traceback

            console.print("[dim]" + traceback.format_exc() + "[/dim]")

    def run_plugin() -> None:
        """Run the plugin synchronously."""
        asyncio.run(run_plugin_async())

    # Initial run
    console.print("[bold]Initial plugin run...[/bold]")
    run_plugin()

    if watch:
        console.print(f"\n[cyan]Watching for changes in {plugin_dir}...[/cyan]")
        console.print("[dim]Press Ctrl+C to stop[/dim]\n")

        # Set up file watcher
        event_handler = PluginReloadHandler(plugin_dir, run_plugin)
        observer = Observer()
        observer.schedule(event_handler, str(plugin_dir), recursive=True)
        observer.start()

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
            console.print("\n[yellow]Stopping development mode...[/yellow]")
        observer.join()
    else:
        console.print("\n[dim]Development mode completed (watch mode disabled)[/dim]")


@app.command("create-package")
def create_package_plugin(
    name: Optional[str] = typer.Option(
        None, "--name", "-n", help="Plugin name (kebab-case)"
    ),
    plugin_type: Optional[str] = typer.Option(
        None, "--type", "-t", help="Plugin type: source, transform, sink"
    ),
    path: Optional[Path] = typer.Option(
        None, "--path", "-p", help="Directory where the package will be created"
    ),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Author name"),
    email: Optional[str] = typer.Option(None, "--email", "-e", help="Author email"),
    github_username: Optional[str] = typer.Option(
        None, "--github", "-g", help="GitHub username"
    ),
    interactive: bool = typer.Option(
        True, "--interactive/--no-interactive", "-i/-I", help="Interactive mode"
    ),
) -> None:
    """Create a new plugin as a distributable Python package.

    This creates a complete Python package structure that can be:
    - Published to PyPI
    - Installed via pip
    - Automatically discovered by Praxis

    Example:
        praxis plugin-dev create-package --name awesome-transform --type transform
        praxis plugin-dev create-package -i  # Interactive mode
    """
    # Setup logging
    setup_logging(False)

    # Collect plugin information
    if interactive or not all([name, plugin_type, author, email]):
        console.print("[bold cyan]Package Plugin Creation Wizard[/bold cyan]\n")

        if not name:
            while True:
                name = Prompt.ask("Plugin name (kebab-case)", default="")
                if name and re.match("^[a-z0-9-]+$", name):
                    break
                console.print(
                    "[red]Invalid name. Use only lowercase letters, numbers and hyphens.[/red]"
                )

        if not plugin_type:
            plugin_type = questionary.select(
                "Plugin type:", choices=["source", "transform", "sink", "core"]
            ).ask()

        description = Prompt.ask(
            "Brief description", default=f"A {plugin_type} plugin for Praxis"
        )

        if not author:
            author = Prompt.ask("Author name", default="Your Name")

        if not email:
            email = Prompt.ask("Author email", default="your.email@example.com")

        if not github_username:
            github_username = Prompt.ask("GitHub username", default="yourusername")

        license_type = questionary.select(
            "License:",
            choices=["MIT", "Apache-2.0", "GPL-3.0", "BSD-3-Clause", "Other"],
        ).ask()

        if license_type == "Other":
            license_type = Prompt.ask("License name")
    else:
        description = f"A {plugin_type} plugin for Praxis"
        github_username = github_username or "yourusername"
        license_type = "Apache-2.0"

    # Ensure required variables are not None
    if name is None:
        raise ValueError("Plugin name is required")
    if plugin_type is None:
        raise ValueError("Plugin type is required")
    assert author is not None, "Author name is required"
    assert email is not None, "Author email is required"

    # Determine package path
    if not path:
        path = Path.cwd()

    package_dir_name = f"praxis-plugin-{name}"
    package_path = path / package_dir_name

    # Check if package already exists
    if package_path.exists():
        if not Confirm.ask(
            f"[yellow]Package directory {package_path} already exists. Overwrite?[/yellow]",
            default=False,
        ):
            console.print("[red]Package creation cancelled.[/red]")
            raise typer.Exit(1)
        shutil.rmtree(package_path)

    # Create package structure
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
    ) as progress:
        task = progress.add_task("Creating package structure...", total=10)

        # Create main package directory
        package_path.mkdir(parents=True, exist_ok=True)
        progress.advance(task)

        # Create source directory
        package_name = name.replace("-", "_")
        src_path = package_path / package_name
        src_path.mkdir(parents=True, exist_ok=True)
        progress.advance(task)

        # Copy and fill pyproject.toml template
        template_path = (
            Path(__file__).parent.parent.parent / "templates" / "python-package"
        )
        pyproject_template = (template_path / "pyproject.toml").read_text()

        # First do the format substitution for all the simple placeholders
        pyproject_content = pyproject_template.format(
            plugin_name=name,
            plugin_name_underscore=package_name,
            package_name=package_name,
            description=description,
            github_username=github_username,
        )

        # Then replace the special placeholders that contain TOML table syntax
        # Note: After .format(), the double braces {{ become single braces {
        pyproject_content = pyproject_content.replace(
            '{name = "___AUTHOR_PLACEHOLDER___"}',
            f'{{name = "{author}", email = "{email}"}}',
        )
        pyproject_content = pyproject_content.replace(
            '{text = "___LICENSE_PLACEHOLDER___"}', f'{{text = "{license_type}"}}'
        )
        (package_path / "pyproject.toml").write_text(pyproject_content)
        progress.advance(task)

        # Create plugin structure in source directory
        create_plugin_structure(src_path, name, plugin_type)
        progress.advance(task)

        # Create plugin files
        create_types_file(src_path, name)
        progress.advance(task)

        create_models_file(src_path, name, plugin_type)
        progress.advance(task)

        create_plugin_file(src_path, name, plugin_type)
        progress.advance(task)

        # Create manifest in package
        metadata = {
            "description": description,
            "author": author,
            "email": email,
            "license": license_type,
        }
        create_manifest_file(src_path, name, metadata)
        progress.advance(task)

        # Create package-specific README
        readme_template = (template_path / "README.md.template").read_text()
        readme_content = readme_template.format(
            plugin_name=name,
            plugin_name_underscore=package_name,
            plugin_title=name.title().replace("-", " "),
            package_name=package_name,
            description=description,
            author=author,
            email=email,
            license=license_type,
            github_username=github_username,
        )
        (package_path / "README.md").write_text(readme_content)
        progress.advance(task)

        # Create tests directory
        tests_path = package_path / "tests"
        tests_path.mkdir(parents=True, exist_ok=True)
        (tests_path / "__init__.py").write_text("")

        # Create test file for the plugin
        test_content = f'''"""Tests for {name} plugin."""

import pytest
from pathlib import Path

from {package_name}.plugin import {name.title().replace("-", "")}Plugin
from {package_name}.models import (
    {name.title().replace("-", "")}Input,
    {name.title().replace("-", "")}Output,
    {name.title().replace("-", "")}Config
)


def test_plugin_metadata():
    """Test plugin has correct metadata."""
    assert {name.title().replace("-", "")}Plugin.NAME == "{name}"
    assert {name.title().replace("-", "")}Plugin.VERSION == "0.1.0"


def test_input_model_validation():
    """Test input model validation."""
    # Valid input
    valid_input = {name.title().replace("-", "")}Input(
        data={{"key": "value"}},
        options={{"opt1": True}}
    )
    assert valid_input.data == {{"key": "value"}}

    # Test required fields
    with pytest.raises(ValueError):
        {name.title().replace("-", "")}Input()  # Missing required 'data' field
'''
        (tests_path / "test_plugin.py").write_text(test_content)
        progress.advance(task)

        # Create additional package files
        (package_path / ".gitignore").write_text("""# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/
env.bak/
venv.bak/
.venv

# Distribution / packaging
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg
MANIFEST

# Testing
.tox/
.coverage
.coverage.*
.cache
nosetests.xml
coverage.xml
*.cover
.hypothesis/
.pytest_cache/

# IDEs
.idea/
.vscode/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db
""")

        # Create setup.cfg for additional config
        (package_path / "setup.cfg").write_text("""[metadata]
long_description = file: README.md
long_description_content_type = text/markdown

[options]
python_requires = >=3.8
package_dir =
    = .
packages = find:
include_package_data = True

[options.extras_require]
dev =
    pytest>=6.0
    pytest-cov>=2.0
    pytest-asyncio>=0.18
    ruff>=0.0.280
    pyright>=1.1.300
    build>=0.10.0
    twine>=4.0.0

[options.package_data]
* = praxis_plugin.yaml
""")

    console.print(
        f"\n[green]✓ Package '{package_dir_name}' created successfully![/green]"
    )
    console.print(f"[dim]Location: {package_path}[/dim]")

    # Show next steps
    console.print("\n[bold]Next steps:[/bold]")
    console.print(f"1. Navigate to the package: [yellow]cd {package_path}[/yellow]")
    console.print(
        "2. Create a virtual environment: [yellow]python -m venv venv[/yellow]"
    )
    console.print(
        "3. Activate it: [yellow]source venv/bin/activate[/yellow] (Linux/Mac) or [yellow]venv\\Scripts\\activate[/yellow] (Windows)"
    )
    console.print(
        "4. Install in development mode: [yellow]pip install -e .[dev][/yellow]"
    )
    console.print(
        f"5. Implement your plugin logic in [cyan]{package_name}/plugin.py[/cyan]"
    )
    console.print("6. Run tests: [yellow]pytest[/yellow]")
    console.print("7. Build package: [yellow]python -m build[/yellow]")
    console.print("8. Publish to PyPI: [yellow]twine upload dist/*[/yellow]")
