'''Chat functionality for the CLI.'''
import asyncio
import sys
from typing import Optional, List, Dict, Any, AsyncGenerator
import typer
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.text import Text
# from rich.live import Live # Not currently used
# from rich.markdown import Markdown # Not currently used directly for printing stream
from pathlib import Path
import logging
import uuid
import os
from contextlib import AsyncExitStack # Still useful for managing MCPTools instance if needed

from src.core.dependency_container import DependencyContainer

from agno.agent.agent import Agent
from agno.tools.mcp import MCPTools # This should now have the updated constructor
from agno.memory.agent import AgentMemory, AgentRun # Added AgentRun
# Assuming Memory() from v2 defaults to in-memory or InMemoryMemoryDb is not needed for basic in-memory store.
from agno.models.openai.chat import OpenAIChat as AgnoOpenAIChat
from agno.run.response import RunResponse
from agno.models.message import Message as AgnoMessage

from mcp import ClientSession
from mcp.client.sse import sse_client
# streamablehttp_client import will be attempted locally within transport selection logic

logger = logging.getLogger('praxis')
console = Console()

class ChatSession:
    """Manages an interactive chat session with an AI provider."""
    
    def __init__(self, 
                 cli_reasoning_provider_name: Optional[str],
                 cli_reasoning_model_name: Optional[str],
                 mcp_url: str,
                 mcp_transport: str, 
                 session_id: str):
        self.console = Console()
        self.cli_reasoning_provider_name = cli_reasoning_provider_name or "openai"
        self.cli_reasoning_model_name = cli_reasoning_model_name
        self.mcp_url = mcp_url
        self.mcp_transport = mcp_transport.lower()
        self.current_session_id = session_id
        self.agent: Optional[Agent] = None
        self.mcp_tools_instance: Optional[MCPTools] = None # To hold the MCPTools instance
        self._mcp_tools_stack: Optional[AsyncExitStack] = None # To manage MCPTools context
        
    async def async_setup(self):
        try:
            self._mcp_tools_stack = AsyncExitStack()
            logger.info(f"Initializing MCPTools to connect to {self.mcp_url} via {self.mcp_transport}")
            
            if self.mcp_transport == "stdio":
                mcp_command = os.getenv("PRAXIS_MCP_COMMAND")
                if not mcp_command:
                    raise ValueError("PRAXIS_MCP_COMMAND env var must be set for stdio MCP transport.")
                logger.info(f"Using MCP stdio command: {mcp_command}")
                self.mcp_tools_instance = await self._mcp_tools_stack.enter_async_context(
                    MCPTools(command=mcp_command)
                )
            elif self.mcp_transport in ["sse", "streamable-http"]:
                active_mcp_session: Optional[ClientSession] = None
                if self.mcp_transport == "sse":
                    read_stream, write_stream = await self._mcp_tools_stack.enter_async_context(
                        sse_client(self.mcp_url)
                    )
                    active_mcp_session = await self._mcp_tools_stack.enter_async_context(
                        ClientSession(read_stream, write_stream)
                    )
                elif self.mcp_transport == "streamable-http":
                    try:
                        from mcp.client.streamable_http import streamablehttp_client  # type: ignore
                        read_stream, write_stream, _ = await self._mcp_tools_stack.enter_async_context(
                            streamablehttp_client(self.mcp_url)
                        )
                        active_mcp_session = await self._mcp_tools_stack.enter_async_context(
                            ClientSession(read_stream, write_stream)
                        )
                    except ImportError:
                        logger.error("Failed to import mcp.client.streamable_http. Streamable HTTP transport not available.")
                        raise ValueError("streamable-http transport selected but could not be loaded. Check mcp library.")
                
                if active_mcp_session:
                    self.mcp_tools_instance = await self._mcp_tools_stack.enter_async_context(
                        MCPTools(session=active_mcp_session)
                    )
            else:
                raise ValueError(f"Unsupported MCP transport: {self.mcp_transport}. Supported: sse, stdio, streamable-http (if importable)")

            if not self.mcp_tools_instance:
                 raise ConnectionError("Failed to establish MCPTools with the server.")
            logger.info(f"MCPTools connected and initialized.")
            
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
                logger.warning("Ollama with Agno: Using AgnoOpenAIChat. Ensure OPENAI_API_KEY is unset and OLLAMA_HOST or model's base_url is correctly picked up by AgnoOpenAIChat if it supports Ollama, or implement direct AgnoOllamaChat model usage.")
                effective_model_name = self.cli_reasoning_model_name or "gpt-4o-mini" # Fallback for now
                reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name) 
                self.cli_reasoning_provider_name = "ollama (attempting via AgnoOpenAIChat/fallback)"
            else:
                logger.warning(f"Unsupported CLI reasoning provider: {self.cli_reasoning_provider_name}. Falling back to OpenAI.")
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
                add_history_to_messages=True
            )
            self.agent.initialize_agent() 
            logger.info(f"Agno Agent initialized for session {self.current_session_id}")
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
        self.mcp_tools_instance = None # Clear the instance

    async def send_message(self, message: str, display_prefixes: bool = True) -> str:
        if not self.agent:
            self.console.print("[red]Error: Chat agent is not initialized. Cannot send message.[/red]")
            return "Error: Agent not initialized."
        if display_prefixes:
            self.console.print(f"\n[bold blue]You:[/bold blue] {message}")
            self.console.print(f"[bold green]Assistant:[/bold green] ", end="")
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
            self.console.print("[red]Error: Agent or memory not initialized. Cannot clear history.[/red]")
            return
        try:
            if hasattr(self.agent.memory, 'runs') and isinstance(self.agent.memory.runs, dict):
                if self.current_session_id in self.agent.memory.runs:
                    self.agent.memory.runs[self.current_session_id] = [] 
                    self.console.print("[yellow]Conversation history for current session cleared.[/yellow]")
                else:
                    self.console.print("[yellow]No history found for the current session in memory.runs.[/yellow]")
            else:
                 logger.warning(f"Agno AgentMemory (type: {type(self.agent.memory)}) does not have a 'runs' dict attribute.")
                 self.console.print("[yellow]Could not clear session history (AgentMemory structure not as expected).[/yellow]")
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
        num_exchanges = "N/A" # Representing user-assistant turns
        if self.agent and self.agent.memory and hasattr(self.agent.memory, 'runs') and isinstance(self.agent.memory.runs, dict):
            try:
                session_runs: List[Any] = self.agent.memory.runs.get(self.current_session_id, [])
                num_exchanges = str(len(session_runs)) # Each AgentRun is one exchange cycle
            except Exception as e:
                logger.warning(f"Could not retrieve exchange count from Agno memory: {e}", exc_info=True)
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

