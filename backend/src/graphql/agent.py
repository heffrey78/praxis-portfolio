"""GraphQL resolvers and types for agent information."""
from typing import List, Optional, Dict, Any
import logging
import strawberry
from strawberry.types import Info

from src.graphql.context import GraphQLContext
from src.services.agent_info_service import AgentInfoService, AgentInfo, MCPServerConfig

logger = logging.getLogger(__name__)

# Convert our dataclasses to strawberry types
@strawberry.type
class GQLMCPServerConfig:
    """Configuration for an MCP server."""
    name: str
    type: str
    url: Optional[str] = None
    cache_tools_list: bool = False
    config: strawberry.scalars.JSON  # Use JSON scalar for Dict[str, Any]


@strawberry.type
class GQLAgentInfo:
    """Information about an agent configuration."""
    id: str
    name: str
    description: str
    default_model: str
    model_settings: strawberry.scalars.JSON  # Use JSON scalar for Dict[str, Any]
    available_tools: List[str]
    guardrails: List[str]
    mcp_servers: List[str]
    mcp_server_configs: List[GQLMCPServerConfig]
    handoff_names: List[str]
    supports_streaming: bool = True
    history_storage: str = "file"
    system_prompt: Optional[str] = None
    prompt_filename: Optional[str] = None


def _convert_mcp_config_to_gql_type(mcp_config: MCPServerConfig) -> GQLMCPServerConfig:
    """Convert MCPServerConfig to GQLMCPServerConfig."""
    return GQLMCPServerConfig(
        name=mcp_config.name,
        type=mcp_config.type,
        url=mcp_config.url,
        cache_tools_list=mcp_config.cache_tools_list,
        config=mcp_config.config
    )


def _convert_to_gql_type(agent_info: AgentInfo) -> GQLAgentInfo:
    """Convert AgentInfo to GQLAgentInfo."""
    return GQLAgentInfo(
        id=agent_info.id,
        name=agent_info.name,
        description=agent_info.description,
        default_model=agent_info.default_model,
        model_settings=agent_info.model_settings,
        available_tools=agent_info.available_tools,
        guardrails=agent_info.guardrails,
        mcp_servers=agent_info.mcp_servers,
        mcp_server_configs=[_convert_mcp_config_to_gql_type(config) for config in agent_info.mcp_server_configs],
        handoff_names=agent_info.handoff_names,
        supports_streaming=agent_info.supports_streaming,
        history_storage=agent_info.history_storage,
        system_prompt=agent_info.system_prompt,
        prompt_filename=agent_info.prompt_filename
    )


@strawberry.type
class AgentQuery:
    @strawberry.field
    async def agents(self, info: Info) -> List[GQLAgentInfo]:
        """
        Get information about all available agents.
        
        Returns:
            A list of agent information objects.
        """
        context = info.context
        container = context.container
        
        # Get the agent info service from the container
        agent_service = container.get_agent_info_service()
        
        # Get all agent info and convert to GraphQL types
        agent_infos = agent_service.get_all_agents()
        return [_convert_to_gql_type(agent_info) for agent_info in agent_infos]

    @strawberry.field
    async def agent(self, info: Info, id: str) -> Optional[GQLAgentInfo]:
        """
        Get information about a specific agent by ID.
        
        Args:
            id: The agent identifier
            
        Returns:
            Detailed agent information or None if agent not found
        """
        context = info.context
        container = context.container
        
        # Get the agent info service from the container
        agent_service = container.get_agent_info_service()
        
        # Get agent info and convert to GraphQL type
        agent_info = agent_service.get_agent_by_id(id)
        if agent_info is None:
            return None
            
        return _convert_to_gql_type(agent_info) 