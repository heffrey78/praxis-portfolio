"""REST API endpoints for agent information."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.core.dependency_container import DependencyContainer
from src.services.agent_info_service import AgentInfoService, AgentInfo as ServiceAgentInfo


# Define Pydantic models for API responses
class AgentInfo(BaseModel):
    """Information about an agent configuration."""
    id: str = Field(..., description="Unique identifier for the agent")
    name: str = Field(..., description="Human-readable name of the agent")
    description: str = Field(..., description="Description of what the agent does")
    default_model: str = Field(..., description="Default language model used by this agent")
    available_tools: List[str] = Field(default_factory=list, description="List of available tools for this agent")
    guardrails: List[str] = Field(default_factory=list, description="List of guardrails configured for this agent")
    mcp_servers: List[str] = Field(default_factory=list, description="List of MCP servers available to this agent")
    supports_streaming: bool = Field(default=True, description="Whether this agent supports streaming responses")
    history_storage: str = Field(default="file", description="Type of history storage used (file or sqlite)")


# Create router
router = APIRouter(prefix="/agents", tags=["agents"])


# Define dependencies
def get_agent_info_service():
    """Get the agent info service from the dependency container."""
    container = DependencyContainer()
    return container.get_agent_info_service()


# Convert service model to API model
def convert_to_api_model(agent_info: ServiceAgentInfo) -> AgentInfo:
    """Convert a service AgentInfo to an API AgentInfo."""
    return AgentInfo(
        id=agent_info.id,
        name=agent_info.name,
        description=agent_info.description,
        default_model=agent_info.default_model,
        available_tools=agent_info.available_tools,
        guardrails=agent_info.guardrails,
        mcp_servers=agent_info.mcp_servers,
        supports_streaming=agent_info.supports_streaming,
        history_storage=agent_info.history_storage
    )


# Define API endpoints
@router.get("/", response_model=List[AgentInfo])
async def get_agents(
    agent_service: AgentInfoService = Depends(get_agent_info_service)
):
    """
    Get information about all available agents.
    
    Returns:
        A list of agent information objects.
    """
    agent_infos = agent_service.get_all_agents()
    return [convert_to_api_model(info) for info in agent_infos]


@router.get("/{agent_id}", response_model=AgentInfo)
async def get_agent(
    agent_id: str,
    agent_service: AgentInfoService = Depends(get_agent_info_service)
):
    """
    Get information about a specific agent by ID.
    
    Args:
        agent_id: The agent identifier
    
    Returns:
        Detailed agent information.
    
    Raises:
        HTTPException: If the agent is not found.
    """
    agent_info = agent_service.get_agent_by_id(agent_id)
    if agent_info is None:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    
    return convert_to_api_model(agent_info)


@router.post("/{agent_id}/refresh", response_model=dict)
async def refresh_agent_cache(
    agent_id: str,
    agent_service: AgentInfoService = Depends(get_agent_info_service)
):
    """
    Refresh the agent cache to pick up configuration changes.
    
    Args:
        agent_id: The agent identifier (for future use, currently refreshes all)
    
    Returns:
        Status message.
    """
    agent_service.refresh_cache()
    return {"message": "Agent cache refreshed successfully"} 