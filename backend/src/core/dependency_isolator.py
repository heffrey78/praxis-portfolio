"""Stub implementation for per-plugin dependency isolation.

The full virtual-environment / PEP 582 isolation strategy described in
TASK-20250119-08 is not implemented yet.  This placeholder keeps the
public API stable so that callers can start wiring it up without
failing imports.
"""

from __future__ import annotations

import contextlib
import importlib
import logging
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Iterator

logger = logging.getLogger(__name__)


class DependencyIsolator:  # noqa: D101 – self-documenting placeholder.
    def __init__(self, env_root: Path | None = None) -> None:  # noqa: D401
        self.env_root = env_root or Path.home() / ".praxis_plugin_envs"

    # ------------------------------------------------------------------
    # Context-manager API (no-op for now)
    # ------------------------------------------------------------------

    def activate(self, plugin_name: str) -> contextlib.AbstractContextManager[None]:  # noqa: D401
        """Return a context-manager that *would* activate the plugin env."""

        @contextlib.contextmanager
        def _noop() -> Iterator[None]:
            logger.debug("[DependencyIsolator] activate noop for %s", plugin_name)
            yield

        return _noop()

    # Future public helpers -------------------------------------------------

    def ensure_env(self, plugin_name: str) -> Path:  # noqa: D401
        """Ensure the virtual-env exists and return its path (noop)."""
        env_path = self.env_root / plugin_name
        env_path.mkdir(parents=True, exist_ok=True)
        return env_path
