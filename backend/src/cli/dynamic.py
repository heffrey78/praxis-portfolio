"""Dynamic pipeline generation commands."""
from typing import Optional, List, Set, Any, Dict
import typer
import questionary
from pathlib import Path
import logging
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.panel import Panel
from rich import box
from typing_extensions import Annotated
import yaml

from src.core.pipeline_builder import PipelineBuilder
from src.core.dependency_container import DependencyContainer
from src.plugins.plugin_base import PluginBase
from src.cli.utils import add_debug_option, logger

app = typer.Typer(help="Dynamic pipeline generation commands")
console = Console()

# Add debug option to app
add_debug_option(app)

def get_pipeline_builder() -> PipelineBuilder:
    """Create and initialize a pipeline builder with registered plugins."""
    container = DependencyContainer()
    registry = container.get_step_registry()
    builder = PipelineBuilder()
    
    # Register plugins from the registry
    for name, plugin_class in registry._plugins.items():
        builder.register_plugin(name, plugin_class)
    
    return builder

def get_type_description(type_name: str, builder: PipelineBuilder) -> str:
    """Get a human-readable description for a type from registered plugins."""
    # Check all registered plugins for type descriptions
    for plugin in builder.plugins.values():
        if type_name in plugin.plugin_class.TYPE_DESCRIPTIONS:
            return plugin.plugin_class.TYPE_DESCRIPTIONS[type_name]
    
    return "No description available"

def show_radio_table(title: str, types: Set[str], selected: Optional[str] = None) -> None:
    """Display available types in a radio button table."""
    if not types:
        console.print("[yellow]No types available[/yellow]")
        return
        
    table = Table(title=title, box=box.ROUNDED)
    table.add_column("Select", style="cyan", justify="center")
    table.add_column("Type", style="blue")
    table.add_column("Description", style="green")

    builder = get_pipeline_builder()
    
    for t in sorted(types):
        radio = "●" if selected and t == selected else "○"
        desc = get_type_description(t, builder)
        table.add_row(radio, t, desc)
    
    console.print(table)

def show_checkbox_table(title: str, types: Set[str], selected: Set[str]) -> None:
    """Display available types in a checkbox table."""
    if not types:
        console.print("[yellow]No types available[/yellow]")
        return
    
    builder = get_pipeline_builder()
        
    table = Table(title=title, box=box.ROUNDED)
    table.add_column("Select", style="cyan", justify="center")
    table.add_column("Type", style="blue")
    table.add_column("Description", style="green")
    
    for t in sorted(types):
        checkbox = "☒" if t in selected else "☐"
        desc = get_type_description(t, builder)
        table.add_row(checkbox, t, desc)
    
    console.print(table)

def is_source_plugin(plugin_class: type) -> bool:
    """Check if a plugin is a source plugin (in the source directory)."""
    module = plugin_class.__module__
    return "plugins.source" in module

def get_source_input_types(builder: PipelineBuilder) -> Set[str]:
    """Get input types only from source plugins."""
    source_types = set()
    for name, plugin_node in builder.plugins.items():
        if is_source_plugin(plugin_node.plugin_class) and hasattr(plugin_node.plugin_class, 'INPUT_TYPES'):
            source_types.update(plugin_node.plugin_class.INPUT_TYPES)
    return source_types

def select_with_radio(title: str, options: List[str], descriptions: Optional[dict] = None) -> str:
    """Select an option using radio buttons with keyboard navigation."""
    console.print(f"\n{title}")
    choices = [
        {
            'name': f"{opt} - {descriptions.get(opt, '')}" if descriptions else opt,
            'value': opt
        }
        for opt in sorted(options)
    ]
    
    result = questionary.select(
        "",
        choices=choices,
        style=questionary.Style([
            ('selected', 'fg:cyan'),
            ('pointer', 'fg:cyan bold'),
            ('instruction', 'fg:white'),
        ]),
        instruction="(Use arrow keys to navigate, Enter to select)"
    ).ask()
    
    return result

