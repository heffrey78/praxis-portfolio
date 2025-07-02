"""Simple multiline input handler for interactive CLI sessions."""

from typing import Optional

from rich.console import Console


class SimpleMultilineInput:
    """Handle multiline input with simple, clean formatting."""

    def __init__(self, console: Console) -> None:
        """Initialize multiline input handler.

        Args:
            console: Rich console instance
        """
        self.console = console

    def get_input(self) -> Optional[str]:
        """Get single-line input with simple > prompt.

        Shows a simple prompt with:
        - > indicator
        - Enter to submit immediately
        - Ctrl+C to cancel

        Note: True multiline with Shift+Enter requires a more advanced terminal library.
        For now, this is single-line input only.

        Returns:
            User input as string, or None if cancelled
        """
        # Add spacing before prompt
        self.console.print()  # Empty line for spacing

        try:
            # Show > prompt
            self.console.print("[dim]>[/dim] ", end="")

            # Get input - Enter always submits
            line = input()

            # Add spacing after input
            self.console.print()  # Empty line for better spacing

            return line

        except (EOFError, KeyboardInterrupt):
            # User cancelled
            self.console.print("\n[yellow]Input cancelled[/yellow]")
            return None
