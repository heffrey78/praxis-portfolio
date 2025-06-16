"""Chat functionality for the CLI."""

# from rich.live import Live # Not currently used
# from rich.markdown import Markdown # Not currently used directly for printing stream
import logging
import uuid
from contextlib import (
    AsyncExitStack,
)  # Still useful for managing MCPTools instance if needed
from typing import Any, List, Literal, Optional, Tuple

import httpx  # Added for httpx.ConnectError
import typer
from agno.agent.agent import Agent

# Assuming Memory() from v2 defaults to in-memory or InMemoryMemoryDb is not needed for basic in-memory store.
from agno.models.openai.chat import OpenAIChat as AgnoOpenAIChat
from agno.run.response import RunResponse
from agno.tools.mcp import MCPTools  # This should now have the updated constructor
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

# streamablehttp_client import will be attempted locally within transport selection logic

logger = logging.getLogger("praxis")
console = Console()


# Common error message function
def print_mcp_connection_error(mcp_url: Optional[str], error_detail: Any):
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


class ChatSession:
    """Manages an interactive chat session with an AI provider."""

    def __init__(
        self,
        cli_reasoning_provider_name: Optional[str],
        cli_reasoning_model_name: Optional[str],
        mcp_url: str,
        mcp_transport: Literal["stdio", "sse", "streamable-http"],
        session_id: str,
    ):
        self.console = Console()
        self.cli_reasoning_provider_name = cli_reasoning_provider_name or "openai"
        self.cli_reasoning_model_name = cli_reasoning_model_name
        self.mcp_url = mcp_url
        self.mcp_transport = mcp_transport
        self.current_session_id = session_id
        self.agent: Optional[Agent] = None
        self.mcp_tools_instance: Optional[MCPTools] = (
            None  # To hold the MCPTools instance
        )
        self._mcp_tools_stack: Optional[AsyncExitStack] = (
            None  # To manage MCPTools context
        )

    async def async_setup(self):
        try:
            self._mcp_tools_stack = AsyncExitStack()
            logger.info(
                f"Initializing MCPTools to connect to {self.mcp_url} via {self.mcp_transport}"
            )

            # MCPTools v1.5.0+ handles transport and URL directly.
            # It uses httpx internally, which can raise httpx.ConnectError.
            self.mcp_tools_instance = await self._mcp_tools_stack.enter_async_context(
                MCPTools(
                    transport=self.mcp_transport,  # type: ignore[arg-type]
                    url=self.mcp_url,  # type: ignore[arg-type]
                )  # Reverted again
            )

            if not self.mcp_tools_instance:
                # This case should ideally be caught by MCPTools raising an error during its __aenter__ if connection fails.
                raise ConnectionError(
                    "Failed to establish MCPTools with the server for an unknown reason."
                )
            logger.info("MCPTools connected and initialized.")

            reasoning_model_instance = None
            effective_model_name = self.cli_reasoning_model_name

            # Determine CLI Agent's reasoning model (OpenAI or Ollama via Agno models)
            if self.cli_reasoning_provider_name.lower() == "openai":
                effective_model_name = self.cli_reasoning_model_name or "gpt-4o-mini"
                reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
            elif self.cli_reasoning_provider_name.lower() == "ollama":
                # TODO: Proper Ollama model instantiation with Agno
                # For now, AgnoOpenAIChat might be configurable with a base_url for Ollama's OpenAI-compatible API
                # This requires checking AgnoOpenAIChat constructor or having a dedicated AgnoOllamaChat model.
                # service_registry = DependencyContainer().get_service_registry()
                # ollama_config = service_registry._configs.get("ollama", {})
                # ollama_base_url = ollama_config.get("base_url", "http://localhost:11434")
                # effective_model_name = self.cli_reasoning_model_name or ollama_config.get("default_model", "llama2")
                # reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name, base_url=ollama_base_url) # Hypothetical
                logger.warning(
                    "Ollama with Agno: Using AgnoOpenAIChat. Ensure OPENAI_API_KEY is unset and OLLAMA_HOST or model's base_url is correctly picked up by AgnoOpenAIChat if it supports Ollama, or implement direct AgnoOllamaChat model usage."
                )
                effective_model_name = (
                    self.cli_reasoning_model_name or "gpt-4o-mini"
                )  # Fallback for now
                reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
                self.cli_reasoning_provider_name = (
                    "ollama (attempting via AgnoOpenAIChat/fallback)"
                )
            else:
                logger.warning(
                    f"Unsupported CLI reasoning provider: {self.cli_reasoning_provider_name}. Falling back to OpenAI."
                )
                effective_model_name = self.cli_reasoning_model_name or "gpt-4o-mini"
                reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
                self.cli_reasoning_provider_name = "openai (fallback)"

            self.cli_reasoning_model_name = effective_model_name

            self.agent = Agent(
                model=reasoning_model_instance,
                tools=[self.mcp_tools_instance],
                memory=None,
                markdown=True,
                system_message="You are a helpful Praxis CLI assistant. Use the available MCP tools to interact with the Praxis system when appropriate.",
                session_id=self.current_session_id,
                add_history_to_messages=True,
            )
            self.agent.initialize_agent()
            logger.info(f"Agno Agent initialized for session {self.current_session_id}")
        except ExceptionGroup as eg:  # Catch ExceptionGroup specifically
            connect_error_detail = None
            is_connect_error = False
            for exc in eg.exceptions:
                if isinstance(exc, httpx.ConnectError):
                    is_connect_error = True
                    connect_error_detail = exc
                    logger.error(
                        f"Connection to MCP server failed (within ExceptionGroup): {exc}",
                        exc_info=False,
                    )
                    print_mcp_connection_error(self.mcp_url, connect_error_detail)
                    break
            if self._mcp_tools_stack:
                await self._mcp_tools_stack.aclose()
            if is_connect_error:
                raise typer.Exit(code=1) from None
            logger.error(
                f"Unhandled ExceptionGroup during ChatSession async_setup: {eg}",
                exc_info=True,
            )
            console.print(
                f"[red]Error setting up chat session (TaskGroup error): {eg}[/red]"
            )
            raise  # Re-raise the original ExceptionGroup for broader handling
        except httpx.ConnectError as e:
            logger.error(f"Connection to MCP server failed: {e}", exc_info=False)
            print_mcp_connection_error(self.mcp_url, e)
            if self._mcp_tools_stack:
                await self._mcp_tools_stack.aclose()
            raise typer.Exit(code=1) from None
        except Exception as e:
            logger.error(f"Error during ChatSession async_setup: {e}", exc_info=True)
            console.print(f"[red]Error setting up chat session: {e}[/red]")
            if self._mcp_tools_stack:
                await self._mcp_tools_stack.aclose()
            raise

    async def async_teardown(self):
        if self._mcp_tools_stack:
            try:
                await self._mcp_tools_stack.aclose()
                logger.info("MCPTools resources released via AsyncExitStack.")
            except Exception as e:
                logger.error(f"Error during MCPTools stack cleanup: {e}", exc_info=True)
        self.mcp_tools_instance = None  # Clear the instance

    async def send_message(self, message: str, display_prefixes: bool = True) -> str:
        if not self.agent:
            self.console.print(
                "[red]Error: Chat agent is not initialized. Cannot send message.[/red]"
            )
            return "Error: Agent not initialized."
        if display_prefixes:
            self.console.print(f"\n[bold blue]You:[/bold blue] {message}")
            self.console.print("[bold green]Assistant:[/bold green] ", end="")
        response_content = ""
        try:
            response_stream = await self.agent.arun(message, stream=True)
            async for chunk in response_stream:
                content_to_print = None
                if isinstance(chunk, RunResponse) and chunk.content:
                    content_to_print = chunk.content
                elif isinstance(chunk, str):
                    content_to_print = chunk
                if content_to_print:
                    response_content += content_to_print
                    self.console.print(content_to_print, end="")
            if not display_prefixes:
                self.console.print()
            else:
                self.console.print()
            return response_content
        except KeyboardInterrupt:
            self.console.print("\n[yellow]Response interrupted by user.[/yellow]")
            raise
        except Exception as e:
            logger.error(f"Error in send_message with Agno: {e}", exc_info=True)
            self.console.print(f"\n[red]Error: {str(e)}[/red]")
            raise

    async def clear_history(self) -> None:
        if not self.agent or not self.agent.memory:
            self.console.print(
                "[red]Error: Agent or memory not initialized. Cannot clear history.[/red]"
            )
            return
        try:
            if hasattr(self.agent.memory, "runs") and isinstance(
                self.agent.memory.runs, dict
            ):
                if self.current_session_id in self.agent.memory.runs:
                    self.agent.memory.runs[self.current_session_id] = []
                    self.console.print(
                        "[yellow]Conversation history for current session cleared.[/yellow]"
                    )
                else:
                    self.console.print(
                        "[yellow]No history found for the current session in memory.runs.[/yellow]"
                    )
            else:
                logger.warning(
                    f"Agno AgentMemory (type: {type(self.agent.memory)}) does not have a 'runs' dict attribute."
                )
                self.console.print(
                    "[yellow]Could not clear session history (AgentMemory structure not as expected).[/yellow]"
                )
        except Exception as e:
            logger.error(f"Error clearing Agno session memory: {e}", exc_info=True)
            self.console.print(f"[red]Error clearing history: {e}[/red]")

    def show_help(self) -> None:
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
        num_exchanges = "N/A"  # Representing user-assistant turns
        if (
            self.agent
            and self.agent.memory
            and hasattr(self.agent.memory, "runs")
            and isinstance(self.agent.memory.runs, dict)
        ):
            try:
                session_runs: List[Any] = self.agent.memory.runs.get(
                    self.current_session_id, []
                )
                num_exchanges = str(
                    len(session_runs)
                )  # Each AgentRun is one exchange cycle
            except Exception as e:
                logger.warning(
                    f"Could not retrieve exchange count from Agno memory: {e}",
                    exc_info=True,
                )
                num_exchanges = "Error fetching count"
        else:
            logger.warning("Agent, memory, or memory.runs not available for status.")

        status_text = f"""
[bold]Chat Session Status:[/bold]

CLI Agent Reasoning Provider: {self.cli_reasoning_provider_name or 'Default'}
CLI Agent Reasoning Model: {self.cli_reasoning_model_name or 'Default'}
MCP Server URL: {self.mcp_url}
MCP Transport: {self.mcp_transport}
Agno Session ID: {self.current_session_id}
Number of Exchanges (current session): {num_exchanges}
        """
        self.console.print(Panel(status_text.strip(), title="Session Status"))


