"""Service for managing agent information and metadata."""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

logger = logging.getLogger(__name__)


@dataclass
class MCPServerConfig:
    """Configuration for an MCP server."""

    name: str
    type: str
    url: Optional[str] = None
    cache_tools_list: bool = False
    config: Dict[str, Any] = field(default_factory=dict)  # Additional config fields


@dataclass
class AgentInfo:
    """Information about an agent configuration."""

    id: str  # Agent configuration name (directory name or sub-agent ID)
    name: str
    description: str
    default_model: str
    model_settings: Dict[str, Any] = field(
        default_factory=dict
    )  # Model configuration settings
    available_tools: List[str] = field(default_factory=list)
    guardrails: List[str] = field(default_factory=list)
    mcp_servers: List[str] = field(
        default_factory=list
    )  # MCP server names used by this agent
    mcp_server_configs: List[MCPServerConfig] = field(
        default_factory=list
    )  # Full MCP server configurations
    handoff_names: List[str] = field(
        default_factory=list
    )  # Names of agents this can hand off to
    supports_streaming: bool = True
    history_storage: str = "file"  # "file" or "sqlite"
    system_prompt: Optional[str] = None
    prompt_filename: Optional[str] = None  # Source prompt file name
    is_entry_point: bool = (
        False  # Whether this agent is the entry point for its configuration
    )
    parent_configuration: Optional[str] = (
        None  # The configuration directory this agent belongs to
    )
    handoff_targets: List["AgentInfo"] = field(
        default_factory=list
    )  # Full agent info for handoff targets


