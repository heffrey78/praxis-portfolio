"""Plugin capability enforcer for runtime security checks.

This module provides decorators and utilities for plugins to declare
and check their capability requirements at runtime.
"""

import functools
import inspect
from typing import Any, Callable, Dict, List, Optional, Set, TypeVar, Union

from src.core.plugin_manifest import PluginCapability as Capability
from src.core.plugin_sandbox import CapabilityViolationError

F = TypeVar("F", bound=Callable[..., Any])


class CapabilityEnforcer:
    """Enforces capability requirements at runtime.

    Provides decorators and utilities for plugins to declare their
    capability requirements and check them at runtime.
    """

    def __init__(self, plugin_name: str, granted_capabilities: Set[str]) -> None:
        """Initialize capability enforcer.

        Args:
            plugin_name: Name of plugin
            granted_capabilities: Set of capability names granted to plugin
        """
        self.plugin_name = plugin_name
        self.granted_capabilities = granted_capabilities

    def has_capability(self, capability: str) -> bool:
        """Check if plugin has a specific capability.

        Args:
            capability: Capability name to check

        Returns:
            True if capability is granted
        """
        return capability in self.granted_capabilities

    def check_capability(self, capability: str, action: Optional[str] = None) -> None:
        """Check capability and raise if not granted.

        Args:
            capability: Capability name to check
            action: Optional action description

        Raises:
            CapabilityViolationError: If capability not granted
        """
        if not self.has_capability(capability):
            action_desc = action or f"action requiring {capability}"
            raise CapabilityViolationError(capability, action_desc, self.plugin_name)

    def require_capability(self, capability: Union[str, List[str]]) -> Callable[[F], F]:
        """Decorator to require capability for function execution.

        Args:
            capability: Required capability name(s)

        Returns:
            Decorator function
        """
        capabilities = [capability] if isinstance(capability, str) else capability

        def decorator(func: F) -> F:
            @functools.wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                for cap in capabilities:
                    self.check_capability(cap, f"calling {func.__name__}")
                return func(*args, **kwargs)

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                for cap in capabilities:
                    self.check_capability(cap, f"calling {func.__name__}")
                return await func(*args, **kwargs)

            # Return appropriate wrapper based on function type
            if inspect.iscoroutinefunction(func):
                return async_wrapper  # type: ignore
            return wrapper  # type: ignore

        return decorator

    def require_any_capability(self, capabilities: List[str]) -> Callable[[F], F]:
        """Decorator to require at least one of the specified capabilities.

        Args:
            capabilities: List of capability names (any one is sufficient)

        Returns:
            Decorator function
        """

        def decorator(func: F) -> F:
            @functools.wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                if not any(self.has_capability(cap) for cap in capabilities):
                    raise CapabilityViolationError(
                        " or ".join(capabilities),
                        f"calling {func.__name__}",
                        self.plugin_name,
                    )
                return func(*args, **kwargs)

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                if not any(self.has_capability(cap) for cap in capabilities):
                    raise CapabilityViolationError(
                        " or ".join(capabilities),
                        f"calling {func.__name__}",
                        self.plugin_name,
                    )
                return await func(*args, **kwargs)

            # Return appropriate wrapper based on function type
            if inspect.iscoroutinefunction(func):
                return async_wrapper  # type: ignore
            return wrapper  # type: ignore

        return decorator

    def require_all_capabilities(self, capabilities: List[str]) -> Callable[[F], F]:
        """Decorator to require all specified capabilities.

        Args:
            capabilities: List of capability names (all required)

        Returns:
            Decorator function
        """

        def decorator(func: F) -> F:
            @functools.wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                for cap in capabilities:
                    self.check_capability(cap, f"calling {func.__name__}")
                return func(*args, **kwargs)

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                for cap in capabilities:
                    self.check_capability(cap, f"calling {func.__name__}")
                return await func(*args, **kwargs)

            # Return appropriate wrapper based on function type
            if inspect.iscoroutinefunction(func):
                return async_wrapper  # type: ignore
            return wrapper  # type: ignore

        return decorator

    @classmethod
    def from_capabilities(
        cls, plugin_name: str, capabilities: List[Capability]
    ) -> "CapabilityEnforcer":
        """Create enforcer from capability objects.

        Args:
            plugin_name: Name of plugin
            capabilities: List of Capability objects

        Returns:
            Configured capability enforcer
        """
        capability_names = {cap.name for cap in capabilities}
        return cls(plugin_name, capability_names)


# Plugin helper functions for capability checking


def requires_capability(capability: Union[str, List[str]]) -> Callable[[F], F]:
    """Decorator for plugin methods that require specific capabilities.

    This is a convenience decorator that plugins can use to annotate
    their methods with capability requirements. The actual enforcement
    happens when the plugin is executed within a sandbox.

    Args:
        capability: Required capability name(s)

    Returns:
        Decorator function
    """
    capabilities = [capability] if isinstance(capability, str) else capability

    def decorator(func: F) -> F:
        # Store capability requirements as function attribute
        func._required_capabilities = getattr(func, "_required_capabilities", set())  # type: ignore
        func._required_capabilities.update(capabilities)  # type: ignore
        return func

    return decorator


def get_method_capabilities(obj: Any) -> Dict[str, Set[str]]:
    """Extract capability requirements from object methods.

    Args:
        obj: Object to inspect

    Returns:
        Dictionary mapping method names to required capabilities
    """
    import inspect

    capabilities = {}

    for name, method in inspect.getmembers(obj, inspect.ismethod):
        # Check if the method has required capabilities attached
        # This is set by the @require_capability decorator
        caps = getattr(method, "_required_capabilities", None)
        if caps is not None:
            capabilities[name] = caps

    return capabilities


def validate_plugin_capabilities(
    plugin_class: type, granted_capabilities: Set[str]
) -> List[str]:
    """Validate that a plugin class has all required capabilities.

    Args:
        plugin_class: Plugin class to validate
        granted_capabilities: Set of granted capability names

    Returns:
        List of missing capabilities (empty if all granted)
    """
    # Create a dummy instance to inspect methods
    try:
        # Use a mock for __init__ to avoid side effects
        import unittest.mock

        with unittest.mock.patch.object(plugin_class, "__init__", return_value=None):
            instance = plugin_class()
    except Exception:
        # If we can't create instance, check class methods directly
        instance = plugin_class

    method_capabilities = get_method_capabilities(instance)

    missing = []
    for method_name, required_caps in method_capabilities.items():
        for cap in required_caps:
            if cap not in granted_capabilities:
                missing.append(f"{method_name} requires {cap}")

    return missing
