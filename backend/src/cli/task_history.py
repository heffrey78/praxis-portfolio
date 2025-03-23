"""Task history management commands."""
import typer
import json
from rich.console import Console
from rich.table import Table
from rich.prompt import Confirm
from rich.panel import Panel
from src.core.task_manager import TaskManager
from typing import Optional
import os

app = typer.Typer(
    help="Manage task history",
    no_args_is_help=True
)
console = Console()

def get_task_manager() -> TaskManager:
    """Get a TaskManager instance."""
    return TaskManager("artifacts")

def find_task_by_partial_id(tasks: list, partial_id: str) -> Optional[dict]:
    """Find a task by partial ID. Returns None if no match or multiple matches."""
    matches = [task for task in tasks if task["id"].startswith(partial_id)]
    return matches[0] if len(matches) == 1 else None

@app.command("clear")
def clear_history(
    force: bool = typer.Option(
        False, "--force", "-f",
        help="Clear without confirmation"
    )
):
    """Clear all tasks from the task history and remove their artifact directories."""
    task_manager = get_task_manager()
    
    try:
        # Get current task count
        tasks = task_manager.get_task_history()
        task_count = len(tasks)
        
        if task_count == 0:
            console.print("[yellow]Task history is already empty.[/yellow]")
            return
        
        # Calculate total size of artifacts
        total_size = 0
        for task in tasks:
            task_dir = task_manager.get_task_dir(task["full_id"])
            if task_dir.exists():
                for root, dirs, files in os.walk(task_dir):
                    total_size += sum(os.path.getsize(os.path.join(root, name)) for name in files)
        
        # Format size for display
        if total_size < 1024:
            size_str = f"{total_size} B"
        elif total_size < 1024 * 1024:
            size_str = f"{total_size/1024:.1f} KB"
        else:
            size_str = f"{total_size/(1024*1024):.1f} MB"
        
        if not force and not Confirm.ask(
            f"[yellow]Are you sure you want to clear {task_count} tasks and their artifacts ({size_str}) from history?[/yellow]"
        ):
            console.print("[yellow]Operation cancelled.[/yellow]")
            return
        
        # Clear history
        cleared = task_manager.clear_history()
        console.print(f"[green]Successfully cleared {cleared} tasks and their artifacts from history.[/green]")
        
    except Exception as e:
        console.print(f"[red]Error:[/red] {str(e)}")
        raise typer.Exit(1)

@app.command("list")
def list_history(
    full_ids: bool = typer.Option(
        False, "--full-ids", "-f",
        help="Show full task IDs"
    )
):
    """List all tasks in the history."""
    task_manager = get_task_manager()
    
    try:
        tasks = task_manager.get_task_history()
        
        if not tasks:
            console.print("[yellow]Task history is empty.[/yellow]")
            return
        
        table = Table(
            title="[bold]Task History[/bold]",
            show_header=True,
            header_style="bold magenta",
            expand=True
        )
        
        table.add_column("Task ID", style="cyan", no_wrap=True)
        table.add_column("Pipeline", style="blue")
        table.add_column("Status", style="green")
        table.add_column("Created At", style="yellow")
        
        for task in tasks:
            status_color = {
                "completed": "green",
                "failed": "red",
                "running": "yellow",
                "pending": "blue",
                "created": "white"
            }.get(task["status"], "white")
            
            # Use full_id if requested, otherwise use short id
            task_id = task["full_id"] if full_ids else task["id"]
            
            table.add_row(
                task_id,
                task["pipeline_id"],
                f"[{status_color}]{task['status']}[/{status_color}]",
                task["created_at"]
            )
        
        console.print(table)
        if not full_ids:
            console.print("\n[dim]Note: Showing truncated task IDs. Use --full-ids to see complete IDs.[/dim]")
            if tasks:
                example_task = tasks[0]
                console.print(f"[dim]Example: A task ID like '{example_task['id']}' is actually '{example_task['full_id']}'[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error:[/red] {str(e)}")
        raise typer.Exit(1)