async def one_shot_chat(
    prompt: str,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    mcp_url: str = "http://127.0.0.1:8081/mcp",
    mcp_transport_arg: Optional[str] = "sse",
) -> None:
    mcp_transport_raw = (mcp_transport_arg or "sse").lower()
    # Ensure proper literal type
    mcp_transport: Literal["stdio", "sse", "streamable-http"]
    if mcp_transport_raw == "stdio":
        mcp_transport = "stdio"
    elif mcp_transport_raw == "streamable-http":
        mcp_transport = "streamable-http"
    else:
        mcp_transport = "sse"  # Default to SSE
    logger.debug(
        f"One-shot Agno: provider={provider}, model={model}, mcp_url={mcp_url}, mcp_transport={mcp_transport}"
    )

    reasoning_model_instance = None
    cli_reasoning_provider_name = provider or "openai"
    effective_model_name = model

    if cli_reasoning_provider_name.lower() == "openai":
        effective_model_name = model or "gpt-4o-mini"
        reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
    elif cli_reasoning_provider_name.lower() == "ollama":
        logger.warning(
            "Ollama for one-shot Agno: See warning in ChatSession about configuration."
        )
        effective_model_name = model or "gpt-4o-mini"
        reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
    else:
        logger.warning(
            f"Unsupported one-shot CLI reasoning provider: {cli_reasoning_provider_name}. Using OpenAI fallback."
        )
        effective_model_name = model or "gpt-4o-mini"
        reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)

    current_session_id = str(uuid.uuid4())
    # _mcp_tools_stack is not used here as MCPTools is used as a direct async context manager
    try:
        async with MCPTools(
            transport=mcp_transport, url=mcp_url
        ) as mcp_tools_instance:  # Reverted again
            if not mcp_tools_instance:
                raise ConnectionError(
                    "Failed to establish MCPTools for one-shot chat for an unknown reason."
                )

            agent = Agent(
                model=reasoning_model_instance,
                tools=[mcp_tools_instance],
                memory=None,
                markdown=True,
                session_id=current_session_id,
            )
            agent.initialize_agent()

            response_content = ""
            response_stream = await agent.arun(prompt, stream=True)
            async for chunk in response_stream:
                content_to_print = None
                if isinstance(chunk, RunResponse) and chunk.content:
                    content_to_print = chunk.content
                elif isinstance(chunk, str):
                    content_to_print = chunk
                if content_to_print:
                    response_content += content_to_print
                    console.print(content_to_print, end="")
            console.print()

    except ExceptionGroup as eg:  # Correctly handle ExceptionGroup
        is_connect_error = False
        # connect_error_detail = None # Not strictly needed if just checking type
        for exc in eg.exceptions:
            if isinstance(exc, httpx.ConnectError):
                is_connect_error = True
                logger.error(
                    f"Connection to MCP server failed for one-shot (within ExceptionGroup): {exc}",
                    exc_info=False,
                )
                print_mcp_connection_error(mcp_url, exc)
                break
        if (
            not is_connect_error
        ):  # If it was an ExceptionGroup but not due to ConnectError
            logger.error(
                f"Unhandled ExceptionGroup during one-shot chat: {eg}", exc_info=True
            )
            console.print(
                f"[red]Error during one-shot chat (TaskGroup error): {eg}[/red]"
            )
            # Consider if one-shot should raise or just print for non-ConnectError ExceptionGroups
    except httpx.ConnectError as e:
        logger.error(
            f"Connection to MCP server failed for one-shot chat: {e}", exc_info=False
        )
        print_mcp_connection_error(mcp_url, e)
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
    except Exception as e:
        logger.error(f"Error in one-shot Agno chat: {e}", exc_info=True)
        console.print(f"[red]Error: {str(e)}[/red]")