class AgentInfoService:
    """Service for discovering and providing information about available agents."""

    def __init__(self, agents_base_path: Path = Path("agent_configs")) -> None:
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
            with config_path.open("r") as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Error loading config for agent {agent_dir.name}: {e}")
            return None

    def _parse_mcp_server_configs(
        self, mcp_servers_config: Dict[str, Any]
    ) -> List[MCPServerConfig]:
        """Parse MCP server configurations from the top-level mcp_servers section."""
        mcp_configs = []

        for server_name, server_config in mcp_servers_config.items():
            # Extract standard fields
            server_type = server_config.get("type", "unknown")
            url = server_config.get("url")
            cache_tools_list = server_config.get("cache_tools_list", False)

            # Extract any additional config fields
            additional_config = {
                k: v
                for k, v in server_config.items()
                if k not in ["type", "url", "cache_tools_list"]
            }

            mcp_config = MCPServerConfig(
                name=server_name,
                type=server_type,
                url=url,
                cache_tools_list=cache_tools_list,
                config=additional_config,
            )
            mcp_configs.append(mcp_config)

        return mcp_configs

    def _get_mcp_configs_for_agent(
        self, agent_mcp_names: List[str], all_mcp_configs: List[MCPServerConfig]
    ) -> List[MCPServerConfig]:
        """Get MCP server configurations for the specific MCP servers used by an agent."""
        agent_mcp_configs = []

        for mcp_name in agent_mcp_names:
            # Find the matching MCP config
            for mcp_config in all_mcp_configs:
                if mcp_config.name == mcp_name:
                    agent_mcp_configs.append(mcp_config)
                    break
            else:
                # If no config found, create a minimal one
                logger.warning(
                    f"No configuration found for MCP server '{mcp_name}', creating minimal config"
                )
                agent_mcp_configs.append(MCPServerConfig(name=mcp_name, type="unknown"))

        return agent_mcp_configs

    def _parse_agent_info(
        self, agent_id: str, config: Dict[str, Any]
    ) -> List[AgentInfo]:
        """Parse agent configuration into AgentInfo dataclass(es). Returns a list because there may be multiple sub-agents."""
        # Extract MCP servers from the main config and parse their full configurations
        mcp_servers_config = config.get("mcp_servers", {})
        all_mcp_configs = self._parse_mcp_server_configs(mcp_servers_config)
        mcp_server_names = list(mcp_servers_config.keys())

        # Get history storage type from main config
        history_storage = config.get("history_storage", "file")

        # Get the default agent name (entry point)
        default_agent_name = config.get("default_agent_name")

        # Get the agents list from config
        agents_config = config.get("agents", [])

        # If no agents array, create a single agent entry for backward compatibility
        if not agents_config:
            # Extract tools from main config for backward compatibility
            tools = []
            if "tools" in config:
                for tool_name, tool_config in config.get("tools", {}).items():
                    if tool_config.get("enabled", True):
                        tools.append(tool_name)

            # Extract guardrails from main config for backward compatibility
            guardrails = []
            if "guardrails" in config:
                for guardrail_name, guardrail_config in config.get(
                    "guardrails", {}
                ).items():
                    if guardrail_config.get("enabled", True):
                        guardrails.append(guardrail_name)

            return [
                AgentInfo(
                    id=agent_id,
                    name=config.get("name", agent_id),
                    description=config.get(
                        "description", f"Agent configuration: {agent_id}"
                    ),
                    default_model="gpt-4",  # Default fallback
                    model_settings={},
                    available_tools=tools,
                    guardrails=guardrails,
                    mcp_servers=mcp_server_names,
                    mcp_server_configs=all_mcp_configs,
                    handoff_names=[],
                    supports_streaming=True,
                    history_storage=history_storage,
                    system_prompt=None,
                    prompt_filename=None,
                    is_entry_point=True,  # Single agent is always entry point
                    parent_configuration=agent_id,
                    handoff_targets=[],
                )
            ]

        # Process each sub-agent in the agents array
        agent_infos = []
        for i, agent_config in enumerate(agents_config):
            agent_name = agent_config.get("name", f"Agent {i+1}")

            # Create a unique ID for this sub-agent
            # Convert agent name to a slug for the ID
            name_slug = agent_name.lower().replace(" ", "-").replace("_", "-")
            sub_agent_id = f"{agent_id}-{name_slug}"

            # Extract tools for this sub-agent
            tools = agent_config.get("tools", [])

            # Extract guardrails for this sub-agent
            guardrails = agent_config.get("output_guardrails", [])

            # Get model for this sub-agent
            model = agent_config.get("model", "gpt-4")

            # Get model settings for this sub-agent
            model_settings = agent_config.get("model_settings", {})

            # Get handoff names for this sub-agent
            handoff_names = agent_config.get("handoff_names", [])

            # Get MCP server names for this sub-agent
            agent_mcp_names = agent_config.get("mcp_server_names", [])

            # Get the full MCP configurations for the servers used by this agent
            agent_mcp_configs = self._get_mcp_configs_for_agent(
                agent_mcp_names, all_mcp_configs
            )

            # Check if this agent is the entry point
            is_entry_point = default_agent_name == agent_name

            # Load system prompt for this sub-agent (can be inline or external file)
            prompt_value = agent_config.get("prompt")
            system_prompt_content = None
            prompt_filename = None  # Track if it's from a file for metadata

            if prompt_value:
                try:
                    # Check if it's an external file or inline prompt
                    if prompt_value.endswith((".yaml", ".yml")):
                        # External file mode
                        prompt_filename = prompt_value
                        agent_dir_path = self.agents_base_path / agent_id
                        prompt_path = agent_dir_path / "prompts" / prompt_value
                        if prompt_path.exists():
                            with prompt_path.open("r") as f:
                                prompt_data = yaml.safe_load(f)
                            if prompt_data and "prompt" in prompt_data:
                                system_prompt_content = prompt_data["prompt"].strip()
                                if not system_prompt_content:  # Handle empty prompt
                                    system_prompt_content = None
                                    logger.info(
                                        f"Prompt field for sub-agent {sub_agent_id} is empty in {prompt_value}."
                                    )
                                else:
                                    logger.info(
                                        f"Successfully loaded system prompt for sub-agent {sub_agent_id} from {prompt_value}."
                                    )
                            else:
                                logger.warning(
                                    f"No 'prompt' field found in {prompt_value} for sub-agent {sub_agent_id}"
                                )
                        else:
                            logger.warning(
                                f"Prompt file {prompt_value} not found for sub-agent {sub_agent_id} at {prompt_path}"
                            )
                    else:
                        # Inline prompt mode
                        system_prompt_content = (
                            prompt_value.strip() if prompt_value.strip() else None
                        )
                        if system_prompt_content:
                            logger.info(
                                f"Successfully loaded inline system prompt for sub-agent {sub_agent_id}."
                            )
                        else:
                            logger.warning(
                                f"Inline prompt for sub-agent {sub_agent_id} is empty."
                            )
                except Exception as e:
                    logger.error(
                        f"Error loading system prompt for sub-agent {sub_agent_id}: {e}"
                    )
                    system_prompt_content = None
            else:
                logger.info(f"No prompt specified for sub-agent {sub_agent_id}")

            # Create AgentInfo for this sub-agent
            agent_info = AgentInfo(
                id=sub_agent_id,
                name=agent_name,
                description=agent_config.get(
                    "handoff_description", f"Sub-agent: {agent_name}"
                ),
                default_model=model,
                model_settings=model_settings,
                available_tools=tools,
                guardrails=guardrails,
                mcp_servers=agent_mcp_names,
                mcp_server_configs=agent_mcp_configs,
                handoff_names=handoff_names,
                supports_streaming=True,  # All agents support streaming by default
                history_storage=history_storage,
                system_prompt=system_prompt_content,
                prompt_filename=prompt_filename,
                is_entry_point=is_entry_point,
                parent_configuration=agent_id,
                handoff_targets=[],  # Will be resolved later
            )

            agent_infos.append(agent_info)

        return agent_infos

    def _resolve_handoff_targets(self, agents: Dict[str, AgentInfo]) -> None:
        """Resolve handoff targets for all agents after they've been discovered."""
        for agent in agents.values():
            handoff_targets = []
            for handoff_name in agent.handoff_names:
                # Look for agents with matching names within the same configuration
                for target_agent in agents.values():
                    if (
                        target_agent.parent_configuration == agent.parent_configuration
                        and target_agent.name == handoff_name
                    ):
                        handoff_targets.append(target_agent)
                        break
                else:
                    logger.warning(
                        f"Handoff target '{handoff_name}' not found for agent '{agent.name}' in configuration '{agent.parent_configuration}'"
                    )

            agent.handoff_targets = handoff_targets

    def _discover_agents(self) -> Dict[str, AgentInfo]:
        """Discover all available agents from the filesystem."""
        agents: Dict[str, AgentInfo] = {}

        if not self.agents_base_path.exists():
            logger.warning(f"Agents directory not found: {self.agents_base_path}")
            return agents

        # Scan for agent directories
        for agent_dir in self.agents_base_path.iterdir():
            if not agent_dir.is_dir():
                continue

            # Skip hidden directories
            if agent_dir.name.startswith("."):
                continue

            # Load agent configuration
            config = self._load_agent_config(agent_dir)
            if config is None:
                continue

            # Parse agent info (may return multiple sub-agents)
            try:
                agent_infos = self._parse_agent_info(agent_dir.name, config)
                for agent_info in agent_infos:
                    agents[agent_info.id] = agent_info
                    logger.info(f"Discovered agent: {agent_info.id}")
            except Exception as e:
                logger.error(f"Error parsing agent {agent_dir.name}: {e}")
                continue

        # Resolve handoff targets after all agents are discovered
        self._resolve_handoff_targets(agents)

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

    def get_entry_point_agents(self) -> List[AgentInfo]:
        """Get all agents that are entry points for their configurations."""
        if self._agents_cache is None:
            self._agents_cache = self._discover_agents()
        return [agent for agent in self._agents_cache.values() if agent.is_entry_point]

    def get_agents_by_configuration(self, configuration_name: str) -> List[AgentInfo]:
        """Get all agents belonging to a specific configuration."""
        if self._agents_cache is None:
            self._agents_cache = self._discover_agents()
        return [
            agent
            for agent in self._agents_cache.values()
            if agent.parent_configuration == configuration_name
        ]

    def get_configuration_names(self) -> List[str]:
        """Get all available configuration names."""
        if self._agents_cache is None:
            self._agents_cache = self._discover_agents()
        configurations = set()
        for agent in self._agents_cache.values():
            if agent.parent_configuration:
                configurations.add(agent.parent_configuration)
        return sorted(configurations)

    def refresh_cache(self) -> None:
        """Refresh the agents cache by re-discovering agents."""
        self._agents_cache = self._discover_agents()
