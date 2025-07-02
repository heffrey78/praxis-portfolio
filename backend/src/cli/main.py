import asyncio
from typing import Any, Callable, Coroutine, Literal, Optional, cast

import typer
from rich.console import Console

# Import config to ensure .env is loaded
from src import config  # noqa: F401

# Local subcommands that don't require heavy optional dependencies
from src.cli import agent, pipeline, plugin, plugin_dev, task_history
from src.core.logging import setup_logging

# Chat module now uses the OpenAI agents framework. Import it lazily so that
# the CLI can still be used for pipeline and plugin management when those
# packages are not available (as is the case in the CI test environment).

# Define type aliases for the chat functions
InteractiveChatFunc = Callable[
    [Optional[str], Optional[str], str, Literal["stdio", "sse", "streamable-http"]],
    Coroutine[Any, Any, None],
]
OneShotChatFunc = Callable[
    [
        str,
        Optional[str],
        Optional[str],
        str,
        Literal["stdio", "sse", "streamable-http"],
    ],
    Coroutine[Any, Any, None],
]

interactive_chat: Optional[InteractiveChatFunc]
one_shot_chat: Optional[OneShotChatFunc]

try:
    from src.cli.chat_agent import interactive_chat, one_shot_chat  # noqa: WPS433

except Exception:  # noqa: BLE001 – broad but contained  # pragma: no cover
    interactive_chat = None
    one_shot_chat = None

app = typer.Typer(
    help="Praxis - Tools",
    no_args_is_help=False,  # Changed to False so we can handle no commands with callback
)
console = Console()

# Add subcommands
app.add_typer(
    pipeline.app, name="pipeline", help="Manage and run content processing pipelines"
)
app.add_typer(plugin.app, name="plugin", help="Manage and execute individual plugins")
app.add_typer(plugin_dev.app, name="plugin-dev", help="Plugin developer tools")
app.add_typer(task_history.app, name="task_history", help="Manage task history")
app.add_typer(agent.app, name="agent", help="Manage and run AI agents")


def version_callback(value: bool) -> None:
    if value:
        from src import __version__

        console.print(f"Praxis version: {__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    prompt: Optional[str] = typer.Option(
        None, "-p", "--prompt", help="Execute a single prompt and exit (one-shot mode)"
    ),
    provider: Optional[str] = typer.Option(
        None,
        "--provider",
        help="Specify the AI provider for the CLI agent's reasoning (e.g., openai, ollama)",
    ),
    model: Optional[str] = typer.Option(
        None, "--model", help="Specify the model for the CLI agent's reasoning provider"
    ),
    mcp_url: Optional[str] = typer.Option(
        "http://127.0.0.1:8081/mcp",
        "--mcp-url",
        help="URL of the Praxis MCP server.",
        envvar="PRAXIS_MCP_URL",
    ),
    mcp_transport: Optional[str] = typer.Option(
        "sse",
        "--mcp-transport",
        help="Transport protocol for MCP (e.g., sse, streamable-http).",
        envvar="PRAXIS_MCP_TRANSPORT",
    ),
    debug: bool = typer.Option(False, "--debug", help="Enable debug logging"),
    _version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version information and exit",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    """
    Praxis

    A toolkit for processing customizable pipelines.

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
        # Ensure mcp_url has a value (it should always have due to default)
        actual_mcp_url = mcp_url or "http://127.0.0.1:8081/mcp"

        if interactive_chat is None or one_shot_chat is None:
            console.print(
                "[yellow]Chat functionality is not available in this environment.[/yellow]"
            )
            raise typer.Exit(1)

        # Cast transport to proper type
        transport = cast(
            Literal["stdio", "sse", "streamable-http"], mcp_transport or "sse"
        )

        if prompt:
            asyncio.run(
                one_shot_chat(prompt, provider, model, actual_mcp_url, transport)
            )
        else:
            asyncio.run(interactive_chat(provider, model, actual_mcp_url, transport))
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1) from e


if __name__ == "__main__":
    app()
