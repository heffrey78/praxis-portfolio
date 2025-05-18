"""Plugin management commands for the CLI."""
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
import typer
import questionary
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
import asyncio

from src.core.plugin_executor import PluginExecutor
from src.core.logging import setup_logging

app = typer.Typer(
    help="Manage and execute individual plugins",
    no_args_is_help=True
)
console = Console()

def _create_plugin_table(plugins_info: Dict[str, Dict[str, Any]], category: str) -> Table:
    """Create a formatted table for a category of plugins."""
    table = Table(
        title=f"[bold]{category} Plugins[/bold]",
        show_header=True,
        header_style="bold magenta",
        expand=True,
        title_justify="left"
    )
    
    table.add_column("Plugin", style="cyan", no_wrap=True)
    table.add_column("Requirements", style="green")
    table.add_column("Outputs", style="yellow")
    
    for name, info in sorted(plugins_info.items()):
        # Format requirements
        reqs = []
        for req in info['requirements']:
            desc = info['type_descriptions'].get(req, "").strip()
            if desc:
                reqs.append(f"• {req}: {desc}")
            else:
                reqs.append(f"• {req}")
        reqs_text = "\n".join(reqs) if reqs else "None"
        
        # Format outputs
        outs = []
        for out in info['outputs']:
            desc = info['type_descriptions'].get(out, "").strip()
            if desc:
                outs.append(f"• {out}: {desc}")
            else:
                outs.append(f"• {out}")
        outs_text = "\n".join(outs) if outs else "None"
        
        table.add_row(name, reqs_text, outs_text)
    
    return table

def _categorize_plugins(plugins: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Categorize plugins based on their location in the plugins directory."""
    categories = {
        "Source": {},
        "Transform": {},
        "Other": {}
    }
    
    for name, info in plugins.items():
        if name.startswith(("video_", "audio_", "pdf_", "web_")):
            categories["Source"][name] = info
        elif name.startswith(("content_", "text_", "chapter_", "transcripts_")):
            categories["Transform"][name] = info
        else:
            categories["Other"][name] = info
    
    return categories

def select_plugin() -> Optional[str]:
    executor = PluginExecutor()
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
    """List all available plugins with their requirements and outputs."""
    executor = PluginExecutor()
    
    # Get all plugin info
    plugins_info = {
        name: executor.get_plugin_info(name)
        for name in executor.plugins
    }
    
    # Categorize plugins
    categorized = _categorize_plugins(plugins_info)
    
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
    """Get detailed information about a specific plugin."""
    executor = PluginExecutor()
    try:
        info = executor.get_plugin_info(plugin_name)
        console.print_json(json.dumps(info))
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)

@app.command("run")
def run_plugin(
    plugin_name: Optional[str] = typer.Argument(
        None,
        help="Name of the plugin to run. If not provided, shows an interactive selection menu."
    ),
    params: List[str] = typer.Option(
        [], "--param", "-p",
        help="Input parameters in format key=value. Use @file to load from file."
    ),
    config: Optional[str] = typer.Option(
        None, "--config", "-c",
        help="Plugin configuration as JSON string or path to JSON file"
    ),
    artifacts_dir: Path = typer.Option(
        "./artifacts",
        "--artifacts-dir", "-a",
        help="Directory for plugin artifacts"
    ),
    debug: bool = typer.Option(
        False, "--debug", "-d",
        help="Enable debug logging"
    )
):
    """Run a single plugin with provided parameters.
    
    Example:
        praxis plugin run content_summarize -p transcript=@input.txt -a ./outputs
        praxis plugin run content_qa -p transcript=@input.txt -c '{"questions_count": 2}'
    """
    # Setup logging
    setup_logging(debug)

    if not plugin_name:
        plugin_name = select_plugin()
        if not plugin_name:
            console.print("[red]No plugin selected[/red]")
            raise typer.Exit(1)

    # Parse parameters
    param_dict = {}
    for p in params:
        try:
            key, value = p.split("=", 1)
            param_dict[key] = value
        except ValueError:
            console.print(f"[red]Invalid parameter format:[/red] {p}. Use key=value format.")
            raise typer.Exit(1)
    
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
                    raise ValueError(f"Config must be valid JSON string or path to JSON file: {config}")
        except Exception as e:
            console.print(f"[red]Failed to load config:[/red] {e}")
            raise typer.Exit(1)
    
    # Create artifacts directory
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    
    # Execute plugin
    executor = PluginExecutor()
    try:
        # Create event loop and run
        if asyncio.get_event_loop().is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        else:
            loop = asyncio.get_event_loop()
            
        outputs = loop.run_until_complete(
            executor.execute_plugin(
                plugin_name,
                param_dict,
                str(artifacts_dir),
                config_data
            )
        )
        
        # Print outputs
        console.print("\n[bold]Plugin outputs:[/bold]")
        console.print_json(json.dumps(outputs))
        console.print(f"\nArtifacts saved to: {artifacts_dir}")
        
    except Exception as e:
        console.print(f"[red]Error executing plugin:[/red] {e}")
        raise typer.Exit(1)
    finally:
        loop.close() 