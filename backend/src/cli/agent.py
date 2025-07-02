"""Agent management commands."""

import asyncio
import contextlib
import uuid
from pathlib import Path
from typing import List, Optional

import questionary
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.cli.simple_multiline_input import SimpleMultilineInput
from src.cli.utils import add_debug_option, logger
from src.core.agent_plugin_executor import AgentPluginExecutor
from src.core.agent_session import AgentSessionManager
from src.core.task_manager import TaskManager
from src.services.agent_service import AgentService

app = typer.Typer(help="Agent management commands")
console = Console()

# Add debug option to app
add_debug_option(app)


def get_session_manager() -> AgentSessionManager:
    """Get session manager instance."""
    storage_dir = Path("./artifacts")
    task_manager = TaskManager("./artifacts")
    return AgentSessionManager(storage_dir, task_manager)


def get_agent_executor() -> AgentPluginExecutor:
    """Get agent executor instance."""
    session_manager = get_session_manager()
    agent_service = AgentService(
        agent_name="default",
        agents_base_path=Path("agent_configs"),
        history_storage="memory",
    )
    return AgentPluginExecutor(session_manager, agent_service)


@app.callback(invoke_without_command=True)
def agent_callback(ctx: typer.Context) -> None:
    """Show interactive selection menu when no command is provided."""
    if ctx.invoked_subcommand is None:
        # Run interactive agent selection
        try:
            agent_name = select_agent()
            if not agent_name:
                console.print("[red]No agent selected[/red]")
                raise typer.Exit(1)

            # Run the selected agent interactively
            # Note: When using callback without subcommand, we don't have access to session_id
            # Users should use `praxis agent run <name> --session-id <id>` to continue sessions
            asyncio.run(run_agent_interactive(agent_name))

        except Exception as e:
            console.print(f"[red]Error:[/red] {str(e)}")
            raise typer.Exit(1) from None


def get_available_agents() -> List[tuple[str, str]]:
    """Get list of available agents with their descriptions."""
    agents_dir = Path("agent_configs")
    available_agents: List[tuple[str, str]] = []

    if not agents_dir.exists():
        return available_agents

    for agent_dir in agents_dir.iterdir():
        if agent_dir.is_dir():
            config_file = agent_dir / "agent_config.yaml"
            if config_file.exists():
                # For now, just use the directory name as description
                # Could parse the config to get more detailed info
                available_agents.append(
                    (agent_dir.name, f"Agent configuration in {agent_dir.name}")
                )

    return available_agents


def select_agent() -> Optional[str]:
    """Interactive agent selection."""
    available_agents = get_available_agents()

    if not available_agents:
        console.print("[red]No agents found in the agents directory[/red]")
        console.print(
            "[yellow]Tip: Create agent configurations in the 'agents' directory[/yellow]"
        )
        return None

    if len(available_agents) == 1:
        agent_name = available_agents[0][0]
        console.print(f"[green]Using the only available agent: {agent_name}[/green]")
        return agent_name

    # Multiple agents available, show selection
    choices = [f"{name} - {desc}" for name, desc in available_agents]

    try:
        selection = questionary.select(
            "Select an agent to run:",
            choices=choices,
            style=questionary.Style(
                [
                    ("question", "bold"),
                    ("selected", "fg:#00aa00 bold"),
                    ("pointer", "fg:#00aa00 bold"),
                    ("highlighted", "fg:#00aa00"),
                ]
            ),
        ).ask()

        if selection:
            # Extract agent name from selection
            agent_name = selection.split(" - ")[0]
            return agent_name
        return None
    except KeyboardInterrupt:
        console.print("\n[yellow]Selection cancelled[/yellow]")
        return None