async def run_agnostic_agent_for_slack(
    prompt: str,
    mcp_url: str = "http://127.0.0.1:8081/mcp",
    mcp_transport_arg: Optional[str] = "sse",
) -> Tuple[str, Optional[str]]:
    """
    Runs the Agnostic Agent with MCP tools for a single prompt and returns the full response.
    Designed to be called from non-CLI contexts like a webhook.

    Args:
        prompt: The user's prompt to the agent.
        mcp_url: URL of the Praxis MCP server.
        mcp_transport_arg: Transport protocol for MCP.

    Returns:
        A tuple: (full_response_string, error_message_string_or_none)
    """
    mcp_transport_raw = (mcp_transport_arg or "sse").lower()
    # Ensure proper literal type
    mcp_transport: Literal["stdio", "sse", "streamable-http"]
    if mcp_transport_raw == "stdio":
        mcp_transport = "stdio"
    elif mcp_transport_raw == "streamable-http":
        mcp_transport = "streamable-http"
    else:
        mcp_transport = "sse"  # Default to SSE
    logger.info(
        f"run_agnostic_agent_for_slack: prompt='{prompt[:50]}...', mcp_url={mcp_url}, mcp_transport={mcp_transport}"
    )

    # Simplified reasoning model setup - defaults to OpenAI GPT-4o-mini
    # For more complex provider/model selection, adapt from one_shot_chat or ChatSession
    reasoning_model_instance = AgnoOpenAIChat(id="gpt-4o-mini")
    current_session_id = str(uuid.uuid4())
    full_response_content = ""

    try:
        # MCPTools needs to be managed as an async context manager
        async with MCPTools(
            transport=mcp_transport, url=mcp_url
        ) as mcp_tools_instance:  # Reverted again
            if (
                not mcp_tools_instance
            ):  # Should be caught by MCPTools.__aenter__ if connection fails
                logger.error(
                    "Failed to establish MCPTools for Slack agent run: MCPTools instance is None after __aenter__."
                )
                return (
                    "",
                    "Error: Could not connect to Praxis MCP server (tools instance).",
                )

            agent = Agent(
                model=reasoning_model_instance,
                tools=[mcp_tools_instance],
                memory=None,
                markdown=True,  # Keep markdown for Slack formatting
                session_id=current_session_id,
                system_message="You are a helpful Praxis assistant. Use available tools to answer the user's query about the Praxis system or perform actions.",
                # add_history_to_messages=False # For one-shot, history is not relevant
            )
            agent.initialize_agent()
            logger.info(
                f"Agno Agent initialized for Slack one-shot, session {current_session_id}"
            )

            response_stream = await agent.arun(prompt, stream=True)
            async for chunk in response_stream:
                content_chunk = None
                if isinstance(chunk, RunResponse) and chunk.content:
                    content_chunk = chunk.content
                elif isinstance(chunk, str):
                    content_chunk = chunk

                if content_chunk:
                    full_response_content += content_chunk

            logger.info(
                f"Agent response collected for Slack: '{full_response_content[:100]}...'"
            )
            return full_response_content.strip(), None

    except httpx.ConnectError as e:
        logger.error(
            f"Connection to MCP server failed for Slack agent run: {e}", exc_info=False
        )
        return (
            "",
            f"Error: Could not connect to the Praxis MCP server at '{mcp_url}'. Please ensure it's running.",
        )
    except ExceptionGroup as eg:
        logger.error(f"ExceptionGroup during Slack agent run: {eg}", exc_info=True)
        # Check for ConnectError within the group
        for inner_exc in eg.exceptions:
            if isinstance(inner_exc, httpx.ConnectError):
                return (
                    "",
                    f"Error: Could not connect to the Praxis MCP server (details: {inner_exc}).",
                )
        return "", f"An unexpected error group occurred: {eg}"
    except Exception as e:
        logger.error(f"Error in run_agnostic_agent_for_slack: {e}", exc_info=True)
        return "", f"An unexpected error occurred: {str(e)}"


