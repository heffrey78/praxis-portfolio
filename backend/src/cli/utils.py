"""Shared utilities for CLI commands."""
import logging
import typer
from typing import Callable
from src.core.logging import setup_logging

# Get logger but don't configure it here
logger = logging.getLogger('praxis')

def add_debug_option(app: typer.Typer) -> None:
    """Add debug option to a Typer app."""
    @app.callback()
    def callback(debug: bool = typer.Option(False, "--debug", help="Enable debug logging")) -> None:
        """Configure global options."""
        setup_logging(debug) 