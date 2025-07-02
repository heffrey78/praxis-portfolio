"""Centralized tool registry for agent tools.

This module provides a unified registry for all tools available to agents,
eliminating duplication and standardizing tool handling.
"""

from __future__ import annotations

import inspect
import logging
from typing import Any, Callable, Dict, List, Optional, Set, Union

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class ToolPermission(BaseModel):
    """Tool permission model."""

    action: str = Field(description="Permission action (e.g., 'read', 'write')")
    resource: str = Field(description="Resource type (e.g., 'file', 'network')")
    scope: Optional[str] = Field(default=None, description="Permission scope")


class ToolSchema(BaseModel):
    """Tool parameter schema."""

    type: str = Field(default="object")
    properties: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)
    additionalProperties: bool = Field(default=False)

    @classmethod
    def from_function(cls, func: Callable) -> "ToolSchema":
        """Generate schema from function signature.

        Args:
            func: Function to analyze

        Returns:
            ToolSchema instance
        """
        sig = inspect.signature(func)
        properties = {}
        required = []

        for name, param in sig.parameters.items():
            # Skip special parameters
            if name in ("self", "cls", "ctx"):
                continue

            # Determine type
            param_type = "string"  # Default
            if param.annotation != inspect.Parameter.empty:
                if param.annotation in (int, float):
                    param_type = "number"
                elif param.annotation is bool:
                    param_type = "boolean"
                elif hasattr(param.annotation, "__origin__"):
                    # Handle generic types
                    origin = param.annotation.__origin__
                    if origin in (list, List):
                        param_type = "array"
                    elif origin in (dict, Dict):
                        param_type = "object"

            properties[name] = {"type": param_type, "description": f"Parameter {name}"}

            # Check if required
            if param.default == inspect.Parameter.empty:
                required.append(name)

        return cls(properties=properties, required=required)


class ToolDefinition(BaseModel):
    """Complete tool definition."""

    id: str = Field(description="Unique tool identifier")
    name: str = Field(description="Display name")
    description: str = Field(description="Tool description for LLM")

    # Function reference (stored as module:function path)
    function_path: str = Field(description="Import path to function")

    # Schema
    params_schema: ToolSchema = Field(description="Parameter schema")

    # Permissions
    permissions: List[ToolPermission] = Field(
        default_factory=list, description="Required permissions"
    )

    # Metadata
    category: str = Field(default="general", description="Tool category")
    tags: List[str] = Field(default_factory=list, description="Search tags")
    version: str = Field(default="1.0.0", description="Tool version")

    # Runtime callable (not serialized)
    _callable: Optional[Callable] = None

    class Config:
        underscore_attrs_are_private = True

    def get_callable(self) -> Callable:
        """Get the callable function.

        Returns:
            Callable function

        Raises:
            ImportError: If function cannot be imported
        """
        if self._callable is None:
            # Import the function
            module_path, func_name = self.function_path.rsplit(":", 1)
            module = __import__(module_path, fromlist=[func_name])
            self._callable = getattr(module, func_name)

        # Type assertion to ensure we never return None
        assert self._callable is not None
        return self._callable


