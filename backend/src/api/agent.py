"""REST API endpoints for agent information."""

import logging
from typing import Any, Dict, List, Optional, Set

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.core.dependency_container import DependencyContainer
from src.services.agent_info_service import (
    AgentInfo as ServiceAgentInfo,
)
from src.services.agent_info_service import (
    AgentInfoService,
)
from src.services.agent_info_service import (
    MCPServerConfig as ServiceMCPServerConfig,
)

logger = logging.getLogger(__name__)


# Define Pydantic models for API responses
class MCPServerConfig(BaseModel):
    """Configuration for an MCP server."""

    name: str = Field(..., description="Name of the MCP server")
    type: str = Field(..., description="Type of MCP server (e.g., 'sse')")
    url: Optional[str] = Field(None, description="URL for the MCP server")
    cache_tools_list: bool = Field(
        default=False, description="Whether to cache the tools list"
    )
    config: Dict[str, Any] = Field(
        default_factory=dict, description="Additional configuration fields"
    )


class AgentInfo(BaseModel):
    """Information about an agent configuration."""

    id: str = Field(..., description="Unique identifier for the agent")
    name: str = Field(..., description="Human-readable name of the agent")
    description: str = Field(..., description="Description of what the agent does")
    default_model: str = Field(
        ..., description="Default language model used by this agent"
    )
    model_settings: Dict[str, Any] = Field(
        default_factory=dict, description="Model configuration settings"
    )
    available_tools: List[str] = Field(
        default_factory=list, description="List of available tools for this agent"
    )
    guardrails: List[str] = Field(
        default_factory=list, description="List of guardrails configured for this agent"
    )
    mcp_servers: List[str] = Field(
        default_factory=list, description="List of MCP server names used by this agent"
    )
    mcp_server_configs: List[MCPServerConfig] = Field(
        default_factory=list, description="Full MCP server configurations"
    )
    handoff_names: List[str] = Field(
        default_factory=list, description="Names of agents this can hand off to"
    )
    supports_streaming: bool = Field(
        default=True, description="Whether this agent supports streaming responses"
    )
    history_storage: str = Field(
        default="file", description="Type of history storage used (file or sqlite)"
    )
    system_prompt: Optional[str] = Field(
        None, description="The system prompt for the agent"
    )
    prompt_filename: Optional[str] = Field(None, description="Source prompt file name")
    is_entry_point: bool = Field(
        default=False,
        description="Whether this agent is the entry point for its configuration",
    )
    parent_configuration: Optional[str] = Field(
        None, description="The configuration directory this agent belongs to"
    )
    handoff_targets: List["AgentInfo"] = Field(
        default_factory=list, description="Full agent info for handoff targets"
    )


# Rebuild model to handle forward reference
AgentInfo.model_rebuild()

# Create router
router = APIRouter(prefix="/agents")


# Define dependencies
def get_agent_info_service() -> AgentInfoService:
    """Get the agent info service from the dependency container."""
    container = DependencyContainer()
    return container.get_agent_info_service()


# Convert service models to API models
def convert_mcp_config_to_api_model(
    mcp_config: ServiceMCPServerConfig,
) -> MCPServerConfig:
    """Convert a service MCPServerConfig to an API MCPServerConfig."""
    return MCPServerConfig(
        name=mcp_config.name,
        type=mcp_config.type,
        url=mcp_config.url,
        cache_tools_list=mcp_config.cache_tools_list,
        config=mcp_config.config,
    )


