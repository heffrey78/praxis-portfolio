"""Agent factory for creating agents from configurations."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from openai_agents import Agent, ModelSettings
    from openai_agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX
except ImportError:
    # Fallback for test environments
    from typing import Any

    Agent = Any
    ModelSettings = Any
    RECOMMENDED_PROMPT_PREFIX = ""

from .config.agent_config_loader import AgentConfigLoader
from .mcp.mcp_server_manager import MCPServerManager
from .registries.guardrail_registry import GuardrailRegistry
from .registries.plugin_tool_adapter import PluginToolAdapter
from .registries.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


class AgentFactory:
    """Creates agents from configurations."""

    def __init__(
        self,
        config_loader: AgentConfigLoader,
        tool_registry: ToolRegistry,
        guardrail_registry: GuardrailRegistry,
        mcp_manager: MCPServerManager,
        artifact_manager: Optional[Any] = None,
    ):
        """
        Initialize agent factory with dependencies.

        Args:
            config_loader: Loads agent configurations
            tool_registry: Registry of available tools
            guardrail_registry: Registry of available guardrails
            mcp_manager: MCP server connection manager
            artifact_manager: Optional artifact manager for plugin tools
        """
        self.config_loader = config_loader
        self.tool_registry = tool_registry
        self.guardrail_registry = guardrail_registry
        self.mcp_manager = mcp_manager

        # Initialize plugin tool adapter
        self.plugin_tool_adapter = PluginToolAdapter(artifact_manager)

    async def create_agents(self, config: Dict[str, Any]) -> Dict[str, Agent]:
        """
        Create all agents from a configuration.

        Args:
            config: Full agent configuration dict

        Returns:
            Dictionary mapping agent names to Agent instances
        """
        agents_config = config.get("agents", [])
        agent_dir = config.get("_agent_dir")

        if not agent_dir:
            raise ValueError("Agent directory not found in config")

        # Connect MCP servers first
        await self.mcp_manager.connect_all()

        # Two-pass approach for handling handoffs
        temp_agents_data = self._prepare_agents_data(agents_config, agent_dir)
        agent_map = self._create_agents_with_handoffs(temp_agents_data)

        return agent_map

    def _prepare_agents_data(
        self, agents_config: List[Dict[str, Any]], agent_dir: Path
    ) -> Dict[str, Dict[str, Any]]:
        """First pass: prepare agent data."""
        temp_agents_data = {}

        for i, agent_config in enumerate(agents_config):
            name = agent_config.get("name")
            if not name:
                logger.warning(
                    f"Warning: Skipping agent config at index {i} due to missing 'name'."
                )
                continue

            # Load prompt (can be inline text or external file)
            prompt_value = agent_config.get("prompt")
            if prompt_value:
                try:
                    prompt_text = self.config_loader.load_prompt(
                        agent_dir, prompt_value
                    )
                    instructions = f"{RECOMMENDED_PROMPT_PREFIX}\n{prompt_text}".strip()
                except Exception as e:
                    logger.warning(f"Error loading prompt for {name}: {e}")
                    instructions = f"Error loading prompt for {name}"
            else:
                instructions = f"No prompt specified for {name}"

            # Resolve tools
            resolved_tools: List[Any] = []
            tool_names = agent_config.get("tools", [])
            for tool_name in tool_names:
                if isinstance(tool_name, str):
                    # First check if it's a regular tool
                    tool_func = self.tool_registry.get(tool_name)
                    if tool_func:
                        resolved_tools.append(tool_func)
                    else:
                        # Try to create it as a plugin tool
                        plugin_tool = self.plugin_tool_adapter.create_tool_from_plugin(
                            tool_name
                        )
                        if plugin_tool:
                            resolved_tools.append(plugin_tool)
                            logger.warning(
                                f"Registered plugin '{tool_name}' as tool for agent '{name}'"
                            )
                        else:
                            logger.warning(
                                f"Warning: Tool '{tool_name}' for agent '{name}' not found"
                            )

            # Get model
            model = agent_config.get("model", "gpt-4")

            # Store agent data
            temp_agents_data[name] = {
                "name": name,
                "instructions": instructions,
                "tools": resolved_tools,
                "model": model,
                "model_settings_dict": agent_config.get("model_settings", {}),
                "handoff_description": agent_config.get("handoff_description", ""),
                "handoff_names": agent_config.get("handoff_names", []),
                "output_guardrails": agent_config.get("output_guardrails", []),
                "mcp_server_names": agent_config.get("mcp_server_names", []),
            }

        return temp_agents_data

    def _create_agents_with_handoffs(
        self, temp_agents_data: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Agent]:
        """Second pass: create agents with handoffs and guardrails."""
        # First create base agents
        temp_agents = {}
        for name, data in temp_agents_data.items():
            try:
                agent = Agent(
                    name=data["name"],
                    instructions=data["instructions"],
                    tools=data["tools"],
                    model=data["model"],
                    handoff_description=data["handoff_description"],
                )
                temp_agents[name] = agent
            except Exception as e:
                logger.warning(f"Error creating base agent '{name}': {e}")

        # Now add handoffs and guardrails
        agent_map = {}
        for name, base_agent in temp_agents.items():
            agent_data = temp_agents_data[name]

            # Resolve handoffs
            handoff_targets = []
            for target_name in agent_data.get("handoff_names", []):
                if isinstance(target_name, str) and target_name in temp_agents:
                    handoff_targets.append(temp_agents[target_name])
                else:
                    logger.warning(
                        f"Warning: Handoff target '{target_name}' not found for agent '{name}'"
                    )

            # Resolve guardrails
            resolved_guardrails = []
            for guardrail_name in agent_data.get("output_guardrails", []):
                if isinstance(guardrail_name, str):
                    guardrail_func = self.guardrail_registry.get(guardrail_name)
                    if guardrail_func:
                        resolved_guardrails.append(guardrail_func)
                    else:
                        logger.warning(
                            f"Warning: Guardrail '{guardrail_name}' for agent '{name}' not found"
                        )

            # Create ModelSettings
            model_settings = ModelSettings(**agent_data.get("model_settings_dict", {}))

            # Resolve MCP servers to actual instances
            mcp_server_names = agent_data.get("mcp_server_names", [])
            mcp_servers = []
            for server_name in mcp_server_names:
                server = self.mcp_manager.get_server(server_name)
                if server:
                    mcp_servers.append(server)
                else:
                    logger.warning(
                        f"Warning: MCP server '{server_name}' not found for agent '{name}'"
                    )

            # Create final agent
            try:
                final_agent = Agent(
                    name=base_agent.name,
                    instructions=base_agent.instructions,
                    tools=base_agent.tools,
                    handoffs=handoff_targets,
                    output_guardrails=resolved_guardrails,
                    mcp_servers=mcp_servers,  # Pass actual server instances
                    model=base_agent.model,
                    model_settings=model_settings,
                    handoff_description=base_agent.handoff_description,
                )
                agent_map[name] = final_agent
            except Exception as e:
                logger.warning(f"Error creating final agent '{name}': {e}")

        return agent_map
