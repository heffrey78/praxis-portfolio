"""Provider management for AI services.

This package re-exports concrete provider classes.  Some providers rely
on third-party SDKs that are *optional* dependencies.  To keep the core
codebase importable even when those extras are missing we lazy-import
the providers behind ``try`` blocks and fall back to *stub* shims when
the dependency cannot be satisfied.  The stubs raise
``RuntimeError('Provider not installed')`` at call time so production
code still fails loudly while test code (which usually never invokes
the provider) can import the package without hard requirements.
"""

from __future__ import annotations

import importlib
import types
from typing import TYPE_CHECKING

from .base import ChatProvider, EmbeddingService, ServiceRegistry


def _optional_import(rel_mod: str, attr: str):  # noqa: D401
    """Return the attribute from *name* or create a stub class."""

    try:
        module = importlib.import_module(rel_mod, package=__name__)
        return getattr(module, attr)
    except Exception:  # noqa: BLE001  pragma: no cover – optional path
        # Create a minimal stub that raises on instantiation.
        class _Stub:  # type: ignore[misc]
            def __init__(self, *args, **kwargs):  # noqa: D401
                raise RuntimeError(
                    f"Provider '{attr}' requires extra dependencies. Install the appropriate SDK to use it."
                )

        _Stub.__name__ = attr
        return _Stub


# Optional providers --------------------------------------------------------

OpenAIChatProvider = _optional_import(".openai", "OpenAIChatProvider")
OpenAIEmbeddingService = _optional_import(".openai", "OpenAIEmbeddingService")
OllamaChatProvider = _optional_import(".ollama", "OllamaChatProvider")
AnthropicChatProvider = _optional_import(".anthropic", "AnthropicChatProvider")

# Export list ---------------------------------------------------------------
from .errors import (
    AuthenticationError,
    ContextLengthExceededError,
    InvalidRequestError,
    ModelNotFoundError,
    ProviderError,
    RateLimitError,
    ServiceUnavailableError,
)
from .ollama import OllamaChatProvider
from .openai import OpenAIChatProvider, OpenAIEmbeddingService

# NB: ProviderError and related classes live in errors.py which does not
# import heavy dependencies – so we can safely re-export them here.


__all__ = [
    "ChatProvider",
    "EmbeddingService",
    "ServiceRegistry",
    "OpenAIChatProvider",
    "OpenAIEmbeddingService",
    "OllamaChatProvider",
    "AnthropicChatProvider",
    "ProviderError",
    "AuthenticationError",
    "RateLimitError",
    "ServiceUnavailableError",
    "InvalidRequestError",
    "ModelNotFoundError",
    "ContextLengthExceededError",
]
