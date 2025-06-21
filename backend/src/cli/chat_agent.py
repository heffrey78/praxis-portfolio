"""Chat functionality using OpenAI agents framework."""

import logging
import os
import uuid
from typing import Any, Dict, List, Literal, Optional

import typer
from agents import set_default_openai_api
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from src.services.agent_service import AgentService

logger = logging.getLogger("praxis")
console = Console()


# Common error message function
def print_mcp_connection_error(mcp_url: Optional[str], error_detail: Any) -> None:
    console.print(
        f'[bold red]Error: Could not connect to the Praxis MCP server at "{mcp_url}".[/bold red]'
    )
    console.print(
        "[yellow]Please ensure the MCP server is running and the URL/port are correct.[/yellow]"
    )
    console.print(
        "[cyan]Hint: To start the MCP server (example for SSE transport):[/cyan]"
    )
    console.print(
        "[cyan]  `pdm run mcp -- --transport sse --host 127.0.0.1 --port 8081 --mount-path /mcp`[/cyan]"
    )
    console.print("[dim]Refer to `src/mcp/README.md` for more options.[/dim]")
    console.print(f"[dim]Details: {error_detail}[/dim]")


class AgentChatSession:
    """Manages an interactive chat session using OpenAI agents framework."""

    def __init__(
        self,
        provider: Optional[str],
        model: Optional[str],
        mcp_url: str,
        mcp_transport: Literal["stdio", "sse", "streamable-http"],
        session_id: str,
    ):
        self.console = Console()
        self.provider = provider or "openai"
        self.model = model
        self.mcp_url = mcp_url
        self.mcp_transport = mcp_transport
        self.session_id = session_id
        self.agent_service: Optional[AgentService] = None
        self.agent_name = "Praxis CLI"
        self.conversation_history: List[Dict[str, Any]] = []

    async def async_setup(self) -> None:
        """Initialize the agent service and default agent."""
        try:
            logger.info(f"Initializing agent with MCP server at {self.mcp_url}")

            # Use Chat Completions API instead of Responses API to avoid 500 errors
            set_default_openai_api("chat_completions")
            logger.info(
                "Set OpenAI API to use Chat Completions instead of Responses API"
            )

            # Set MCP_URL environment variable for config to pick up
            os.environ["MCP_URL"] = self.mcp_url

            # Create or use existing agent service
            try:
                self.agent_service = AgentService(agent_name="default")
            except FileNotFoundError:
                # Try simple config if default doesn't exist
                logger.info("Default agent config not found, trying default-simple")
                self.agent_service = AgentService(agent_name="default-simple")

            logger.info("Agent initialized successfully")

        except ConnectionError as e:
            logger.error(f"Connection error during setup: {e}")
            raise
        except Exception as e:
            logger.error(f"Error during agent setup: {e}", exc_info=True)
            raise

    async def cleanup(self) -> None:
        """Clean up resources."""
        if self.agent_service:
            await self.agent_service.cleanup()

    async def send_message(self, message: str, display_prefixes: bool = True) -> str:
        """Send a message to the agent and display the response."""
        if not self.agent_service:
            raise RuntimeError("Agent service not initialized")

        response_content = ""
        if display_prefixes:
            self.console.print(f"[bold green]You:[/bold green] {message}")
            self.console.print("[bold blue]Assistant:[/bold blue] ", end="")

        try:
            # Override model if specified
            if self.model:
                # Update environment variable for agent to pick up
                os.environ["MODEL"] = self.model

            # Run conversation with streaming
            response = await self.agent_service.run_conversation(
                session_id=self.session_id, user_message=message, stream=True
            )

            # Handle streaming response
            if hasattr(response, "__aiter__"):
                async for chunk in response:
                    if isinstance(chunk, str):
                        response_content += chunk
                        self.console.print(chunk, end="")
                    elif hasattr(chunk, "content"):
                        response_content += chunk.content
                        self.console.print(chunk.content, end="")
            else:
                # Non-streaming response - should already be natural language from agent
                response_content = str(response)
                self.console.print(response_content, end="")

            if not display_prefixes:
                self.console.print()
            else:
                self.console.print()

            # Add to conversation history
            self.conversation_history.append({"role": "user", "content": message})
            self.conversation_history.append(
                {"role": "assistant", "content": response_content}
            )

            return response_content

        except KeyboardInterrupt:
            self.console.print("\n[yellow]Response interrupted by user.[/yellow]")
            raise
        except Exception as e:
            logger.error(f"Error in send_message: {e}", exc_info=True)
            self.console.print(f"\n[red]Error: {str(e)}[/red]")
            raise

    async def clear_history(self) -> None:
        """Clear conversation history."""
        try:
            # Clear local history
            self.conversation_history.clear()

            # Clear agent service history for this session
            if self.agent_service:
                # Agent service handles history internally, we'll start fresh session
                self.session_id = str(uuid.uuid4())

            self.console.print(
                "[yellow]Conversation history cleared. Starting fresh session.[/yellow]"
            )
        except Exception as e:
            logger.error(f"Error clearing history: {e}", exc_info=True)
            self.console.print(f"[red]Error clearing history: {e}[/red]")

    def show_help(self) -> None:
        """Display help information."""
        help_text = """
[bold]Available Commands:[/bold]

/clear  - Clear conversation history
/help   - Show this help message
/status - Show current session status
/bye    - Exit the chat
/exit   - Exit the chat

[dim]You can also press Ctrl+C to interrupt a response or Ctrl+D to exit.[/dim]
        """
        self.console.print(Panel(help_text.strip(), title="Chat Help"))

    async def show_status(self) -> None:
        """Show current session status."""
        num_exchanges = (
            len(self.conversation_history) // 2
        )  # Each exchange is user + assistant

        status_text = f"""
[bold]Chat Session Status:[/bold]

CLI Agent Provider: {self.provider}
CLI Agent Model: {self.model or os.environ.get('MODEL', 'gpt-4o-mini')}
MCP Server URL: {self.mcp_url}
MCP Transport: {self.mcp_transport}
Session ID: {self.session_id}
Number of Exchanges: {num_exchanges}
        """
        self.console.print(Panel(status_text.strip(), title="Session Status"))

    async def run_interactive(self) -> None:
        """Run the interactive chat loop."""
        self.console.print(
            Panel(
                "[bold green]Welcome to Praxis Chat![/bold green]\n\n"
                "Type [bold]/help[/bold] for available commands.\n"
                "Press [bold]Ctrl+D[/bold] or type [bold]/exit[/bold] to quit.",
                title="Praxis CLI Assistant",
            )
        )

        while True:
            try:
                user_input = Prompt.ask("\n[bold green]You[/bold green]")

                # Handle commands
                if user_input.lower() in ["/exit", "/bye", "/quit"]:
                    self.console.print("[yellow]Goodbye![/yellow]")
                    break
                if user_input.lower() == "/clear":
                    await self.clear_history()
                    continue
                if user_input.lower() == "/help":
                    self.show_help()
                    continue
                if user_input.lower() == "/status":
                    await self.show_status()
                    continue

                # Send message to agent
                await self.send_message(user_input, display_prefixes=True)

            except KeyboardInterrupt:
                self.console.print("\n[yellow]Use /exit to quit.[/yellow]")
                continue
            except EOFError:
                self.console.print("\n[yellow]Goodbye![/yellow]")
                break
            except Exception as e:
                logger.error(f"Error in interactive loop: {e}", exc_info=True)
                self.console.print(f"[red]Error: {str(e)}[/red]")


async def interactive_chat(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    mcp_url: str = "http://127.0.0.1:8081/mcp",
    mcp_transport: Literal["stdio", "sse", "streamable-http"] = "sse",
) -> None:
    """Run an interactive chat session."""
    session_id = str(uuid.uuid4())
    session = AgentChatSession(provider, model, mcp_url, mcp_transport, session_id)

    try:
        await session.async_setup()
        await session.run_interactive()
    except ConnectionError as e:
        print_mcp_connection_error(mcp_url, e)
        raise typer.Exit(1) from e
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from e
    finally:
        await session.cleanup()


async def one_shot_chat(
    prompt: str,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    mcp_url: str = "http://127.0.0.1:8081/mcp",
    mcp_transport: Literal["stdio", "sse", "streamable-http"] = "sse",
) -> None:
    """Execute a single prompt and exit."""
    session_id = str(uuid.uuid4())
    session = AgentChatSession(provider, model, mcp_url, mcp_transport, session_id)

    try:
        await session.async_setup()
        await session.send_message(prompt, display_prefixes=False)
    except ConnectionError as e:
        print_mcp_connection_error(mcp_url, e)
        raise typer.Exit(1) from e
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) from e
    finally:
        await session.cleanup()
