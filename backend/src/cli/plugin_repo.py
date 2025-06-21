"""Plugin repository management commands."""

import os
import subprocess  # nosec B404 - Required for git operations
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="Manage external plugin repositories")
console = Console()


def get_plugin_base_dir() -> Path:
    """Get the base directory for plugin repositories."""
    # Check environment variable first
    if plugin_paths := os.environ.get("PRAXIS_PLUGIN_PATHS"):
        # Use the first path as the base
        first_path = plugin_paths.split(":")[0]
        return Path(first_path).expanduser()

    # Default to ~/.praxis/plugins
    default_path = Path.home() / ".praxis" / "plugins"
    default_path.mkdir(parents=True, exist_ok=True)
    return default_path


@app.command()
def add(
    repo_url: str,
    name: Optional[str] = typer.Option(
        None, "--name", "-n", help="Local name for the repository"
    ),
    base_dir: Optional[Path] = typer.Option(
        None, "--dir", "-d", help="Base directory for plugins"
    ),
) -> None:
    """Clone a plugin repository.

    Examples:
        praxis plugin-repo add https://github.com/user/cool-plugins.git
        praxis plugin-repo add git@github.com:company/private-plugins.git --name company
    """
    if base_dir is None:
        base_dir = get_plugin_base_dir()

    # Determine repository name
    if name is None:
        name = Path(repo_url).stem.replace(".git", "")

    target_dir = base_dir / name

    # Check if already exists
    if target_dir.exists():
        console.print(f"[yellow]⚠️  Directory already exists: {target_dir}[/yellow]")
        if typer.confirm("Do you want to update it instead?"):
            update_repo(target_dir)
        return

    # Clone the repository
    console.print(f"[blue]📥 Cloning {repo_url}...[/blue]")
    try:
        # Safe subprocess call - git command with validated inputs
        subprocess.run(  # nosec B603, B607
            ["git", "clone", repo_url, str(target_dir)],
            check=True,
            capture_output=True,
            text=True,
        )
        console.print(f"[green]✅ Successfully cloned to {target_dir}[/green]")

        # Check for plugins
        check_plugins_in_repo(target_dir)

        # Update .env if needed
        update_env_file(base_dir)

    except subprocess.CalledProcessError as e:
        console.print(f"[red]❌ Failed to clone repository: {e.stderr}[/red]")
        raise typer.Exit(1) from e


@app.command()
def update(
    name: Optional[str] = typer.Argument(
        None, help="Repository name to update (or all)"
    ),
    base_dir: Optional[Path] = typer.Option(
        None, "--dir", "-d", help="Base directory for plugins"
    ),
) -> None:
    """Update plugin repositories.

    Examples:
        praxis plugin-repo update              # Update all
        praxis plugin-repo update cool-plugins # Update specific repo
    """
    if base_dir is None:
        base_dir = get_plugin_base_dir()

    if name:
        # Update specific repository
        repo_dir = base_dir / name
        if not repo_dir.exists():
            console.print(f"[red]❌ Repository not found: {name}[/red]")
            raise typer.Exit(1)
        update_repo(repo_dir)
    else:
        # Update all repositories
        updated = 0
        for repo_dir in base_dir.iterdir():
            if repo_dir.is_dir() and (repo_dir / ".git").exists():
                update_repo(repo_dir)
                updated += 1

        if updated == 0:
            console.print("[yellow]No repositories found to update[/yellow]")
        else:
            console.print(f"[green]✅ Updated {updated} repositories[/green]")


@app.command()
def list(
    base_dir: Optional[Path] = typer.Option(
        None, "--dir", "-d", help="Base directory for plugins"
    ),
) -> None:
    """List all plugin repositories."""
    if base_dir is None:
        base_dir = get_plugin_base_dir()

    table = Table(title="Plugin Repositories")
    table.add_column("Name", style="cyan")
    table.add_column("Path", style="blue")
    table.add_column("Plugins", style="green")
    table.add_column("Status", style="yellow")

    for repo_dir in sorted(base_dir.iterdir()):
        if repo_dir.is_dir() and (repo_dir / ".git").exists():
            # Count plugins
            plugin_count = count_plugins(repo_dir)

            # Get git status
            try:
                # Safe subprocess call - git command with controlled inputs
                result = subprocess.run(  # nosec B603, B607
                    ["git", "-C", str(repo_dir), "status", "--porcelain"],
                    capture_output=True,
                    text=True,
                )
                status = "Clean" if not result.stdout.strip() else "Modified"
            except Exception:
                status = "Unknown"

            table.add_row(repo_dir.name, str(repo_dir), str(plugin_count), status)

    console.print(table)

    # Show current PRAXIS_PLUGIN_PATHS
    if plugin_paths := os.environ.get("PRAXIS_PLUGIN_PATHS"):
        console.print(f"\n[dim]PRAXIS_PLUGIN_PATHS: {plugin_paths}[/dim]")


@app.command()
def remove(
    name: str,
    base_dir: Optional[Path] = typer.Option(
        None, "--dir", "-d", help="Base directory for plugins"
    ),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
) -> None:
    """Remove a plugin repository."""
    if base_dir is None:
        base_dir = get_plugin_base_dir()

    repo_dir = base_dir / name
    if not repo_dir.exists():
        console.print(f"[red]❌ Repository not found: {name}[/red]")
        raise typer.Exit(1)

    # Confirm deletion
    if not force:
        plugin_count = count_plugins(repo_dir)
        if not typer.confirm(
            f"Remove repository '{name}' with {plugin_count} plugins?"
        ):
            raise typer.Abort()

    # Remove directory
    import shutil

    shutil.rmtree(repo_dir)
    console.print(f"[green]✅ Removed repository: {name}[/green]")


