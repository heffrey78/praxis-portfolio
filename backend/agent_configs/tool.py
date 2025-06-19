# Stub module that provides minimal ``FunctionTool`` implementation and the
# ``function_tool`` decorator used by `PluginToolAdapter`.  The real
# implementation from the OpenAI *agents* framework offers a rich set of
# features, but for our purposes we only need objects that can be instantiated
# and introspected without errors.

from __future__ import annotations

from typing import Any, Callable, Optional


class FunctionTool:  # noqa: D101 – simple placeholder
    def __init__(
        self,
        func: Callable[..., Any],
        name_override: Optional[str] = None,
        description_override: Optional[str] = None,
        strict_mode: bool = True,
    ) -> None:  # noqa: D401
        self.func = func
        self.name = name_override or func.__name__
        self.description = description_override or func.__doc__ or ""
        self.strict_mode = strict_mode

    def __call__(self, *args, **kwargs):  # noqa: D401, ANN001, ANN002
        return self.func(*args, **kwargs)


def function_tool(
    func: Callable[..., Any],
    *,
    name_override: Optional[str] = None,
    description_override: Optional[str] = None,
    strict_mode: bool = True,
) -> FunctionTool:  # noqa: D401
    """Decorator replacement that returns a ``FunctionTool`` wrapper."""

    return FunctionTool(
        func,
        name_override=name_override,
        description_override=description_override,
        strict_mode=strict_mode,
    )


__all__ = ["FunctionTool", "function_tool"]