async def one_shot_chat(prompt: str, 
                        provider: Optional[str] = None, 
                        model: Optional[str] = None,
                        mcp_url: Optional[str] = "http://127.0.0.1:8081/mcp",
                        mcp_transport_arg: Optional[str] = "sse") -> None:
    mcp_transport = (mcp_transport_arg or "sse").lower()
    logger.debug(f"One-shot Agno: provider={provider}, model={model}, mcp_url={mcp_url}, mcp_transport={mcp_transport}")
    
    reasoning_model_instance = None
    cli_reasoning_provider_name = provider or "openai"
    effective_model_name = model

    if cli_reasoning_provider_name.lower() == "openai":
        effective_model_name = model or "gpt-4o-mini"
        reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
    elif cli_reasoning_provider_name.lower() == "ollama":
        logger.warning("Ollama for one-shot Agno: See warning in ChatSession about configuration.")
        effective_model_name = model or "gpt-4o-mini" 
        reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name)
    else:
        logger.warning(f"Unsupported one-shot CLI reasoning provider: {cli_reasoning_provider_name}. Using OpenAI fallback.")
        effective_model_name = model or "gpt-4o-mini"
        reasoning_model_instance = AgnoOpenAIChat(id=effective_model_name) 
    
    current_session_id = str(uuid.uuid4())

    async with AsyncExitStack() as stack:
        try:
            mcp_tools_instance: Optional[MCPTools] = None
            if mcp_transport == "stdio":
                mcp_command = os.getenv("PRAXIS_MCP_COMMAND")
                if not mcp_command:
                    raise ValueError("PRAXIS_MCP_COMMAND env var must be set for stdio MCP transport.")
                mcp_tools_instance = await stack.enter_async_context(MCPTools(command=mcp_command))
            elif mcp_transport in ["sse", "streamable-http"]:
                active_mcp_session: Optional[ClientSession] = None
                if mcp_transport == "sse":
                    read_stream, write_stream = await stack.enter_async_context(sse_client(mcp_url))
                    active_mcp_session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
                elif mcp_transport == "streamable-http":
                    try:
                        from mcp.client.streamable_http import streamablehttp_client  # type: ignore
                        read_stream, write_stream, _ = await stack.enter_async_context(streamablehttp_client(mcp_url))
                        active_mcp_session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
                    except ImportError:
                        logger.error("Failed to import mcp.client.streamable_http for one-shot. Streamable HTTP transport not available.")
                        raise ValueError("streamable-http transport selected but could not be loaded. Check mcp library.")
                
                if active_mcp_session:
                    mcp_tools_instance = await stack.enter_async_context(MCPTools(session=active_mcp_session))
            else:
                 raise ValueError(f"Unsupported MCP transport: {mcp_transport}. Supported: sse, stdio, streamable-http (if importable)")

            if not mcp_tools_instance:
                raise ConnectionError("Failed to establish MCPTools for one-shot chat.")

            agent = Agent(
                model=reasoning_model_instance,
                tools=[mcp_tools_instance],
                memory=None, 
                markdown=True,
                session_id=current_session_id,
                add_history_to_messages=True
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
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted by user.[/yellow]")
        except Exception as e:
            logger.error(f"Error in one-shot Agno chat: {e}", exc_info=True)
            console.print(f"[red]Error: {str(e)}[/red]")

async def interactive_chat(provider: Optional[str] = None, 
                           model: Optional[str] = None,
                           mcp_url: Optional[str] = "http://127.0.0.1:8081/mcp",
                           mcp_transport_arg: Optional[str] = "sse") -> None:
    mcp_transport = (mcp_transport_arg or "sse").lower()
    logger.debug(f"Interactive Agno: provider={provider}, model={model}, mcp_url={mcp_url}, mcp_transport={mcp_transport}")
    
    session_id = str(uuid.uuid4())
    chat_session: Optional[ChatSession] = None
    try:
        chat_session = ChatSession(
            cli_reasoning_provider_name=provider,
            cli_reasoning_model_name=model,
            mcp_url=mcp_url,
            mcp_transport=mcp_transport, 
            session_id=session_id
        )
        await chat_session.async_setup()
        welcome_text = f"""
[bold]Welcome to Praxis Chat (Agno Agent Mode)![/bold]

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
                if user_input.startswith('/'):
                    command = user_input.lower().strip()
                    if command in ['/bye', '/exit']:
                        console.print("[yellow]Goodbye![/yellow]")
                        break
                    elif command == '/clear':
                        if chat_session: await chat_session.clear_history()
                        continue
                    elif command == '/help':
                        if chat_session: chat_session.show_help()
                        continue
                    elif command == '/status':
                        if chat_session: await chat_session.show_status() 
                        continue
                    else:
                        console.print(f"[red]Unknown command: {command}[/red]")
                        console.print("Type [cyan]/help[/cyan] for available commands.")
                        continue
                if chat_session: await chat_session.send_message(user_input)
            except KeyboardInterrupt:
                console.print("\n[yellow]Use /bye or /exit to quit.[/yellow]")
                continue
            except EOFError:
                console.print("\n[yellow]Goodbye![/yellow]")
                break
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
    except Exception as e:
        logger.exception(f"Error in interactive Agno chat session: {e}") 
    finally:
        if chat_session: 
            await chat_session.async_teardown() 