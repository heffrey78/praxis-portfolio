"""GraphQL resolvers and types for plugin information."""

import logging
from dataclasses import dataclass, field
from typing import List, Optional

import strawberry
from strawberry.types import Info  # noqa: TC002

from src.services.plugin_service import PluginInfo

logger = logging.getLogger(__name__)


# Convert our dataclasses to strawberry types
@strawberry.type
@dataclass
class GQLTypeInfo:
    """Information about a plugin input or output type."""

    name: str
    type: str
    description: str = ""
    json_schema: Optional[str] = None  # JSON schema as a string (serialized)


@strawberry.type
@dataclass
class GQLConfigField:
    """Information about a configuration field for a plugin."""

    name: str
    type: str
    required: bool
    description: str = ""
    default_value: Optional[str] = None


@strawberry.type
@dataclass
class GQLPluginType:
    """Comprehensive information about a plugin."""

    id: str
    name: str
    type: str = ""  # Plugin type based on folder (flow, transform, source, interaction)
    input_types: List[GQLTypeInfo] = field(default_factory=list)
    output_types: List[GQLTypeInfo] = field(default_factory=list)
    config_fields: List[GQLConfigField] = field(default_factory=list)
    description: str = ""
    version: str = ""


def _convert_to_gql_type(plugin_info: PluginInfo) -> GQLPluginType:
    """Convert PluginInfo to GQLPluginType."""
    import json

    return GQLPluginType(
        id=plugin_info.id,
        name=plugin_info.name,
        type=plugin_info.type,
        description=plugin_info.description,
        version=plugin_info.version,
        input_types=[
            GQLTypeInfo(
                name=t.name,
                type=t.type,
                description=t.description,
                json_schema=json.dumps(t.json_schema) if t.json_schema else None,
            )
            for t in plugin_info.input_types
        ],
        output_types=[
            GQLTypeInfo(
                name=t.name,
                type=t.type,
                description=t.description,
                json_schema=json.dumps(t.json_schema) if t.json_schema else None,
            )
            for t in plugin_info.output_types
        ],
        config_fields=[
            GQLConfigField(
                name=f.name,
                type=f.type,
                required=f.required,
                description=f.description,
                default_value=f.default_value,
            )
            for f in plugin_info.config_fields
        ],
    )


@strawberry.type
class PluginQuery:
    @strawberry.field
    async def plugins(self, info: Info) -> List[GQLPluginType]:
        """
        Get information about all available plugins.

        Returns:
            A list of plugin information objects.
        """
        context = info.context
        container = (
            context.container
            if hasattr(context, "container") and context.container is not None
            else None
        )
        if container is None:
            from src.core.dependency_container import DependencyContainer

            container = DependencyContainer()

        # Get the plugin service from the container
        plugin_service = container.get_plugin_service()

        # Get all plugin info and convert to GraphQL types
        plugin_infos = plugin_service.get_all_plugin_info()
        return [_convert_to_gql_type(plugin_info) for plugin_info in plugin_infos]

    @strawberry.field
    async def plugin(self, info: Info, id: str) -> Optional[GQLPluginType]:
        """
        Get information about a specific plugin by ID.

        Args:
            id: The plugin identifier

        Returns:
            Detailed plugin information or None if plugin not found
        """
        context = info.context
        container = (
            context.container
            if hasattr(context, "container") and context.container is not None
            else None
        )
        if container is None:
            from src.core.dependency_container import DependencyContainer

            container = DependencyContainer()

        # Get the plugin service from the container
        plugin_service = container.get_plugin_service()

        # Get plugin info and convert to GraphQL type
        plugin_info = plugin_service.get_plugin_info_by_id(id)
        if plugin_info is None:
            return None

        return _convert_to_gql_type(plugin_info)
