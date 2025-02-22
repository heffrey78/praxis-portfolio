import typer
from rich.console import Console
from src.cli import pipeline
from src.cli import dynamic

app = typer.Typer(
    help="Praxis - Audio/Video Content Tools",
    no_args_is_help=True
)
console = Console()

# Add subcommands
app.add_typer(
    pipeline.app,
    name="pipeline",
    help="Manage and run content processing pipelines"
)
app.add_typer(
    dynamic.app,
    name="dynamic",
    help="Generate dynamic pipelines based on input/output types"
)

def version_callback(value: bool):
    if value:
        from src import __version__
        console.print(f"Praxis version: {__version__}")
        raise typer.Exit()

@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", "-v",
        help="Show version information and exit",
        callback=version_callback,
        is_eager=True
    )
):
    """
    Praxis - Audio/Video Content Tools
    
    A toolkit for processing audio and video content through customizable pipelines.
    """
    pass

if __name__ == "__main__":
    app() 