def select_with_checkboxes(title: str, options: List[str], descriptions: Optional[dict] = None) -> Set[str]:
    """Select multiple options using checkboxes with keyboard navigation."""
    console.print(f"\n{title}")
    choices = [
        {
            'name': f"{opt} - {descriptions.get(opt, '')}" if descriptions else opt,
            'value': opt
        }
        for opt in sorted(options)
    ]
    
    result = questionary.checkbox(
        "",
        choices=choices,
        style=questionary.Style([
            ('selected', 'fg:cyan'),
            ('pointer', 'fg:cyan bold'),
            ('instruction', 'fg:white'),
            ('checkbox', 'fg:cyan'),
            ('checkbox-selected', 'fg:cyan bold'),
        ]),
        instruction="(Use arrow keys to navigate, Space to select, Enter to confirm)"
    ).ask()
    
    return set(result)

def get_pipelines_dir() -> Path:
    """Get the path to the pipelines directory."""
    # Get the path to the praxis package directory
    praxis_dir = Path(__file__).parent.parent
    pipelines_dir = praxis_dir / "pipelines"
    return pipelines_dir

def build_pipeline_steps(builder: PipelineBuilder, input_type: str, output_types: Set[str], name: str) -> Optional[dict]:
    """Build a pipeline definition from input type to output types."""
    # Get plugin graph
    graph = builder.build_plugin_graph(input_type, output_types)
    if not graph:
        return None
        
    # Track visited plugins to avoid duplicates
    visited = set()
    steps = []
    
    def add_step_with_deps(plugin_name: str, plugin_deps: Dict[str, Any]) -> None:
        """Add a plugin step and its dependencies to the pipeline."""
        if plugin_name in visited:
            return
            
        # First add dependencies
        deps = []
        for dep_name, dep_class in plugin_deps.items():
            if dep_name in graph:  # Only process deps that are in our graph
                add_step_with_deps(dep_name, graph[dep_name])
                deps.append(dep_name)
        
        # Then add this step
        step_name = plugin_name
        steps.append({
            'name': step_name,
            'plugin': plugin_name,
            'depends_on': deps
        })
        visited.add(plugin_name)
    
    # Add all steps starting from output plugins
    for plugin_name, plugin_deps in graph.items():
        add_step_with_deps(plugin_name, plugin_deps)
    
    return {
        'id': name,
        'name': f"Dynamic Pipeline: {input_type} -> {', '.join(output_types)}",
        'description': f"Dynamically generated pipeline to transform {input_type} into {', '.join(output_types)}",
        'steps': steps
    }

def get_reachable_output_types(builder: PipelineBuilder, input_type: str) -> Set[str]:
    """Get all output types that can be reached from the given input type."""
    reachable_types = set()
    
    # Build a graph from this input type to all possible outputs
    for output_type in builder.get_all_output_types():
        # If we can build a graph to this output, it's reachable
        if builder.build_plugin_graph(input_type, {output_type}):
            reachable_types.add(output_type)
            
    return reachable_types

