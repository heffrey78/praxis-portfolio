"""Extension commands for agent session management."""

import asyncio
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from src.cli.agent import (
    app,
    get_agent_executor,
    get_session_manager,
    run_agent_interactive,
)
from src.core.agent_session import SessionState

console = Console()


@app.command(name="list-sessions")
def list_sessions(
    state: Optional[str] = typer.Option(None, help="Filter by state"),
    agent: Optional[str] = typer.Option(None, help="Filter by agent name"),
    interface: Optional[str] = typer.Option(None, help="Filter by interface"),
    limit: int = typer.Option(20, help="Maximum sessions to display"),
) -> None:
    """List all agent sessions."""

    async def _list() -> None:
        session_manager = get_session_manager()

        # Parse state if provided
        state_enum = None
        if state:
            try:
                state_enum = SessionState(state)
            except ValueError:
                console.print(f"[red]Invalid state: {state}[/red]")
                console.print(
                    f"Valid states: {', '.join([s.value for s in SessionState])}"
                )
                return

        sessions = await session_manager.list_sessions(
            state=state_enum,
            agent_name=agent,
            interface=interface,
            limit=limit,
        )

        if not sessions:
            console.print("[yellow]No sessions found[/yellow]")
            return

        table = Table(title="Agent Sessions")
        table.add_column("Session ID", style="cyan", no_wrap=True)
        table.add_column("Agent", style="green")
        table.add_column("State", style="yellow")
        table.add_column("Interface", style="blue")
        table.add_column("Created", style="magenta")
        table.add_column("Updated", style="magenta")

        for session in sessions:
            # Color code states
            state_style = {
                SessionState.ACTIVE: "green",
                SessionState.SUSPENDED: "yellow",
                SessionState.COMPLETED: "blue",
                SessionState.FAILED: "red",
                SessionState.CREATED: "white",
            }.get(session.state, "white")

            table.add_row(
                session.session_id[:8] + "...",
                session.agent_name,
                f"[{state_style}]{session.state.value}[/{state_style}]",
                session.interface,
                session.created_at.strftime("%Y-%m-%d %H:%M"),
                session.updated_at.strftime("%Y-%m-%d %H:%M"),
            )

        console.print(table)
        console.print(
            f"\n[dim]Showing {len(sessions)} of {limit} maximum sessions[/dim]"
        )

    asyncio.run(_list())


@app.command(name="show-session")
def show_session(
    session_id: str = typer.Argument(..., help="Session ID to display"),
    show_checkpoint: bool = typer.Option(
        False, "--checkpoint", help="Show checkpoint data"
    ),
) -> None:
    """Show detailed information about a session."""

    async def _show() -> None:
        session_manager = get_session_manager()
        session = await session_manager.get_session(session_id)

        if not session:
            console.print(f"[red]Session {session_id} not found[/red]")
            return

        console.print("\n[bold]Session Details[/bold]")
        console.print(f"Session ID: [cyan]{session.session_id}[/cyan]")
        console.print(f"Task ID: [cyan]{session.task_id}[/cyan]")
        console.print(f"Agent: [green]{session.agent_name}[/green]")
        console.print(f"Interface: [blue]{session.interface}[/blue]")
        console.print(f"State: [yellow]{session.state.value}[/yellow]")
        console.print(f"Created: {session.created_at}")
        console.print(f"Updated: {session.updated_at}")

        if session.parent_session_id:
            console.print(f"Parent Session: [cyan]{session.parent_session_id}[/cyan]")

        if session.metadata:
            console.print("\n[bold]Metadata:[/bold]")
            import json

            console.print_json(json.dumps(session.metadata))

        if show_checkpoint and session.checkpoint_id:
            console.print("\n[bold]Checkpoint:[/bold]")
            console.print(f"Checkpoint ID: [cyan]{session.checkpoint_id}[/cyan]")

            # Try to load checkpoint data
            checkpoint_file = Path(
                f"./artifacts/agent_checkpoints/{session.checkpoint_id}.json"
            )
            if checkpoint_file.exists():
                with checkpoint_file.open() as f:
                    import json

                    checkpoint_data = json.load(f)
                    console.print(f"Created: {checkpoint_data.get('created_at')}")
                    console.print(f"Reason: {checkpoint_data.get('reason')}")

                    if "conversation_state" in checkpoint_data:
                        state = checkpoint_data["conversation_state"]
                        console.print(f"Turn Count: {state.get('turn_count', 0)}")
                        console.print(
                            f"History Length: {len(state.get('history', []))}"
                        )

    asyncio.run(_show())


@app.command(name="resume")
def resume_session(
    session_id: str = typer.Argument(..., help="Session ID to resume"),
    message: Optional[str] = typer.Option(
        None, "--message", "-m", help="Send a message immediately after resuming"
    ),
) -> None:
    """Resume a suspended agent session."""

    async def _resume() -> None:
        session_manager = get_session_manager()

        # Check if session exists and is suspended
        session = await session_manager.get_session(session_id)
        if not session:
            console.print(f"[red]Session {session_id} not found[/red]")
            raise typer.Exit(1)

        if session.state != SessionState.SUSPENDED:
            console.print(
                f"[yellow]Session is {session.state.value}, not suspended[/yellow]"
            )

            # If active or created, run normally
            if session.state in (SessionState.ACTIVE, SessionState.CREATED):
                await run_agent_interactive(session.agent_name, session_id)
                return
            raise typer.Exit(1)

        console.print(f"[yellow]Resuming session {session_id}...[/yellow]\n")

        # Use unified executor
        executor = get_agent_executor()

        try:
            events_received = False
            message_sent = False

            async for event in executor.execute_interactive(
                agent_name=session.agent_name,
                interface="cli",
                session_id=session_id,
                initial_message=message,
                stream=True,
            ):
                events_received = True

                if event.type == "session_started":
                    data = event.data
                    console.print(
                        f"[green]Session resumed[/green] - "
                        f"Agent: [cyan]{data['agent_name']}[/cyan]"
                    )

                elif event.type == "message":
                    if event.data.get("role") == "assistant":
                        if not message_sent:
                            console.print(
                                "[bold green]Assistant:[/bold green]", end=" "
                            )
                        console.print(event.data.get("content", ""), end="")
                        message_sent = True

                elif event.type == "waiting_for_input":
                    console.print("")  # New line after assistant message
                    # Continue interactive conversation
                    await run_agent_interactive(session.agent_name, session_id)
                    break

                elif event.type == "suspended":
                    console.print(
                        f"\n[yellow]Session suspended:[/yellow] {event.data['reason']}"
                    )

                elif event.type == "completed":
                    console.print("\n[green]Session completed[/green]")

                elif event.type == "error":
                    console.print(f"\n[red]Error:[/red] {event.data['message']}")

            if not events_received:
                console.print("[red]No events received from executor[/red]")

        except Exception as e:
            console.print(f"[red]Error resuming session:[/red] {str(e)}")
            raise typer.Exit(1) from None

    asyncio.run(_resume())
