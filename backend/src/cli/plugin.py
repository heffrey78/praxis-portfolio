"""Plugin management commands for the CLI."""

import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import questionary
import typer
from rich.console import Console
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text

from src.cli import plugin_repo
from src.cli.utils import add_debug_option
from src.core.logging import setup_logging
from src.core.plugin_executor import PluginExecutor

app = typer.Typer(help="Manage and execute individual plugins", no_args_is_help=False)
console = Console()

add_debug_option(app)

# Add plugin repository management subcommands
app.add_typer(plugin_repo.app, name="repo", help="Manage plugin repositories")


@app.callback(invoke_without_command=True)
def plugin_default_command_callback(
    ctx: typer.Context,
):
    """Handles default interactive plugin execution when no subcommand is given."""
    if ctx.invoked_subcommand is None:
        console.print(
            "No plugin subcommand specified. Initiating interactive plugin run..."
        )

        plugin_name = select_plugin()
        if not plugin_name:
            console.print("[red]No plugin selected. Exiting.[/red]")
            raise typer.Exit(code=1) from None

        from src.core.dependency_container import DependencyContainer

        container = DependencyContainer()
        executor = PluginExecutor()
        executor.container = container  # Add container to executor
        try:

            async def get_info():
                return await executor.get_plugin_info_async(plugin_name)

            plugin_info = asyncio.run(get_info())
        except ValueError as e:
            console.print(
                f"[red]Error getting plugin info for '{plugin_name}': {e}[/red]"
            )
            raise typer.Exit(code=1) from None

        param_dict: Dict[str, Any] = {}
        console.print(
            f"\nCollecting parameters for plugin [bold cyan]{plugin_name}[/bold cyan]:"
        )

        requirements = plugin_info.get("requirements", [])
        type_descriptions = plugin_info.get("type_descriptions", {})
        input_schema = plugin_info.get("input_schema", {})
        input_schema_props = input_schema.get("properties", {})
        required_params_list = input_schema.get("required", [])

        for req_name in requirements:
            field_info = input_schema_props.get(req_name, {})
            is_required = req_name in required_params_list

            prompt_text = f"Enter value for '{req_name}'"
            description = type_descriptions.get(req_name) or field_info.get(
                "description"
            )
            if description:
                prompt_text += f" ({description})"

            prompt_text += " (required)" if is_required else " (optional)"

            default_value_from_schema = field_info.get("default")
            current_default_for_prompt = (
                str(default_value_from_schema)
                if default_value_from_schema is not None
                else ""
            )

            # Use Confirm for boolean types if specified in schema
            param_type = field_info.get("type")
            value: Union[bool, str]
            if param_type == "boolean":
                bool_default = (
                    default_value_from_schema
                    if isinstance(default_value_from_schema, bool)
                    else False
                )
                value = Confirm.ask(prompt_text, default=bool_default)
            else:
                value = Prompt.ask(prompt_text, default=current_default_for_prompt)

            if value is not None:  # Handles bools and non-empty strings
                if (
                    isinstance(value, str)
                    and value.strip() == ""
                    and default_value_from_schema is None
                    and not is_required
                ):
                    # User entered empty string for optional param without schema default, so skip it
                    pass
                elif (
                    isinstance(value, str)
                    and value.strip() == ""
                    and default_value_from_schema is not None
                ):
                    # User entered empty string, but there's a schema default
                    param_dict[req_name] = default_value_from_schema
                else:
                    param_dict[req_name] = value
            elif (
                default_value_from_schema is not None
            ):  # User Ctr+C/D, use schema default if available
                param_dict[req_name] = default_value_from_schema
            # If it's required, no value provided, and no default, Pydantic validation in plugin will catch it.

        config_data = None
        if (
            plugin_info.get("config_schema")
            and plugin_info["config_schema"].get("properties")
            and Confirm.ask(
                "\nDo you want to provide a configuration for this plugin?",
                default=False,
            )
        ):
            config_input = Prompt.ask(
                "Enter plugin configuration as JSON string or path to JSON file (optional)"
            )
            if config_input:
                try:
                    config_data = json.loads(config_input)
                except json.JSONDecodeError:
                    config_path = Path(config_input)
                    if config_path.is_file():  # Check if it's a file
                        try:
                            config_data = json.loads(config_path.read_text())
                        except Exception as e_file:
                            console.print(
                                f"[yellow]Warning: Could not load config from file {config_path}: {e_file}. Proceeding without config.[/yellow]"
                            )
                    else:
                        console.print(
                            "[yellow]Warning: Invalid JSON or non-existent file path for config. Proceeding without config.[/yellow]"
                        )

        artifacts_dir_str = Prompt.ask(
            "\nEnter directory for plugin artifacts", default="./artifacts"
        )
        artifacts_dir = Path(artifacts_dir_str)
        artifacts_dir.mkdir(parents=True, exist_ok=True)

        try:
            console.print(f"\nRunning plugin [bold cyan]{plugin_name}[/bold cyan]...")

            async def do_execute():
                return await executor.execute_plugin(
                    plugin_name, param_dict, str(artifacts_dir), config_data
                )

            outputs = asyncio.run(do_execute())

            console.print("\n[bold green]Plugin execution completed.[/bold green]")
            console.print("[bold]Outputs:[/bold]")
            # Ensure outputs is serializable, handle if it's not (e.g. custom objects)
            try:
                console.print_json(json.dumps(outputs, indent=2))
            except TypeError:
                console.print(str(outputs))  # Fallback to string representation
            console.print(f"\nArtifacts saved to: {artifacts_dir}")

        except Exception as e:
            # Use Text.from_markup for the styled part and append the error as plain text
            error_prefix = Text.from_markup(
                f"[red]Error executing plugin '{plugin_name}': "
            )
            error_message_text = Text(str(e))
            console.print(error_prefix + error_message_text)
            # Consider logging with traceback via logger for debug purposes
            # logger.exception(f"Error executing plugin '{plugin_name}' interactively.")
            raise typer.Exit(code=1) from None
        return  # End of default command logic