async def run_agent_interactive(
    agent_name: str, session_id: Optional[str] = None
) -> None:
    """Run an agent in interactive mode."""
    console.print(f"\n[bold]Starting agent: {agent_name}[/bold]")

    agent_service = None
    try:
        # Initialize the agent service
        agent_service = AgentService(
            agent_name=agent_name,
            agents_base_path=Path("agent_configs"),
            history_storage="file",
            enable_mlflow=True,
        )

        # Use provided session ID or generate new one
        if not session_id:
            session_id = str(uuid.uuid4())
            console.print(f"[yellow]Creating new session: {session_id}[/yellow]")
        else:
            console.print(f"[yellow]Continuing session: {session_id}[/yellow]")

        # Get available agents
        available_agents = await agent_service.list_agents()

        # Show welcome message
        welcome_text = f"""
[bold]Welcome to Praxis Agent: {agent_name}![/bold]

Session ID: [cyan]{session_id}[/cyan]
Available agents: [cyan]{', '.join(available_agents)}[/cyan]

Type your message to interact with the agent.
Type [cyan]/help[/cyan] for commands or [cyan]/bye[/cyan] to exit.
Press [cyan]Ctrl+C[/cyan] to interrupt, [cyan]Ctrl+D[/cyan] to exit.
        """
        console.print(Panel(welcome_text.strip(), title=f"Agent: {agent_name}"))

        # Create multiline input handler
        multiline_input = SimpleMultilineInput(console)

        while True:
            try:
                user_input = multiline_input.get_input()
                if user_input is None:  # User cancelled
                    console.print("[yellow]Goodbye![/yellow]")
                    break
                if not user_input.strip():
                    continue

                if user_input.startswith("/"):
                    command = user_input.lower().strip()
                    if command in ["/bye", "/exit"]:
                        console.print("[yellow]Goodbye![/yellow]")
                        break
                    if command == "/help":
                        show_agent_help()
                        continue
                    if command == "/status":
                        await show_agent_status(agent_service, session_id)
                        continue
                    if command == "/agents":
                        agents = await agent_service.list_agents()
                        console.print(
                            f"[cyan]Available agents:[/cyan] {', '.join(agents)}"
                        )
                        continue
                    console.print(f"[red]Unknown command: {command}[/red]")
                    console.print("Type [cyan]/help[/cyan] for available commands.")
                    continue

                # Send message to agent
                response = await agent_service.run_conversation(
                    session_id=session_id,
                    user_message=user_input,
                    stream=False,  # For now, keep it simple without streaming
                )

                # Display response with better formatting
                console.print("\n[bold cyan]Assistant:[/bold cyan]")
                # Handle multiline responses nicely
                for line in str(response).split("\n"):
                    console.print(line)
                console.print()  # Add extra spacing after assistant message

            except KeyboardInterrupt:
                console.print("\n[yellow]Use /bye or /exit to quit.[/yellow]")
                continue
            except EOFError:
                console.print("\n[yellow]Goodbye![/yellow]")
                break

    except Exception as e:
        logger.error(f"Error running agent {agent_name}: {e}", exc_info=True)
        console.print(f"[red]Error running agent: {e}[/red]")
        raise typer.Exit(1) from None
    finally:
        # Cleanup
        try:
            if agent_service:
                await agent_service.cleanup()
        except Exception as cleanup_error:
            logger.error(f"Error during cleanup: {cleanup_error}")


def show_agent_help() -> None:
    """Show help for agent commands."""
    help_text = """
[bold]Available Commands:[/bold]

/help    - Show this help message
/status  - Show current agent session status
/agents  - List available agents in this configuration
/bye     - Exit the agent session
/exit    - Exit the agent session

[dim]You can also press Ctrl+C to interrupt or Ctrl+D to exit.[/dim]
    """
    console.print(Panel(help_text.strip(), title="Agent Help"))


async def show_agent_status(agent_service: AgentService, session_id: str) -> None:
    """Show agent status information."""
    available_agents = await agent_service.list_agents()
    status_text = f"""
[bold]Agent Session Status:[/bold]

Agent Configuration: {agent_service.agent_name}
Session ID: {session_id}
Available Agents: {', '.join(available_agents)}
Default Agent: {agent_service.default_agent_name}
History Storage: {type(agent_service.history_manager).__name__}
    """
    console.print(Panel(status_text.strip(), title="Agent Status"))


@app.command(name="list")
def list_agents() -> None:
    """List all available agent configurations."""
    available_agents = get_available_agents()

    if not available_agents:
        console.print("[red]No agents found in the agents directory[/red]")
        console.print(
            "[yellow]Tip: Create agent configurations in the 'agents' directory[/yellow]"
        )
        return

    table = Table(show_header=True, title="Available Agents")
    table.add_column("Name", style="green", no_wrap=True)
    table.add_column("Description", style="blue")
    table.add_column("Configuration Path", style="yellow")

    for name, description in sorted(available_agents):
        config_path = f"agent_configs/{name}/agent_config.yaml"
        table.add_row(name, description, config_path)

    console.print(table)
    console.print("\nTip: Use 'praxis agent run <name>' to run a specific agent")


