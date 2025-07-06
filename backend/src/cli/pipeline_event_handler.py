"""CLI event handler for pipeline execution with interactive agent support."""

import asyncio
from datetime import datetime, timezone

# Type imports for dialogue providers
from typing import Any, Dict, Optional, Protocol

from rich.console import Console
from rich.panel import Panel

from src.cli.simple_multiline_input import SimpleMultilineInput
from src.core.pipeline_events import (
    AgentInteractionEvent,
    EventType,
    PipelineEvent,
    PipelineEventHandler,
)
from src.services.agent_service import AgentService


class DialogueProviderProtocol(Protocol):
    """Protocol for dialogue providers."""

    def get_next_response(self) -> str:
        """Get the next response."""
        ...

    def has_responses(self) -> bool:
        """Check if more responses are available."""
        ...

    def update_conversation(self, message: Dict[str, str]) -> None:
        """Update conversation history (optional method)."""
        ...


console = Console()


class CLIPipelineEventHandler(PipelineEventHandler):
    """CLI handler for pipeline events with beautiful terminal UI."""

    def __init__(self) -> None:
        self._current_spinner = None
        self._live = None
        self._agent_services: Dict[str, AgentService] = {}
        self._input_event = asyncio.Event()
        self._user_input: Optional[str] = None
        self._multiline_input = SimpleMultilineInput(console)
        self._dialogue_provider: Optional[DialogueProviderProtocol] = None

    async def handle_event(self, event: PipelineEvent) -> Optional[Any]:
        """Handle pipeline events with rich terminal output."""

        if event.type == EventType.PIPELINE_STARTED:
            console.print(
                f"\n[bold]🚀 Pipeline Started[/bold]: {event.data.get('pipeline_name', 'Unknown')}"
            )
            console.print(f"[dim]Task ID: {event.task_id}[/dim]\n")

        elif event.type == EventType.STEP_STARTED:
            step_name = event.data.get("step_name", "Unknown")
            self._show_step_progress(step_name, "RUNNING", "blue")

        elif event.type == EventType.STEP_COMPLETED:
            step_name = event.data.get("step_name", "Unknown")
            duration = event.data.get("duration", 0)
            message = event.data.get("message", "")
            self._show_step_progress(step_name, "COMPLETED", "green", duration)
            if message:
                console.print(f"  [dim]{message}[/dim]")

        elif event.type == EventType.STEP_FAILED:
            step_name = event.data.get("step_name", "Unknown")
            error = event.data.get("error", "Unknown error")
            self._show_step_progress(step_name, "FAILED", "red")
            console.print(f"  [red]Error: {error}[/red]")

        elif event.type == EventType.STEP_SUSPENDED:
            step_name = event.data.get("step_name", "Unknown")
            reason = event.data.get("reason", "User input required")
            self._show_step_progress(step_name, "SUSPENDED", "yellow")
            console.print(f"  [yellow]{reason}[/yellow]")

        elif event.type == EventType.AGENT_MESSAGE:
            if isinstance(event, AgentInteractionEvent):
                await self._handle_agent_message(event)

        elif event.type == EventType.USER_INPUT_REQUIRED:
            # Signal that we're ready for input
            if isinstance(event, AgentInteractionEvent):
                return await self.wait_for_user_input(event)

        elif event.type == EventType.PIPELINE_COMPLETED:
            console.print(
                "\n[bold green]✅ Pipeline Completed Successfully![/bold green]"
            )
            artifacts = event.data.get("artifacts", [])
            if artifacts:
                console.print("\n[bold]📁 Artifacts:[/bold]")
                for artifact in artifacts:
                    console.print(f"  • {artifact}")

        elif event.type == EventType.PIPELINE_FAILED:
            console.print(
                f"\n[bold red]❌ Pipeline Failed: {event.data.get('error', 'Unknown error')}[/bold red]"
            )

            # Show traceback if available (in debug mode)
            if "traceback" in event.data:
                console.print("\n[red]Full traceback:[/red]")
                console.print(event.data["traceback"])

        return None

    async def wait_for_user_input(self, event: AgentInteractionEvent) -> str:
        """Interactive input collection for agent conversations."""
        # If dialogue provider is set, use automated responses
        if self._dialogue_provider and self._dialogue_provider.has_responses():
            return self._dialogue_provider.get_next_response()

        # Otherwise, use simple multiline input handler with validation
        while True:
            user_input = self._multiline_input.get_input()

            if user_input is None:
                # User cancelled
                return "/cancel"

            # Validate input - check for empty or whitespace-only input
            if user_input.strip():
                return user_input

            # Empty input - show helpful message and re-prompt
            console.print(
                "[yellow]Please enter a response (input cannot be empty)[/yellow]"
            )
            console.print()

    def set_dialogue_provider(
        self, provider: Optional[DialogueProviderProtocol]
    ) -> None:
        """Set the dialogue provider for automated responses.

        Args:
            provider: DialogueProvider instance or None to disable
        """
        self._dialogue_provider = provider

    def get_dialogue_provider(self) -> Optional[DialogueProviderProtocol]:
        """Get the current dialogue provider.

        Returns:
            Current dialogue provider or None
        """
        return self._dialogue_provider

    def _show_step_progress(
        self, step_name: str, status: str, color: str, duration: Optional[float] = None
    ) -> None:
        """Display step progress with formatting."""
        status_icons = {
            "RUNNING": "⚡",
            "COMPLETED": "✅",
            "FAILED": "❌",
            "SUSPENDED": "⏸️",
        }

        icon = status_icons.get(status, "•")
        status_text = f"[{color}]{status}[/{color}]"

        if duration:
            console.print(f"{icon} {step_name}: {status_text} ({duration:.2f}s)")
        else:
            console.print(f"{icon} {step_name}: {status_text}")

    async def _handle_agent_message(self, event: AgentInteractionEvent) -> None:
        """Handle agent message display."""
        if event.message:
            # Update LLM dialogue provider if it exists
            if self._dialogue_provider and hasattr(
                self._dialogue_provider, "update_conversation"
            ):
                self._dialogue_provider.update_conversation(
                    {"role": "assistant", "content": event.message}
                )
            # Check if it's the initial greeting
            if event.metadata and event.metadata.get("is_greeting"):
                # Display beautiful agent session panel
                model_text = (
                    f"Model: [cyan]{event.agent_model}[/cyan]\n"
                    if event.agent_model
                    else ""
                )
                welcome_text = f"""
[bold]Interactive Agent Session[/bold]

Agent: [cyan]{event.agent_name}[/cyan]
{model_text}Session: [cyan]{event.session_id}[/cyan]
Step: [cyan]{event.step_name}[/cyan]

Chat with the agent to complete the required task.
The agent will signal when ready to continue the pipeline.

Commands:
• [cyan]/cancel[/cyan] - Cancel the pipeline
• [cyan]Ctrl+C[/cyan] - Interrupt current input
• [cyan]Ctrl+D[/cyan] - Exit session
                """
                console.print("\n" + "─" * 80)
                console.print(
                    Panel(welcome_text.strip(), title=f"🤖 {event.agent_name}")
                )
                console.print("\n[bold cyan]Assistant[/bold cyan]:")
                console.print(event.message)
                console.print()  # Add extra spacing after assistant message
            else:
                # Regular agent message with better spacing
                console.print("\n[bold cyan]Assistant[/bold cyan]:")
                # Handle multiline assistant messages nicely
                for line in event.message.split("\n"):
                    console.print(line)
                console.print()  # Add extra spacing after assistant message

    async def start_interactive_session(
        self,
        event: AgentInteractionEvent,
        agent_service: AgentService,
        initial_greeting: Optional[str] = None,
    ) -> None:
        """Start an interactive agent session."""
        # Store agent service for this session
        self._agent_services[event.session_id] = agent_service

        # Only send greeting if one is provided
        if initial_greeting:
            greeting_event = AgentInteractionEvent(
                type=EventType.AGENT_MESSAGE,
                pipeline_id=event.pipeline_id,
                task_id=event.task_id,
                timestamp=datetime.now(timezone.utc).timestamp(),
                session_id=event.session_id,
                agent_name=event.agent_name,
                step_name=event.step_name,
                message=initial_greeting,
                metadata={"is_greeting": True},
                data={},
                agent_model=event.agent_model,
            )
            await self.handle_event(greeting_event)
        else:
            # No greeting - just show the session panel
            model_text = (
                f"Model: [cyan]{event.agent_model}[/cyan]\n"
                if event.agent_model
                else ""
            )
            welcome_text = f"""
[bold]Interactive Agent Session[/bold]

Agent: [cyan]{event.agent_name}[/cyan]
{model_text}Session: [cyan]{event.session_id}[/cyan]
Step: [cyan]{event.step_name}[/cyan]

Chat with the agent to complete the required task.
The agent will signal when ready to continue the pipeline.

Commands:
• [cyan]/cancel[/cyan] - Cancel the pipeline
• [cyan]Ctrl+C[/cyan] - Interrupt current input
• [cyan]Ctrl+D[/cyan] - Exit session
            """
            console.print("\n" + "─" * 80)
            console.print(Panel(welcome_text.strip(), title=f"🤖 {event.agent_name}"))
            # No assistant message - user input prompt will appear immediately

    def cleanup(self) -> None:
        """Cleanup resources."""
        self._agent_services.clear()
        if self._live:
            self._live.stop()