@app.command()
def generate(
    input: Optional[str] = typer.Option(None, help="Input type for the pipeline"),
    outputs: Optional[str] = typer.Option(None, help="Space-separated output types"),
    interactive: bool = typer.Option(False, "--interactive", "-i", help="Use interactive mode"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview pipeline without saving"),
    save: Optional[Path] = typer.Option(None, help="Save pipeline to file"),
    name: Optional[str] = typer.Option("dynamic_pipeline", help="Name for the pipeline")
):
    """Generate a pipeline that converts from input type to output types."""
    builder = get_pipeline_builder()
    
    # Get input type
    source_input_types = get_source_input_types(builder)
    if interactive or not input:
        descriptions = {t: get_type_description(t, builder) for t in source_input_types}
        input = select_with_radio(
            "Available Input Types (Use arrow keys to navigate, Enter to select):",
            list(source_input_types),
            descriptions
        )
    
    # Get reachable output types based on selected input
    reachable_outputs = get_reachable_output_types(builder, input)
    
    # Get output types
    if interactive or not outputs:
        descriptions = {t: get_type_description(t, builder) for t in reachable_outputs}
        output_set = select_with_checkboxes(
            f"Available Output Types for {input}:",
            list(reachable_outputs),
            descriptions
        )
    else:
        output_set = set(outputs.split())
    
    # Validate types
    if input not in source_input_types:
        console.print(f"[red]Error: Input type '{input}' is not available[/red]")
        console.print("[yellow]Available input types:[/yellow]")
        show_radio_table("Available Input Types", source_input_types)
        raise typer.Exit(1)
        
    invalid_outputs = output_set - reachable_outputs
    if invalid_outputs:
        invalid_type = next(iter(invalid_outputs))
        console.print(f"[red]Error: Output type '{invalid_type}' is not available for input type '{input}'[/red]")
        console.print("[yellow]Available output types:[/yellow]")
        show_checkbox_table("Available Output Types", reachable_outputs, output_set)
        raise typer.Exit(1)
    
    # Build pipeline
    pipeline_dict = build_pipeline_steps(builder, input, output_set, name)
    if not pipeline_dict:
        console.print("[red]Error: No valid pipeline found[/red]")
        raise typer.Exit(1)
    
    # Preview or save pipeline
    yaml_str = yaml.dump(pipeline_dict, sort_keys=False)
    
    if dry_run:
        console.print("\n[bold]Pipeline preview:[/bold]")
        console.print(Panel(yaml_str))
    else:
        # Save to specified file if provided
        if save:
            save.write_text(yaml_str)
            console.print(f"\nPipeline saved to {save}")
            
        # Always save to pipelines directory
        pipelines_dir = get_pipelines_dir()
        pipelines_dir.mkdir(exist_ok=True)
        
        # Generate a unique name based on input and outputs
        if name == "dynamic_pipeline":
            outputs_str = "_".join(sorted(output_set))
            name = f"{input}_to_{outputs_str}"
            
        pipeline_path = pipelines_dir / f"{name}.yaml"
        pipeline_path.write_text(yaml_str)
        console.print(f"\nPipeline saved to {pipeline_path}")
        
        console.print("\n[green]Pipeline generated successfully[/green]")
        console.print(f"Input: {input}")
        console.print(f"Outputs: {', '.join(output_set)}")
        console.print("\nSteps:")
        for step in pipeline_dict['steps']:
            deps = f" (depends on: {', '.join(step['depends_on'])})" if step['depends_on'] else ""
            console.print(f"  - {step['name']} ({step['plugin']}){deps}")

@app.command()
def show_capabilities():
    """Show detailed information about plugin capabilities."""
    builder = get_pipeline_builder()
    
    console.print("\n[bold]Plugin Capabilities:[/bold]")
    for name, plugin_node in builder.plugins.items():
        console.print(f"\n[blue]{name}[/blue]")
        console.print(f"Input Types: {', '.join(sorted(plugin_node.input_types))}")
        console.print(f"Output Types: {', '.join(sorted(plugin_node.output_types))}")
        if is_source_plugin(plugin_node.plugin_class):
            console.print("[green](source plugin)[/green]")

@app.callback()
def main(
    examples: bool = typer.Option(False, "--examples", help="Show example commands")
):
    """Dynamic pipeline generation based on input and output types."""
    if examples:
        console.print(Panel("""
[bold]Example Commands:[/bold]

[bold]Basic Usage:[/bold]
  praxis dynamic --input video_url --outputs summary,chapters
  praxis dynamic --input web_url --outputs overview,qa_pairs

[bold]Interactive Mode:[/bold]
  praxis dynamic --interactive

[bold]Save Pipeline:[/bold]
  praxis dynamic --input video_url --outputs summary --save pipeline.yaml

[bold]Preview Pipeline:[/bold]
  praxis dynamic --input video_url --outputs summary --dry-run
""", title="Examples"))
        raise typer.Exit()

if __name__ == "__main__":
    app() 