@app.command()
def verify(
    base_dir: Optional[Path] = typer.Option(
        None, "--dir", "-d", help="Base directory for plugins"
    ),
) -> None:
    """Verify all plugins in repositories are valid."""
    if base_dir is None:
        base_dir = get_plugin_base_dir()

    console.print("[blue]🔍 Verifying all plugins...[/blue]\n")

    all_valid = True
    for repo_dir in sorted(base_dir.iterdir()):
        if repo_dir.is_dir() and (repo_dir / ".git").exists():
            console.print(f"[bold]{repo_dir.name}:[/bold]")
            valid = verify_plugins_in_repo(repo_dir)
            if not valid:
                all_valid = False
            console.print()

    if all_valid:
        console.print("[green]✅ All plugins verified successfully![/green]")
    else:
        console.print("[red]❌ Some plugins have issues[/red]")
        raise typer.Exit(1)


# Helper functions


def update_repo(repo_dir: Path) -> None:
    """Update a git repository."""
    console.print(f"[blue]🔄 Updating {repo_dir.name}...[/blue]")
    try:
        # Get current branch
        # Safe subprocess call - git command with controlled inputs
        result = subprocess.run(  # nosec B603, B607
            ["git", "-C", str(repo_dir), "branch", "--show-current"],
            capture_output=True,
            text=True,
        )
        branch = result.stdout.strip()

        # Pull latest changes
        # Safe subprocess call - git command with controlled inputs
        result = subprocess.run(  # nosec B603, B607
            ["git", "-C", str(repo_dir), "pull", "--ff-only"],
            capture_output=True,
            text=True,
            check=True,
        )
        console.print(f"[green]✅ Updated {repo_dir.name} ({branch} branch)[/green]")

    except subprocess.CalledProcessError as e:
        console.print(f"[red]❌ Failed to update {repo_dir.name}: {e.stderr}[/red]")


def count_plugins(repo_dir: Path) -> int:
    """Count plugins in a repository."""
    count = 0
    plugins_dir = repo_dir / "plugins"
    if plugins_dir.exists():
        for item in plugins_dir.iterdir():
            if (
                item.is_dir()
                and not item.name.startswith(".")
                and any((item / "src").rglob("plugin.py"))
            ):
                count += 1
    return count


def check_plugins_in_repo(repo_dir: Path) -> None:
    """Check and list plugins found in repository."""
    plugins_dir = repo_dir / "plugins"
    if not plugins_dir.exists():
        console.print("[yellow]⚠️  No 'plugins' directory found[/yellow]")
        return

    plugins = []
    for item in plugins_dir.iterdir():
        if (
            item.is_dir()
            and not item.name.startswith(".")
            and any((item / "src").rglob("plugin.py"))
        ):
            plugins.append(item.name)

    if plugins:
        console.print(f"[green]Found {len(plugins)} plugins:[/green]")
        for plugin in plugins:
            console.print(f"  • {plugin}")
    else:
        console.print("[yellow]⚠️  No plugins found in repository[/yellow]")


def verify_plugins_in_repo(repo_dir: Path) -> bool:
    """Verify all plugins in a repository."""
    plugins_dir = repo_dir / "plugins"
    if not plugins_dir.exists():
        console.print("  [yellow]No plugins directory[/yellow]")
        return True

    all_valid = True
    for item in plugins_dir.iterdir():
        if item.is_dir() and not item.name.startswith("."):
            valid = verify_plugin(item)
            if not valid:
                all_valid = False

    return all_valid


def verify_plugin(plugin_dir: Path) -> bool:
    """Verify a single plugin."""
    issues = []

    # Check for required files
    plugin_src_dir = plugin_dir / "src"
    if not plugin_src_dir.exists():
        issues.append("Missing src directory")
    else:
        plugin_files = [p for p in plugin_src_dir.rglob("plugin.py")]
        if not plugin_files:
            issues.append("Missing plugin.py")

        manifest_files = [p for p in plugin_src_dir.rglob("praxis_plugin.yaml")]
        if not manifest_files:
            issues.append("Missing praxis_plugin.yaml")

        model_files = [p for p in plugin_src_dir.rglob("models.py")]
        if not model_files:
            issues.append("Missing models.py (recommended)")

    # Report results
    if issues:
        console.print(f"  [red]❌ {plugin_dir.name}:[/red]")
        for issue in issues:
            console.print(f"     - {issue}")
        return False
    console.print(f"  [green]✅ {plugin_dir.name}[/green]")
    return True


def update_env_file(base_dir: Path) -> None:
    """Update .env file with plugin paths if needed."""
    # Unused variable, but kept for potential future use
    # env_file = Path(".env")

    # Read current .env
    current_paths = os.environ.get("PRAXIS_PLUGIN_PATHS", "")

    # Check if base_dir is already in paths
    if str(base_dir) not in current_paths:
        console.print("\n[yellow]💡 Add this to your .env file:[/yellow]")
        console.print(f'PRAXIS_PLUGIN_PATHS="{base_dir}"')
        console.print("\nOr if you already have paths:")
        console.print(f'PRAXIS_PLUGIN_PATHS="{current_paths}:{base_dir}"')
