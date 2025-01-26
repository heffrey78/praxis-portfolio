import typer
from rich.console import Console
from avct.cli import pipeline
from avct.cli import dynamic

app = typer.Typer(
    help="AVCT - Audio/Video Content Tools",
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
        from avct import __version__
        console.print(f"AVCT version: {__version__}")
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
    AVCT - Audio/Video Content Tools
    
    A toolkit for processing audio and video content through customizable pipelines.
    """
    pass

if __name__ == "__main__":
    app() 