async def interactive_chat(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    mcp_url: str = "http://127.0.0.1:8081/mcp",
    mcp_transport_arg: Optional[str] = "sse",
) -> None:
    mcp_transport_raw = (mcp_transport_arg or "sse").lower()
    # Ensure proper literal type
    mcp_transport: Literal["stdio", "sse", "streamable-http"]
    if mcp_transport_raw == "stdio":
        mcp_transport = "stdio"
    elif mcp_transport_raw == "streamable-http":
        mcp_transport = "streamable-http"
    else:
        mcp_transport = "sse"  # Default to SSE
    logger.debug(
        f"Interactive Agno: provider={provider}, model={model}, mcp_url={mcp_url}, mcp_transport={mcp_transport}"
    )

    session_id = str(uuid.uuid4())
    chat_session: Optional[ChatSession] = None
    try:
        chat_session = ChatSession(
            cli_reasoning_provider_name=provider,
            cli_reasoning_model_name=model,
            mcp_url=mcp_url,
            mcp_transport=mcp_transport,
            session_id=session_id,
        )
        await chat_session.async_setup()  # This will raise typer.Exit on ConnectError

        welcome_text = f"""
[bold]Welcome to Praxis Chat![/bold]

Interacting with MCP Server at [cyan]{chat_session.mcp_url}[/cyan] via [cyan]{chat_session.mcp_transport}[/cyan].
CLI Agent reasoning with: [cyan]{chat_session.cli_reasoning_provider_name or 'Default'} ({chat_session.cli_reasoning_model_name or 'Default'})[/cyan].

Type [cyan]/help[/cyan] for available commands or [cyan]/bye[/cyan] to exit.
Press [cyan]Ctrl+C[/cyan] to interrupt a response, [cyan]Ctrl+D[/cyan] to exit.
        """
        console.print(Panel(welcome_text.strip(), title="Praxis Chat"))

        while True:
            try:
                user_input = Prompt.ask("\n[bold blue]You[/bold blue]")
                if not user_input.strip():
                    continue
                if user_input.startswith("/"):
                    command = user_input.lower().strip()
                    if command in ["/bye", "/exit"]:
                        console.print("[yellow]Goodbye![/yellow]")
                        break
                    if command == "/clear":
                        if chat_session:
                            await chat_session.clear_history()
                        continue
                    if command == "/help":
                        if chat_session:
                            chat_session.show_help()
                        continue
                    if command == "/status":
                        if chat_session:
                            await chat_session.show_status()
                        continue
                    console.print(f"[red]Unknown command: {command}[/red]")
                    console.print("Type [cyan]/help[/cyan] for available commands.")
                    continue
                if chat_session:
                    await chat_session.send_message(user_input)
            except KeyboardInterrupt:
                console.print("\n[yellow]Use /bye or /exit to quit.[/yellow]")
                continue
            except EOFError:
                console.print("\n[yellow]Goodbye![/yellow]")
                break
    except typer.Exit:  # Catch typer.Exit from async_setup or other typer.Exit calls
        raise  # Re-raise to let Typer handle it and exit cleanly
    except (
        httpx.ConnectError
    ) as e:  # Should be caught by async_setup, but as a fallback
        logger.error(
            f"Connection to MCP server failed directly in interactive_chat: {e}",
            exc_info=False,
        )
        print_mcp_connection_error(mcp_url, e)
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
    except Exception as e:  # Catch other unexpected errors
        logger.error(
            f"Unhandled error in interactive Agno chat session: {e}", exc_info=True
        )
        console.print(f"[red]An unexpected error occurred: {e}[/red]")
    finally:
        if chat_session:
            await chat_session.async_teardown()