def _create_plugin_table(
    plugins_info: Dict[str, Dict[str, Any]], category: str
) -> Table:
    """Create a formatted table for a category of plugins."""
    table = Table(
        title=f"[bold]{category} Plugins[/bold]",
        show_header=True,
        header_style="bold magenta",
        expand=True,
        title_justify="left",
        show_lines=True,  # Add visible lines between rows
    )

    table.add_column("Plugin", style="cyan", no_wrap=True)
    table.add_column("Requirements", style="green")
    table.add_column("Outputs", style="yellow")

    for name, info in sorted(plugins_info.items()):
        # Format requirements
        reqs = []
        for req in info["requirements"]:
            desc = info["type_descriptions"].get(req, "").strip()
            if desc:
                reqs.append(f"• {req}: {desc}")
            else:
                reqs.append(f"• {req}")
        reqs_text = "\n".join(reqs) if reqs else "None"

        # Format outputs
        outs = []
        for out in info["outputs"]:
            desc = info["type_descriptions"].get(out, "").strip()
            if desc:
                outs.append(f"• {out}: {desc}")
            else:
                outs.append(f"• {out}")
        outs_text = "\n".join(outs) if outs else "None"

        table.add_row(name, reqs_text, outs_text)

    return table


def _categorize_plugins(
    plugins: Dict[str, Dict[str, Any]], executor: PluginExecutor
) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Categorize plugins based on their type and source."""
    categories: Dict[str, Dict[str, Dict[str, Any]]] = {
        "Source": {},
        "Transform": {},
        "Core": {},  # Renamed from "Other" to "Core"
        "External": {},  # New category for external plugins
    }

    for name, info in plugins.items():
        # Check if it's an external plugin first
        if executor._is_external_plugin(name):
            categories["External"][name] = info
        elif name.startswith(("pdf_", "web_")):
            categories["Source"][name] = info
        elif name.startswith(("content_", "text_")):
            categories["Transform"][name] = info
        else:
            categories["Core"][name] = info

    return categories


def select_plugin() -> Optional[str]:
    executor = PluginExecutor()

    # Initialize plugins synchronously
    async def init():
        await executor._ensure_plugins_initialized()

    asyncio.run(init())
    names = sorted(executor.plugins.keys())
    if not names:
        console.print("[red]No plugins found[/red]")
        return None

    choices = [{"name": n, "value": n} for n in names]
    return questionary.select(
        "Select a plugin to run:",
        choices=choices,
    ).ask()


@app.command("list")
def list_plugins():
    """List all available plugins with their requirements and outputs.

    NOTE: This command remains synchronous and uses asyncio.run() internally
    because Typer's test runner (CliRunner) does not support async commands.
    This is a known limitation of Typer as of 2025-01. While native async
    commands would be cleaner, using asyncio.run() at the CLI level is the
    standard pattern throughout this codebase for compatibility.

    See: https://github.com/tiangolo/typer/issues/88
    """
    executor = PluginExecutor()

    # Get all plugin info
    async def get_all_info():
        await executor._ensure_plugins_initialized()
        info = {}
        for name in executor.plugins:
            info[name] = await executor.get_plugin_info_async(name)
        return info

    plugins_info = asyncio.run(get_all_info())

    # Categorize plugins
    categorized = _categorize_plugins(plugins_info, executor)

    # Print header
    console.print("\n[bold]Available Plugins[/bold]\n", justify="center")

    # Print each category
    for category, plugins in categorized.items():
        if plugins:  # Only show categories with plugins
            table = _create_plugin_table(plugins, category)
            console.print(table)
            console.print()  # Add spacing between categories


@app.command("info")
def plugin_info(plugin_name: str):
    """Get detailed information about a specific plugin.

    NOTE: This command remains synchronous and uses asyncio.run() internally
    because Typer's test runner (CliRunner) does not support async commands.
    This is a known limitation of Typer as of 2025-01. While native async
    commands would be cleaner, using asyncio.run() at the CLI level is the
    standard pattern throughout this codebase for compatibility.

    See: https://github.com/tiangolo/typer/issues/88
    """
    executor = PluginExecutor()
    try:

        async def get_info():
            return await executor.get_plugin_info_async(plugin_name)

        info = asyncio.run(get_info())
        console.print_json(json.dumps(info))
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1) from None


@app.command("run")
def run_plugin(
    plugin_name: Optional[str] = typer.Argument(
        None,
        help="Name of the plugin to run. If not provided, shows an interactive selection menu.",
    ),
    params: List[str] = typer.Option(
        [],
        "--param",
        "-p",
        help="Input parameters in format key=value. Use @file to load from file.",
    ),
    config: Optional[str] = typer.Option(
        None,
        "--config",
        "-c",
        help="Plugin configuration as JSON string or path to JSON file",
    ),
    artifacts_dir: Path = typer.Option(
        "./artifacts", "--artifacts-dir", "-a", help="Directory for plugin artifacts"
    ),
    debug: bool = typer.Option(False, "--debug", "-d", help="Enable debug logging"),
):
    """Run a single plugin with provided parameters.

    Example:
        praxis plugin run content_summarize -p transcript=@input.txt -a ./outputs
        praxis plugin run content_qa -p transcript=@input.txt -c '{"questions_count": 2}'

    NOTE: This command remains synchronous and uses asyncio.run() internally
    because Typer's test runner (CliRunner) does not support async commands.
    This is a known limitation of Typer as of 2025-01. While native async
    commands would be cleaner, using asyncio.run() at the CLI level is the
    standard pattern throughout this codebase for compatibility.

    See: https://github.com/tiangolo/typer/issues/88
    """
    # Setup logging
    setup_logging(debug)

    if not plugin_name:
        plugin_name = select_plugin()
        if not plugin_name:
            console.print("[red]No plugin selected[/red]")
            raise typer.Exit(1) from None

    # Parse parameters
    param_dict = {}
    for p in params:
        try:
            key, value = p.split("=", 1)
            param_dict[key] = value
        except ValueError:
            console.print(
                f"[red]Invalid parameter format:[/red] {p}. Use key=value format."
            )
            raise typer.Exit(1) from None

    # Load config if provided
    config_data = None
    if config:
        try:
            # First try parsing as JSON string
            try:
                config_data = json.loads(config)
            except json.JSONDecodeError:
                # If that fails, try loading as file path
                config_path = Path(config)
                if config_path.exists():
                    config_data = json.loads(config_path.read_text())
                else:
                    raise ValueError(
                        f"Config must be valid JSON string or path to JSON file: {config}"
                    ) from None
        except Exception as e:
            console.print(f"[red]Failed to load config:[/red] {e}")
            raise typer.Exit(1) from None

    # Create artifacts directory
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    # Execute plugin
    from src.core.dependency_container import DependencyContainer

    container = DependencyContainer()
    executor = PluginExecutor()
    executor.container = container  # Add container to executor
    try:
        # IMPORTANT: We use asyncio.run() here because Typer's CLI commands
        # must be synchronous. The test runner (CliRunner) does not support
        # async commands. This is NOT an anti-pattern when used at the CLI
        # boundary - it's the correct way to bridge sync CLI to async code.
        #
        # DO NOT attempt to make this command async without updating all tests
        # and ensuring Typer supports it properly.

        async def do_run_command_execute():
            return await executor.execute_plugin(
                plugin_name, param_dict, str(artifacts_dir), config_data
            )

        outputs = asyncio.run(do_run_command_execute())

        # Print outputs
        console.print("\n[bold]Plugin outputs:[/bold]")
        try:
            console.print_json(json.dumps(outputs, indent=2))
        except TypeError:
            console.print(str(outputs))  # Fallback for non-serializable outputs
        console.print(f"\nArtifacts saved to: {artifacts_dir}")

    except Exception as e:
        # Check if this is a suspension from the agent plugin
        if "PluginSuspendedException" in str(type(e)):
            # Extract session information from the exception
            import re

            session_match = re.search(
                r"session_id['\"]:\s*['\"]([^'\"]+)['\"]|session_id:\s*(\S+)", str(e)
            )

            if session_match and plugin_name == "agent":
                session_id = session_match.group(1) or session_match.group(2)
                console.print("\n[yellow]Agent session created and suspended.[/yellow]")
                console.print(f"Session ID: [cyan]{session_id}[/cyan]")
                console.print("\nTo continue the conversation, run:")
                console.print(f"  [green]praxis agent resume {session_id}[/green]")
                console.print("\nOr list all sessions:")
                console.print("  [green]praxis agent list-sessions[/green]")
                return

        # For other exceptions, show the error
        console.print(f"[red]Error executing plugin:[/red] {e}")
        raise typer.Exit(1) from None
