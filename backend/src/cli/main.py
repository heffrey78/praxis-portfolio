import typer
import asyncio
from typing import Optional
from rich.console import Console
from src.cli import pipeline
from src.cli import dynamic
from src.cli import plugin
from src.cli import task_history
from src.cli import agent
from src.cli.chat import interactive_chat, one_shot_chat
from src.core.logging import setup_logging

app = typer.Typer(
    help="Praxis - Tools",
    no_args_is_help=False  # Changed to False so we can handle no commands with callback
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
app.add_typer(
    plugin.app,
    name="plugin",
    help="Manage and execute individual plugins"
)
app.add_typer(
    task_history.app,
    name="task_history",
    help="Manage task history"
)
app.add_typer(
    agent.app,
    name="agent",
    help="Manage and run AI agents"
)

def version_callback(value: bool):
    if value:
        from src import __version__
        console.print(f"Praxis version: {__version__}")
        raise typer.Exit()

@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    prompt: Optional[str] = typer.Option(
        None, "-p", "--prompt",
        help="Execute a single prompt and exit (one-shot mode)"
    ),
    provider: Optional[str] = typer.Option(
        None, "--provider",
        help="Specify the AI provider for the CLI agent's reasoning (e.g., openai, ollama)"
    ),
    model: Optional[str] = typer.Option(
        None, "--model",
        help="Specify the model for the CLI agent's reasoning provider"
    ),
    mcp_url: Optional[str] = typer.Option(
        "http://127.0.0.1:8081/mcp", "--mcp-url",
        help="URL of the Praxis MCP server.",
        envvar="PRAXIS_MCP_URL"
    ),
    mcp_transport: Optional[str] = typer.Option(
        "sse", "--mcp-transport",
        help="Transport protocol for MCP (e.g., sse, streamable-http).",
        envvar="PRAXIS_MCP_TRANSPORT"
    ),
    debug: bool = typer.Option(
        False, "--debug",
        help="Enable debug logging"
    ),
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
    
    When called without a subcommand, starts an interactive AI chat session.
    Use -p/--prompt for one-shot interactions with the AI.
    """
    # Configure logging
    setup_logging(debug)
    
    # If a subcommand was invoked, don't run chat
    if ctx.invoked_subcommand is not None:
        return
    
    # Run chat functionality
    try:
        if prompt:
            # One-shot mode
            asyncio.run(one_shot_chat(prompt, provider, model, mcp_url, mcp_transport))
        else:
            # Interactive mode
            asyncio.run(interactive_chat(provider, model, mcp_url, mcp_transport))
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app() 