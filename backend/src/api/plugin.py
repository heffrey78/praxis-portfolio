"""REST API endpoints for plugin information."""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.core.dependency_container import DependencyContainer
from src.services.plugin_service import PluginInfo as ServicePluginInfo
from src.services.plugin_service import PluginService


# Define Pydantic models for API responses
class TypeInfo(BaseModel):
    """Information about a plugin input or output type."""

    name: str
    type: str
    description: str = ""
    json_schema: Optional[Dict[str, Any]] = Field(
        None, description="JSON schema for complex types"
    )


class ConfigField(BaseModel):
    """Information about a configuration field for a plugin."""

    name: str
    type: str
    required: bool
    description: str = ""
    default_value: Optional[str] = None


class PluginInfo(BaseModel):
    """Comprehensive information about a plugin."""

    id: str
    name: str
    type: str = ""  # Plugin type based on folder (flow, transform, source, interaction)
    input_types: List[TypeInfo]
    output_types: List[TypeInfo]
    config_fields: List[ConfigField]
    description: str = ""
    version: str = ""


# Create router
router = APIRouter(prefix="/plugins")


# Define dependencies
def get_plugin_service() -> PluginService:
    """Get the plugin service from the dependency container."""
    container = DependencyContainer()
    return container.get_plugin_service()


# Convert service models to API models
def convert_to_api_model(plugin_info: ServicePluginInfo) -> PluginInfo:
    """Convert a service PluginInfo to an API PluginInfo."""
    return PluginInfo(
        id=plugin_info.id,
        name=plugin_info.name,
        type=plugin_info.type,
        description=plugin_info.description,
        version=plugin_info.version,
        input_types=[
            TypeInfo(
                name=t.name,
                type=t.type,
                description=t.description,
                json_schema=t.json_schema,
            )
            for t in plugin_info.input_types
        ],
        output_types=[
            TypeInfo(
                name=t.name,
                type=t.type,
                description=t.description,
                json_schema=t.json_schema,
            )
            for t in plugin_info.output_types
        ],
        config_fields=[
            ConfigField(
                name=f.name,
                type=f.type,
                required=f.required,
                description=f.description,
                default_value=f.default_value,
            )
            for f in plugin_info.config_fields
        ],
    )


# Define API endpoints
@router.get("/", response_model=List[PluginInfo])
async def get_plugins(
    plugin_service: PluginService = Depends(get_plugin_service),
) -> List[PluginInfo]:
    """
    Get information about all available plugins.

    Returns:
        A list of plugin information objects.
    """
    plugin_infos = plugin_service.get_all_plugin_info()
    return [convert_to_api_model(info) for info in plugin_infos]


@router.get("/{plugin_id}", response_model=PluginInfo)
async def get_plugin(
    plugin_id: str, plugin_service: PluginService = Depends(get_plugin_service)
) -> PluginInfo:
    """
    Get information about a specific plugin by ID.

    Args:
        plugin_id: The plugin identifier

    Returns:
        Detailed plugin information.

    Raises:
        HTTPException: If the plugin is not found.
    """
    plugin_info = plugin_service.get_plugin_info_by_id(plugin_id)
    if plugin_info is None:
        raise HTTPException(status_code=404, detail=f"Plugin '{plugin_id}' not found")

    return convert_to_api_model(plugin_info)
