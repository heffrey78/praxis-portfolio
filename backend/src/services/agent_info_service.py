"""Service for managing agent information and metadata."""
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
import yaml
import logging

logger = logging.getLogger(__name__)


@dataclass
class AgentInfo:
    """Information about an agent configuration."""
    id: str  # Agent configuration name (directory name)
    name: str
    description: str
    default_model: str
    available_tools: List[str]
    guardrails: List[str]
    mcp_servers: List[str]
    supports_streaming: bool = True
    history_storage: str = "file"  # "file" or "sqlite"


class AgentInfoService:
    """Service for discovering and providing information about available agents."""
    
    def __init__(self, agents_base_path: Path = Path("agents")):
        """
        Initialize the agent info service.
        
        Args:
            agents_base_path: Base path to the agents directory
        """
        self.agents_base_path = Path(agents_base_path)
        self._agents_cache: Optional[Dict[str, AgentInfo]] = None
    
    def _load_agent_config(self, agent_dir: Path) -> Optional[Dict[str, Any]]:
        """Load agent configuration from YAML file."""
        config_path = agent_dir / "agent_config.yaml"
        if not config_path.exists():
            logger.warning(f"No agent_config.yaml found for agent: {agent_dir.name}")
            return None
            
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading config for agent {agent_dir.name}: {e}")
            return None
    
    def _parse_agent_info(self, agent_id: str, config: Dict[str, Any]) -> AgentInfo:
        """Parse agent configuration into AgentInfo dataclass."""
        # Extract tools from config
        tools = []
        if "tools" in config:
            for tool_name, tool_config in config.get("tools", {}).items():
                if tool_config.get("enabled", True):
                    tools.append(tool_name)
        
        # Extract guardrails
        guardrails = []
        if "guardrails" in config:
            for guardrail_name, guardrail_config in config.get("guardrails", {}).items():
                if guardrail_config.get("enabled", True):
                    guardrails.append(guardrail_name)
        
        # Extract MCP servers
        mcp_servers = list(config.get("mcp_servers", {}).keys())
        
        # Get agent metadata
        name = config.get("name", agent_id)
        description = config.get("description", f"Agent configuration: {agent_id}")
        
        # Get default model from agents config
        agents_config = config.get("agents", {})
        default_agent_name = config.get("default_agent_name", "")
        default_model = "gpt-4"  # Default fallback
        
        if default_agent_name and default_agent_name in agents_config:
            default_model = agents_config[default_agent_name].get("model", default_model)
        
        # Get history storage type
        history_storage = config.get("history_storage", "file")
        
        return AgentInfo(
            id=agent_id,
            name=name,
            description=description,
            default_model=default_model,
            available_tools=tools,
            guardrails=guardrails,
            mcp_servers=mcp_servers,
            supports_streaming=True,  # All agents support streaming by default
            history_storage=history_storage
        )
    
    def _discover_agents(self) -> Dict[str, AgentInfo]:
        """Discover all available agents from the filesystem."""
        agents = {}
        
        if not self.agents_base_path.exists():
            logger.warning(f"Agents directory not found: {self.agents_base_path}")
            return agents
        
        # Scan for agent directories
        for agent_dir in self.agents_base_path.iterdir():
            if not agent_dir.is_dir():
                continue
                
            # Skip hidden directories
            if agent_dir.name.startswith('.'):
                continue
            
            # Load agent configuration
            config = self._load_agent_config(agent_dir)
            if config is None:
                continue
            
            # Parse agent info
            try:
                agent_info = self._parse_agent_info(agent_dir.name, config)
                agents[agent_info.id] = agent_info
                logger.info(f"Discovered agent: {agent_info.id}")
            except Exception as e:
                logger.error(f"Error parsing agent {agent_dir.name}: {e}")
                continue
        
        return agents
    
    def get_all_agents(self) -> List[AgentInfo]:
        """Get information about all available agents."""
        if self._agents_cache is None:
            self._agents_cache = self._discover_agents()
        return list(self._agents_cache.values())
    
    def get_agent_by_id(self, agent_id: str) -> Optional[AgentInfo]:
        """Get information about a specific agent by ID."""
        if self._agents_cache is None:
            self._agents_cache = self._discover_agents()
        return self._agents_cache.get(agent_id)
    
    def refresh_cache(self) -> None:
        """Refresh the agents cache by re-discovering agents."""
        self._agents_cache = self._discover_agents() 