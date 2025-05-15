'''Chat functionality for the CLI.'''
import asyncio
import sys
from typing import Optional, List, Dict, Any
import typer
from rich.console import Console
from rich.prompt import Prompt
from rich.panel import Panel
from rich.text import Text
from rich.live import Live
from rich.markdown import Markdown
from pathlib import Path
import logging

from src.core.dependency_container import DependencyContainer
from src.core.providers import ChatProvider

logger = logging.getLogger('praxis')
console = Console()

class ChatSession:
    """Manages an interactive chat session with an AI provider."""
    
    def __init__(self, provider: ChatProvider, model: Optional[str] = None):
        self.provider = provider
        self.model = model or (provider.supported_models[0] if provider.supported_models else "gpt-3.5-turbo")
        self.conversation_history: List[Dict[str, str]] = []
        self.console = Console()
        
    async def send_message(self, message: str, display_prefixes: bool = True) -> str:
        """Send a message and stream the response.
        
        Args:
            message: The user message to send
            display_prefixes: Whether to display "You:" and "Assistant:" prefixes.
            
        Returns:
            The complete response from the assistant
        """
        # Add user message to history
        self.conversation_history.append({"role": "user", "content": message})
        
        # Prepare messages for API
        messages = [{"role": msg["role"], "content": msg["content"]} for msg in self.conversation_history]
        
        if display_prefixes:
            # Display user message
            self.console.print(f"\n[bold blue]You:[/bold blue] {message}")
            self.console.print(f"[bold green]Assistant:[/bold green] ", end="")
        
        # Stream response
        response_content = ""
        try:
            async for chunk in self.provider.stream_chat(messages, model=self.model):
                if chunk:
                    response_content += chunk
                    self.console.print(chunk, end="")
            
            # Add assistant response to history
            self.conversation_history.append({"role": "assistant", "content": response_content})
            
            if not display_prefixes:
                self.console.print() # Add a newline after one-shot mode for cleaner terminal
            else:
                self.console.print()  # New line after response in interactive mode

            return response_content
            
        except KeyboardInterrupt:
            self.console.print("\n[yellow]Response interrupted by user.[/yellow]")
            # Still add partial response to history
            if response_content:
                self.conversation_history.append({"role": "assistant", "content": response_content})
            raise
        except Exception as e:
            self.console.print(f"\n[red]Error: {str(e)}[/red]")
            raise
    
    def clear_history(self) -> None:
        """Clear conversation history."""
        self.conversation_history.clear()
        self.console.print("[yellow]Conversation history cleared.[/yellow]")
    
    def show_help(self) -> None:
        """Show available commands."""
        help_text = """
[bold]Available Commands:[/bold]

/clear  - Clear conversation history
/help   - Show this help message
/bye    - Exit the chat
/exit   - Exit the chat

[dim]You can also press Ctrl+C to interrupt a response or Ctrl+D to exit.[/dim]
        """
        self.console.print(Panel(help_text.strip(), title="Chat Help"))
    
    def show_status(self) -> None:
        """Show current session status."""
        status_text = f"""
[bold]Chat Session Status:[/bold]

Provider: {self.provider.__class__.__name__}
Model: {self.model}
Messages in history: {len(self.conversation_history)}
        """
        self.console.print(Panel(status_text.strip(), title="Session Status"))

async def one_shot_chat(prompt: str, provider: Optional[str] = None, model: Optional[str] = None) -> None:
    """Execute a single prompt and return the response."""
    try:
        # Get service registry
        container = DependencyContainer()
        service_registry = container.get_service_registry()
        
        # Get chat provider
        chat_provider = service_registry.get_chat_provider(provider)
        logger.debug(f"Using provider: {chat_provider.__class__.__name__}")
        
        # Validate model
        used_model = model or (chat_provider.supported_models[0] if chat_provider.supported_models else "gpt-3.5-turbo")
        if model and model not in chat_provider.supported_models:
            console.print(f"[red]Error: Model '{model}' not supported by provider '{provider or 'default'}'[/red]")
            console.print(f"Supported models: {', '.join(chat_provider.supported_models)}")
            raise typer.Exit(1)
        
        # Create session and send message
        session = ChatSession(chat_provider, used_model)
        await session.send_message(prompt, display_prefixes=False)
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
        raise typer.Exit(1)
    except Exception as e:
        logger.exception("Error in one-shot chat")
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

async def interactive_chat(provider: Optional[str] = None, model: Optional[str] = None) -> None:
    """Start an interactive chat session."""
    try:
        # Get service registry
        container = DependencyContainer()
        service_registry = container.get_service_registry()
        
        # Get chat provider
        chat_provider = service_registry.get_chat_provider(provider)
        logger.debug(f"Using provider: {chat_provider.__class__.__name__}")
        
        # Validate model
        used_model = model or (chat_provider.supported_models[0] if chat_provider.supported_models else "gpt-3.5-turbo")
        if model and model not in chat_provider.supported_models:
            console.print(f"[red]Error: Model '{model}' not supported by provider '{provider or 'default'}'[/red]")
            console.print(f"Supported models: {{' '.join(chat_provider.supported_models)}}")
            raise typer.Exit(1)
        
        # Create session
        session = ChatSession(chat_provider, used_model)
        
        # Show welcome message
        welcome_text = f"""
[bold]Welcome to Praxis Chat![/bold]

You're chatting with [cyan]{chat_provider.__class__.__name__}[/cyan] using model [cyan]{session.model}[/cyan].

Type [cyan]/help[/cyan] for available commands or [cyan]/bye[/cyan] to exit.
Press [cyan]Ctrl+C[/cyan] to interrupt a response, [cyan]Ctrl+D[/cyan] to exit.
        """
        console.print(Panel(welcome_text.strip(), title="Praxis Chat"))
        
        # Main chat loop
        while True:
            try:
                # Get user input
                user_input = Prompt.ask("\n[bold blue]You[/bold blue]")
                
                # Skip empty input
                if not user_input.strip():
                    continue
                
                # Handle commands
                if user_input.startswith('/'):
                    command = user_input.lower().strip()
                    
                    if command in ['/bye', '/exit']:
                        console.print("[yellow]Goodbye![/yellow]")
                        break
                    elif command == '/clear':
                        session.clear_history()
                        continue
                    elif command == '/help':
                        session.show_help()
                        continue
                    elif command == '/status':
                        session.show_status()
                        continue
                    else:
                        console.print(f"[red]Unknown command: {command}[/red]")
                        console.print("Type [cyan]/help[/cyan] for available commands.")
                        continue
                
                # Send message to AI
                await session.send_message(user_input)
                
            except KeyboardInterrupt:
                # Handle Ctrl+C gracefully
                console.print("\n[yellow]Use /bye or /exit to quit.[/yellow]")
                continue
            except EOFError:
                # Handle Ctrl+D gracefully
                console.print("\n[yellow]Goodbye![/yellow]")
                break
                
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye![/yellow]")
        raise typer.Exit(0)
    except Exception as e:
        logger.exception("Error in interactive chat")
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1) 