@app.command("show")
def show_task(task_id: str):
    """Show detailed information about a specific task. Accepts partial task IDs if they uniquely match a task."""
    task_manager = get_task_manager()
    
    try:
        # Get all tasks and try to find a match
        tasks = task_manager.get_task_history()
        task = find_task_by_partial_id(tasks, task_id)
        
        if not task:
            if len(task_id) < 8:
                console.print(f"[red]No unique match found for partial task ID: {task_id}[/red]")
            else:
                console.print(f"[red]Task {task_id} not found.[/red]")
            raise typer.Exit(1)
        
        # Use the full task ID for getting details
        full_task_id = task["id"]
        task_details = task_manager.get_task_details(full_task_id)
        
        if not task_details:
            console.print(f"[red]Could not get details for task {full_task_id}[/red]")
            raise typer.Exit(1)
        
        # Display basic task info
        console.print(f"\n[bold]Task Details: {full_task_id}[/bold]")
        console.print("[dim](Showing full task ID)[/dim]\n")
        
        # Create a table for basic info
        info_table = Table(show_header=True, header_style="bold magenta", expand=True)
        info_table.add_column("Property", style="cyan")
        info_table.add_column("Value", style="green")
        
        info_table.add_row("Pipeline", task_details["pipeline_id"])
        info_table.add_row("Status", f"[{_get_status_color(task_details['status'])}]{task_details['status']}[/]")
        info_table.add_row("Created At", task_details["created_at"])
        if task_details.get("completed_at"):
            info_table.add_row("Completed At", task_details["completed_at"])
        
        console.print(info_table)
        
        # Display parameters
        if "params" in task_details:
            console.print("\n[bold]Parameters:[/bold]")
            console.print_json(json.dumps(task_details["params"]))

        # Display artifacts if present
        if task_details.get("artifacts"):
            console.print("\n[bold]Artifacts:[/bold]")
            artifact_table = Table(show_header=True, header_style="bold magenta", expand=True)
            artifact_table.add_column("Name", style="blue")
            artifact_table.add_column("Type", style="yellow")
            artifact_table.add_column("Size", style="green")
            artifact_table.add_column("Path", style="dim")
            
            # Get the full artifacts directory path
            artifacts_dir = task_manager.get_task_dir(task_details["full_id"])
            
            for name, info in task_details["artifacts"].items():
                size = info.get("size", 0)
                # Format size nicely
                if size < 1024:
                    size_str = f"{size} B"
                elif size < 1024 * 1024:
                    size_str = f"{size/1024:.1f} KB"
                else:
                    size_str = f"{size/(1024*1024):.1f} MB"
                    
                # Get full path for the artifact
                artifact_path = artifacts_dir / info.get("path", "")
                    
                artifact_table.add_row(
                    name,
                    info.get("type", "unknown"),
                    size_str,
                    str(artifact_path)
                )
            console.print(artifact_table)
            console.print()
        
        # Display step progress and artifacts if available
        steps = task_details.get("steps", [])
        if steps:
            console.print("\n[bold]Step Progress & Artifacts:[/bold]")
            for step in steps:
                # Create a panel for each step
                step_content = []
                
                # Add status and duration
                status_color = _get_status_color(step.get("status", "unknown"))
                duration = ""
                if step.get("start_time") and step.get("end_time"):
                    duration = f" (Duration: {step['end_time'] - step['start_time']:.2f}s)"
                
                step_content.append(f"Status: [{status_color}]{step.get('status', 'unknown')}[/]{duration}")
                
                # Add error if present
                if step.get("error"):
                    step_content.append(f"\nError: [red]{step['error']}[/red]")
                
                # Add artifacts if present
                artifacts = step.get("artifacts", {})
                if artifacts:
                    step_content.append("\nArtifacts:")
                    artifact_table = Table(show_header=True, box=None)
                    artifact_table.add_column("Name", style="blue")
                    artifact_table.add_column("Type", style="yellow")
                    artifact_table.add_column("Size", style="green")
                    artifact_table.add_column("Path", style="dim")
                    
                    for name, info in artifacts.items():
                        size = info["size"]
                        # Format size nicely
                        if size < 1024:
                            size_str = f"{size} B"
                        elif size < 1024 * 1024:
                            size_str = f"{size/1024:.1f} KB"
                        else:
                            size_str = f"{size/(1024*1024):.1f} MB"
                            
                        # Get full path for the artifact
                        artifact_path = artifacts_dir / info.get("path", "")
                            
                        artifact_table.add_row(
                            name,
                            info["type"],
                            size_str,
                            str(artifact_path)
                        )
                    step_content.append(artifact_table)
                
                # Create panel with step info
                panel = Panel(
                    "\n".join(str(item) for item in step_content),
                    title=f"[bold]{step['name']}[/bold] ({step['plugin']})",
                    title_align="left",
                    border_style=status_color
                )
                console.print(panel)
        
        # Display artifacts directory with full task ID
        console.print("\n[bold]Artifacts Directory:[/bold]")
        console.print(str(task_manager.get_task_dir(task_details["full_id"])))
        
    except Exception as e:
        console.print(f"[red]Error:[/red] {str(e)}")
        raise typer.Exit(1)

def _get_status_color(status: str) -> str:
    """Get the color for a status value."""
    return {
        "completed": "green",
        "failed": "red",
        "running": "yellow",
        "pending": "blue",
        "created": "white"
    }.get(status, "white") 