def convert_to_api_model(
    agent_info: ServiceAgentInfo, visited: Optional[Set[str]] = None
) -> AgentInfo:
    """Convert a service AgentInfo to an API AgentInfo with circular reference protection."""
    if visited is None:
        visited = set()

    # Prevent infinite recursion by checking if we've already processed this agent
    if agent_info.id in visited:
        # Return a minimal version without handoff_targets to break the cycle
        return AgentInfo(
            id=agent_info.id,
            name=agent_info.name,
            description=agent_info.description,
            default_model=agent_info.default_model,
            model_settings=agent_info.model_settings,
            available_tools=agent_info.available_tools,
            guardrails=agent_info.guardrails,
            mcp_servers=agent_info.mcp_servers,
            mcp_server_configs=[
                convert_mcp_config_to_api_model(config)
                for config in agent_info.mcp_server_configs
            ],
            handoff_names=agent_info.handoff_names,
            supports_streaming=agent_info.supports_streaming,
            history_storage=agent_info.history_storage,
            system_prompt=agent_info.system_prompt,
            prompt_filename=agent_info.prompt_filename,
            is_entry_point=agent_info.is_entry_point,
            parent_configuration=agent_info.parent_configuration,
            handoff_targets=[],  # Empty to break circular reference
        )

    # Add this agent to visited set
    visited.add(agent_info.id)

    # Convert handoff targets recursively with the visited set
    handoff_targets = [
        convert_to_api_model(info, visited) for info in agent_info.handoff_targets
    ]

    return AgentInfo(
        id=agent_info.id,
        name=agent_info.name,
        description=agent_info.description,
        default_model=agent_info.default_model,
        model_settings=agent_info.model_settings,
        available_tools=agent_info.available_tools,
        guardrails=agent_info.guardrails,
        mcp_servers=agent_info.mcp_servers,
        mcp_server_configs=[
            convert_mcp_config_to_api_model(config)
            for config in agent_info.mcp_server_configs
        ],
        handoff_names=agent_info.handoff_names,
        supports_streaming=agent_info.supports_streaming,
        history_storage=agent_info.history_storage,
        system_prompt=agent_info.system_prompt,
        prompt_filename=agent_info.prompt_filename,
        is_entry_point=agent_info.is_entry_point,
        parent_configuration=agent_info.parent_configuration,
        handoff_targets=handoff_targets,
    )


# Define API endpoints
@router.get("/", response_model=List[AgentInfo])
async def get_agents(
    agent_service: AgentInfoService = Depends(get_agent_info_service),
) -> List[AgentInfo]:
    """
    Get information about all available agents.

    Returns:
        A list of agent information objects.
    """
    agent_infos = agent_service.get_all_agents()
    return [convert_to_api_model(info) for info in agent_infos]


@router.get("/{agent_id}", response_model=AgentInfo)
async def get_agent(
    agent_id: str, agent_service: AgentInfoService = Depends(get_agent_info_service)
) -> AgentInfo:
    """
    Get detailed information about a specific agent.

    Args:
        agent_id: The unique identifier of the agent

    Returns:
        Detailed agent information

    Raises:
        HTTPException: If agent not found
    """
    try:
        agent_info = agent_service.get_agent_by_id(agent_id)
        if agent_info is None:
            raise HTTPException(
                status_code=404, detail=f"Agent with ID '{agent_id}' not found"
            )

        return convert_to_api_model(agent_info)
    except Exception as e:
        logger.error(f"Error fetching agent {agent_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error while fetching agent: {str(e)}",
        ) from e


@router.get("/entry-points/", response_model=List[AgentInfo])
async def get_entry_point_agents(
    agent_service: AgentInfoService = Depends(get_agent_info_service),
) -> List[AgentInfo]:
    """
    Get all agents that are entry points for their configurations.

    Returns:
        List of entry point agent information
    """
    try:
        agents = agent_service.get_entry_point_agents()
        return [convert_to_api_model(agent) for agent in agents]
    except Exception as e:
        logger.error(f"Error fetching entry point agents: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error while fetching entry point agents: {str(e)}",
        ) from e


@router.get("/by-configuration/{configuration_name}", response_model=List[AgentInfo])
async def get_agents_by_configuration(
    configuration_name: str,
    agent_service: AgentInfoService = Depends(get_agent_info_service),
) -> List[AgentInfo]:
    """
    Get all agents belonging to a specific configuration.

    Args:
        configuration_name: The name of the configuration

    Returns:
        List of agents in the configuration
    """
    try:
        agents = agent_service.get_agents_by_configuration(configuration_name)
        return [convert_to_api_model(agent) for agent in agents]
    except Exception as e:
        logger.error(
            f"Error fetching agents for configuration {configuration_name}: {e}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error while fetching agents for configuration: {str(e)}",
        ) from e


@router.get("/configurations/", response_model=List[str])
async def get_configuration_names(
    agent_service: AgentInfoService = Depends(get_agent_info_service),
) -> List[str]:
    """
    Get all available configuration names.

    Returns:
        List of configuration names
    """
    try:
        return agent_service.get_configuration_names()
    except Exception as e:
        logger.error(f"Error fetching configuration names: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error while fetching configuration names: {str(e)}",
        ) from e


@router.post("/{agent_id}/refresh", response_model=dict)
async def refresh_agent_cache(
    agent_id: str, agent_service: AgentInfoService = Depends(get_agent_info_service)
) -> Dict[str, str]:
    """
    Refresh the agent cache to pick up configuration changes.

    Args:
        agent_id: The agent identifier (for future use, currently refreshes all)

    Returns:
        Status message.
    """
    agent_service.refresh_cache()
    return {"message": "Agent cache refreshed successfully"}
