"""GraphQL types and resolvers for agent information."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional, cast

import strawberry

if TYPE_CHECKING:
    from strawberry import Info

from src.api.agent import AgentInfo, MCPServerConfig  # noqa: TC001
from src.services.agent_info_service import AgentInfoService

from .scalars import JSONScalar

logger = logging.getLogger(__name__)


# Convert our dataclasses to strawberry types
@strawberry.type
@dataclass
class GQLMCPServerConfig:
    """Configuration for an MCP server."""

    name: str
    type: str
    config: JSONScalar  # Use JSON scalar for Dict[str, Any]
    url: Optional[str] = None
    cache_tools_list: bool = False


@strawberry.type
@dataclass
class GQLAgentInfo:
    """Information about an agent configuration."""

    id: str
    name: str
    description: str
    default_model: str
    model_settings: JSONScalar  # Use JSON scalar for Dict[str, Any]
    available_tools: List[str] = field(default_factory=list)
    guardrails: List[str] = field(default_factory=list)
    mcp_servers: List[str] = field(default_factory=list)
    mcp_server_configs: List[GQLMCPServerConfig] = field(default_factory=list)
    handoff_names: List[str] = field(default_factory=list)
    handoff_targets: List[GQLAgentInfo] = field(default_factory=list)
    supports_streaming: bool = True
    history_storage: str = "file"
    system_prompt: Optional[str] = None
    prompt_filename: Optional[str] = None
    is_entry_point: bool = False
    parent_configuration: Optional[str] = None


def _convert_mcp_config_to_gql_type(mcp_config: MCPServerConfig) -> GQLMCPServerConfig:
    """Convert MCPServerConfig to GQLMCPServerConfig."""
    return GQLMCPServerConfig(
        name=mcp_config.name,
        type=mcp_config.type,
        url=mcp_config.url,
        cache_tools_list=mcp_config.cache_tools_list,
        config=cast(JSONScalar, mcp_config.config),
    )


def _convert_to_gql_type(
    agent_info: AgentInfo, visited: Optional[set[str]] = None
) -> GQLAgentInfo:
    """Convert AgentInfo to GQLAgentInfo with circular reference protection."""
    if visited is None:
        visited = set()

    # Prevent infinite recursion by checking if we've already processed this agent
    if agent_info.id in visited:
        # Return a minimal version without handoff_targets to break the cycle
        return GQLAgentInfo(
            id=agent_info.id,
            name=agent_info.name,
            description=agent_info.description,
            default_model=agent_info.default_model,
            model_settings=cast(JSONScalar, agent_info.model_settings),
            available_tools=agent_info.available_tools,
            guardrails=agent_info.guardrails,
            mcp_servers=agent_info.mcp_servers,
            mcp_server_configs=[
                _convert_mcp_config_to_gql_type(config)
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
        _convert_to_gql_type(target, visited) for target in agent_info.handoff_targets
    ]

    return GQLAgentInfo(
        id=agent_info.id,
        name=agent_info.name,
        description=agent_info.description,
        default_model=agent_info.default_model,
        model_settings=cast(JSONScalar, agent_info.model_settings),
        available_tools=agent_info.available_tools,
        guardrails=agent_info.guardrails,
        mcp_servers=agent_info.mcp_servers,
        mcp_server_configs=[
            _convert_mcp_config_to_gql_type(config)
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


@strawberry.type
class AgentQuery:
    @strawberry.field
    async def agents(self, info: "Info") -> List[GQLAgentInfo]:
        """Get all available agents."""
        try:
            # Get the agent info service from the context
            agent_service = AgentInfoService()

            # Get all agents
            agents = agent_service.get_all_agents()

            # Convert to GraphQL types
            return [_convert_to_gql_type(agent) for agent in agents]  # type: ignore[arg-type]
        except Exception as e:
            logger.error(f"Error fetching agents: {e}")
            raise

    @strawberry.field
    async def agent(self, info: "Info", id: str) -> Optional[GQLAgentInfo]:
        """Get a specific agent by ID."""
        try:
            # Get the agent info service from the context
            agent_service = AgentInfoService()

            # Get the specific agent
            agent = agent_service.get_agent_by_id(id)

            if agent:
                return _convert_to_gql_type(agent)  # type: ignore[arg-type]
            return None
        except Exception as e:
            logger.error(f"Error fetching agent {id}: {e}")
            raise

    @strawberry.field
    async def entry_point_agents(self, info: "Info") -> List[GQLAgentInfo]:
        """Get all agents that are entry points for their configurations."""
        try:
            # Get the agent info service from the context
            agent_service = AgentInfoService()

            # Get entry point agents
            agents = agent_service.get_entry_point_agents()

            # Convert to GraphQL types
            return [_convert_to_gql_type(agent) for agent in agents]  # type: ignore[arg-type]
        except Exception as e:
            logger.error(f"Error fetching entry point agents: {e}")
            raise

    @strawberry.field
    async def agents_by_configuration(
        self, info: "Info", configuration_name: str
    ) -> List[GQLAgentInfo]:
        """Get all agents belonging to a specific configuration."""
        try:
            # Get the agent info service from the context
            agent_service = AgentInfoService()

            # Get agents by configuration
            agents = agent_service.get_agents_by_configuration(configuration_name)

            # Convert to GraphQL types
            return [_convert_to_gql_type(agent) for agent in agents]  # type: ignore[arg-type]
        except Exception as e:
            logger.error(
                f"Error fetching agents for configuration {configuration_name}: {e}"
            )
            raise

    @strawberry.field
    async def configuration_names(self, info: "Info") -> List[str]:
        """Get all available configuration names."""
        try:
            # Get the agent info service from the context
            agent_service = AgentInfoService()

            # Get configuration names
            return agent_service.get_configuration_names()
        except Exception as e:
            logger.error(f"Error fetching configuration names: {e}")
            raise