class ToolRegistry:
    """Central registry for all available tools."""

    def __init__(self) -> None:
        """Initialize the registry."""
        self._tools: Dict[str, ToolDefinition] = {}
        self._categories: Dict[str, Set[str]] = {}
        self._tags: Dict[str, Set[str]] = {}

    def register(
        self,
        id: str,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        schema: Optional[Union[Dict[str, Any], ToolSchema]] = None,
        permissions: Optional[List[ToolPermission]] = None,
        category: str = "general",
        tags: Optional[List[str]] = None,
    ) -> ToolDefinition:
        """Register a tool.

        Args:
            id: Unique identifier
            func: Callable function
            name: Display name (defaults to function name)
            description: Tool description (defaults to docstring)
            schema: Parameter schema (auto-generated if not provided)
            permissions: Required permissions
            category: Tool category
            tags: Search tags

        Returns:
            Registered ToolDefinition

        Raises:
            ValueError: If tool ID already registered
        """
        if id in self._tools:
            raise ValueError(f"Tool '{id}' already registered")

        # Auto-generate missing fields
        if name is None:
            name = func.__name__.replace("_", " ").title()

        if description is None:
            description = inspect.getdoc(func) or f"Tool {name}"
            # Take first line of docstring
            description = description.split("\n")[0]

        if schema is None:
            schema = ToolSchema.from_function(func)
        elif isinstance(schema, dict):
            schema = ToolSchema(**schema)

        # Build function path
        module = inspect.getmodule(func)
        if module:
            function_path = f"{module.__name__}:{func.__name__}"
        else:
            function_path = f"__main__:{func.__name__}"

        # Create definition
        tool_def = ToolDefinition(
            id=id,
            name=name,
            description=description,
            function_path=function_path,
            params_schema=schema,
            permissions=permissions or [],
            category=category,
            tags=tags or [],
        )

        # Store callable directly
        tool_def._callable = func

        # Register
        self._tools[id] = tool_def

        # Update indices
        self._categories.setdefault(category, set()).add(id)
        for tag in tool_def.tags:
            self._tags.setdefault(tag, set()).add(id)

        logger.info(f"Registered tool '{id}' in category '{category}'")
        return tool_def

    def register_decorator(
        self, id: str, **kwargs: Any
    ) -> Callable[[Callable], Callable]:
        """Decorator for registering tools.

        Args:
            id: Tool identifier
            **kwargs: Additional registration parameters

        Returns:
            Decorator function
        """

        def decorator(func: Callable) -> Callable:
            self.register(id, func, **kwargs)
            return func

        return decorator

    def get(self, id: str) -> Optional[ToolDefinition]:
        """Get a tool by ID.

        Args:
            id: Tool identifier

        Returns:
            ToolDefinition or None if not found
        """
        return self._tools.get(id)

    def get_many(self, ids: List[str]) -> Dict[str, ToolDefinition]:
        """Get multiple tools by ID.

        Args:
            ids: List of tool identifiers

        Returns:
            Dict mapping ID to ToolDefinition (missing IDs excluded)
        """
        return {id: tool for id in ids if (tool := self.get(id)) is not None}

    def list_all(self) -> List[ToolDefinition]:
        """List all registered tools.

        Returns:
            List of all tools
        """
        return list(self._tools.values())

    def list_by_category(self, category: str) -> List[ToolDefinition]:
        """List tools by category.

        Args:
            category: Category name

        Returns:
            List of tools in category
        """
        tool_ids = self._categories.get(category, set())
        return [self._tools[id] for id in tool_ids]

    def list_by_tag(self, tag: str) -> List[ToolDefinition]:
        """List tools by tag.

        Args:
            tag: Tag name

        Returns:
            List of tools with tag
        """
        tool_ids = self._tags.get(tag, set())
        return [self._tools[id] for id in tool_ids]

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> List[ToolDefinition]:
        """Search for tools.

        Args:
            query: Search query (matches name/description)
            category: Filter by category
            tags: Filter by tags (ANY match)

        Returns:
            List of matching tools
        """
        results = []
        query_lower = query.lower()

        for tool in self._tools.values():
            # Category filter
            if category and tool.category != category:
                continue

            # Tag filter
            if tags and not any(tag in tool.tags for tag in tags):
                continue

            # Query match
            if (
                query_lower in tool.name.lower()
                or query_lower in tool.description.lower()
            ):
                results.append(tool)

        return results

    def validate_permissions(
        self, tool_id: str, available_permissions: List[ToolPermission]
    ) -> bool:
        """Check if required permissions are available.

        Args:
            tool_id: Tool identifier
            available_permissions: Permissions available in context

        Returns:
            True if all required permissions are satisfied
        """
        tool = self.get(tool_id)
        if not tool:
            return False

        # Convert to set for comparison
        available = {(p.action, p.resource, p.scope) for p in available_permissions}
        required = {(p.action, p.resource, p.scope) for p in tool.permissions}

        return required.issubset(available)

    def create_function_tool(self, tool_id: str, **config: Any) -> Any:
        """Create a FunctionTool instance for agent use.

        Args:
            tool_id: Tool identifier
            **config: Tool-specific configuration

        Returns:
            FunctionTool instance suitable for agent framework

        Raises:
            ValueError: If tool not found
        """
        from agents.tool import FunctionTool

        tool = self.get(tool_id)
        if not tool:
            raise ValueError(f"Tool '{tool_id}' not found")

        # Get the callable
        func = tool.get_callable()

        # Create wrapper that matches expected signature
        async def tool_wrapper(ctx: Any, params_json: str) -> Any:
            import json

            params = json.loads(params_json) if params_json else {}

            # Apply any tool-specific config
            for key, value in config.items():
                if key not in params:
                    params[key] = value

            # Call the actual function
            if inspect.iscoroutinefunction(func):
                return await func(ctx, **params)
            return func(ctx, **params)

        # Create FunctionTool
        return FunctionTool(
            name=tool.id,
            description=tool.description,
            params_json_schema=tool.params_schema.dict(),
            on_invoke_tool=tool_wrapper,
        )


# Global registry instance
_global_registry = ToolRegistry()


def get_global_registry() -> ToolRegistry:
    """Get the global tool registry.

    Returns:
        Global ToolRegistry instance
    """
    return _global_registry


# Convenience functions
register = _global_registry.register
register_tool = _global_registry.register_decorator
get_tool = _global_registry.get