@app.command(name="run")
def run_agent(
    agent_name: Optional[str] = typer.Argument(
        None,
        help="Name of the agent to run. If not provided, shows an interactive selection menu.",
    ),
    message: Optional[str] = typer.Option(
        None,
        "--message",
        "-m",
        help="Send a single message to the agent and exit (one-shot mode)",
    ),
    session_id: Optional[str] = typer.Option(
        None,
        "--session-id",
        "-s",
        help="Use a specific session ID (useful for continuing conversations)",
    ),
) -> None:
    """
    Run an agent interactively or with a single message.

    Examples:

    Interactive mode:
        $ praxis agent run k0rdent

    One-shot mode:
        $ praxis agent run k0rdent --message "Deploy a new cluster"

    Continue a session:
        $ praxis agent run k0rdent --session-id abc123 --message "Check status"
    """
    try:
        # Select agent if not provided
        if not agent_name:
            agent_name = select_agent()
            if not agent_name:
                console.print("[red]No agent selected[/red]")
                raise typer.Exit(1)

        # Validate agent exists
        available_agents = get_available_agents()
        agent_names = [name for name, _ in available_agents]

        if agent_name not in agent_names:
            console.print(f"[red]Agent '{agent_name}' not found[/red]")
            console.print(
                f"[yellow]Available agents:[/yellow] {', '.join(agent_names)}"
            )
            raise typer.Exit(1)

        if message:
            # One-shot mode
            asyncio.run(run_agent_oneshot(agent_name, message, session_id))
        else:
            # Interactive mode - pass session_id if provided
            asyncio.run(run_agent_interactive(agent_name, session_id))

    except Exception as e:
        console.print(f"[red]Error:[/red] {str(e)}")
        raise typer.Exit(1) from None


async def run_agent_oneshot(
    agent_name: str, message: str, session_id: Optional[str] = None
) -> None:
    """Run an agent with a single message."""
    agent_service = None
    try:
        # Initialize the agent service
        agent_service = AgentService(
            agent_name=agent_name,
            agents_base_path=Path("agent_configs"),
            history_storage="file",
            enable_mlflow=True,
        )

        # Use provided session ID or generate new one
        if not session_id:
            session_id = str(uuid.uuid4())

        # Show the user's message with > prompt style
        console.print(f"\n[dim]>[/dim] {message}\n")

        # Send message to agent
        response = await agent_service.run_conversation(
            session_id=session_id, user_message=message, stream=False
        )

        # Display response with better formatting
        console.print("[bold cyan]Assistant:[/bold cyan]")
        # Handle multiline responses nicely
        for line in str(response).split("\n"):
            console.print(line)

    except Exception as e:
        logger.error(f"Error in one-shot agent run: {e}", exc_info=True)
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1) from None
    finally:
        # Cleanup
        try:
            if agent_service:
                await agent_service.cleanup()
        except Exception as cleanup_error:
            logger.error(f"Error during cleanup: {cleanup_error}")


@app.command(name="show")
def show_agent(
    agent_name: str = typer.Argument(..., help="Name of the agent to show details for"),
) -> None:
    """Show detailed information about an agent configuration."""
    asyncio.run(_show_agent_async(agent_name))


async def _show_agent_async(agent_name: str) -> None:
    """Async implementation of show_agent."""
    agent_service = None
    try:
        # Validate agent exists
        available_agents = get_available_agents()
        agent_names = [name for name, _ in available_agents]

        if agent_name not in agent_names:
            console.print(f"[red]Agent '{agent_name}' not found[/red]")
            console.print(
                f"[yellow]Available agents:[/yellow] {', '.join(agent_names)}"
            )
            raise typer.Exit(1)

        # Load and display agent configuration
        agent_service = AgentService(
            agent_name=agent_name,
            agents_base_path=Path("agent_configs"),
            history_storage="file",
            enable_mlflow=False,  # Don't need MLflow for just showing config
        )

        console.print(f"\n[bold]{agent_name}[/bold]")
        console.print(
            f"\n[bold]Configuration Path:[/bold] agent_configs/{agent_name}/agent_config.yaml"
        )
        console.print(f"[bold]Default Agent:[/bold] {agent_service.default_agent_name}")

        # Get available agents
        agent_list = await agent_service.list_agents()
        console.print(f"[bold]Available Agents:[/bold] {', '.join(agent_list)}")

        # Show MCP servers if any
        mcp_servers = agent_service.config.get("mcp_servers", {})
        if mcp_servers:
            console.print("\n[bold]MCP Servers:[/bold]")
            for name, config in mcp_servers.items():
                console.print(
                    f"  - {name}: {config.get('url', 'N/A')} ({config.get('type', 'unknown')})"
                )

        console.print(
            f"\n[bold]History Storage:[/bold] {type(agent_service.history_manager).__name__}"
        )

    except Exception as e:
        console.print(f"[red]Error showing agent: {e}[/red]")
        raise typer.Exit(1) from None
    finally:
        # Cleanup
        try:
            if agent_service:
                await agent_service.cleanup()
        except Exception as cleanup_error:
            logger.error(f"Error during cleanup: {cleanup_error}")


# Import session management commands
with contextlib.suppress(ImportError):
    from src.cli import agent_extensions  # noqa: F401
