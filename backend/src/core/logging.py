"""Centralized logging configuration for src."""
import logging
from typing import Optional

def setup_logging(debug: bool = False, log_format: Optional[str] = None) -> None:
    """Configure all logging for src.
    
    Args:
        debug: If True, sets base logging level to DEBUG. Defaults to False.
        log_format: Optional custom log format string. If None, uses default format.
    """
    # Use provided format or default
    log_format = log_format or '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Remove all existing handlers
    root = logging.getLogger()
    for handler in root.handlers[:]:
        root.removeHandler(handler)
    
    # Base configuration - only show WARNING and above by default
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.WARNING,
        format=log_format,
        force=True  # Ensure we override any existing configuration
    )
    
    # Configure specific loggers
    praxis_logger = logging.getLogger('praxis')
    praxis_logger.setLevel(logging.DEBUG if debug else logging.WARNING)
    
    # Ensure plugin-specific loggers also get the debug level
    plugins_logger = logging.getLogger('praxis.plugins')
    plugins_logger.setLevel(logging.DEBUG if debug else logging.WARNING)
    
    # Remove any existing handlers from praxis logger
    for handler in praxis_logger.handlers[:]:
        praxis_logger.removeHandler(handler)
    
    # Keep httpx at WARNING level unless debug is enabled
    logging.getLogger('httpx').setLevel(logging.DEBUG if debug else logging.WARNING)
    
    # Keep asyncio at WARNING level unless debug is enabled
    logging.getLogger('asyncio').setLevel(logging.DEBUG if debug else logging.WARNING) 