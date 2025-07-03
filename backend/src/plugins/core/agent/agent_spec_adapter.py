"""Adapter to use AgentSpec with the existing agent infrastructure.

This module provides utilities to bridge the new AgentSpec/ToolRegistry
architecture with the existing agent plugin code.
"""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from agents import Agent, ModelSettings

from src.core.agent_spec import AgentSpec, LLMConfig, ToolRef
from src.core.execution_context import ExecutionContext
from src.core.tool_registry import ToolRegistry

if TYPE_CHECKING:
    from agents.tool import Tool

logger = logging.getLogger(__name__)


class AgentSpecAdapter:
    """Adapts AgentSpec to work with existing agent infrastructure."""

    def __init__(self, tool_registry: ToolRegistry) -> None:
        """Initialize the adapter.

        Args:
            tool_registry: Tool registry for resolving tool references
        """
        self.tool_registry = tool_registry

    def create_agent_from_spec(self, spec: AgentSpec) -> Agent:
        """Create an Agent instance from an AgentSpec.

        Args:
            spec: Agent specification

        Returns:
            Configured Agent instance
        """
        # Resolve tools from registry
        tools: List["Tool"] = []
        for tool_ref in spec.tool_refs:
            try:
                function_tool = self.tool_registry.create_function_tool(
                    tool_ref.id, **tool_ref.config
                )
                tools.append(function_tool)
                logger.info(f"Resolved tool '{tool_ref.id}' for agent '{spec.name}'")
            except Exception as e:
                logger.error(f"Failed to resolve tool '{tool_ref.id}': {e}")

        # Create agent with resolved tools
        model_settings = ModelSettings(temperature=spec.llm_config.temperature)

        agent = Agent(
            name=spec.name,
            instructions=spec.prompt,
            model=spec.llm_config.model,
            tools=tools,
            model_settings=model_settings,
        )

        logger.info(f"Created agent '{spec.name}' with {len(tools)} tools from spec")
        return agent

    def update_spec_from_config(
        self, spec: AgentSpec, config: Dict[str, Any], context: ExecutionContext
    ) -> AgentSpec:
        """Update AgentSpec based on plugin configuration.

        Args:
            spec: Base agent specification
            config: Plugin configuration (from pipeline YAML)
            context: Execution context

        Returns:
            Updated AgentSpec
        """
        # Apply any runtime overrides from config
        if "system_prompt_postfix" in config:
            spec.prompt = f"{spec.prompt}\n\n{config['system_prompt_postfix']}"

        if "model_settings" in config:
            for key, value in config["model_settings"].items():
                if hasattr(spec.llm_config, key):
                    setattr(spec.llm_config, key, value)

        # Add pipeline-specific tools if requested
        if config.get("include_pipeline_tools", True) and context.tool_registry:
            # Check if resume_pipeline tool should be added
            has_resume = any(ref.id == "resume_pipeline" for ref in spec.tool_refs)
            if not has_resume:
                from src.core.agent_spec import ToolRef

                spec.tool_refs.append(ToolRef(id="resume_pipeline"))
                logger.info("Added resume_pipeline tool to agent spec")

        return spec

    @staticmethod
    def load_or_create_spec(
        config: Dict[str, Any], _context: ExecutionContext
    ) -> AgentSpec:
        """Load AgentSpec from config or create from legacy format.

        Args:
            config: Agent configuration from pipeline
            context: Execution context

        Returns:
            AgentSpec instance
        """
        # Check if we have a spec file reference
        if "agent_spec_file" in config:
            spec_path = Path(config["agent_spec_file"])
            if not spec_path.is_absolute():
                # Make relative to agent_configs directory
                spec_path = Path("agent_configs") / spec_path
            return AgentSpec.from_yaml(spec_path)

        # Check if we have inline spec
        if "agent_spec" in config:
            return AgentSpec(**config["agent_spec"])

        # Convert from legacy formats
        if "agent_config_file" in config:
            # Load from legacy YAML file
            config_path = Path(config["agent_config_file"])
            if not config_path.is_absolute():
                config_path = Path("agent_configs") / config_path
            return AgentSpec.from_yaml(config_path)

        if "agent_config" in config:
            # Convert inline legacy config
            legacy = config["agent_config"]
            agents = legacy.get("agents", [])
            if agents:
                agent_data = agents[0]
                return AgentSpec(
                    id=legacy.get("default_agent_name", "agent"),
                    name=agent_data.get("name", "Agent"),
                    prompt=agent_data.get("prompt", "You are a helpful assistant"),
                    llm_config=LLMConfig(
                        model=agent_data.get("model", "gpt-4.1-nano"),
                        **agent_data.get("model_settings", {}),
                    ),
                    tool_refs=[
                        ToolRef(id=tool) if isinstance(tool, str) else ToolRef(**tool)
                        for tool in agent_data.get("tools", [])
                    ],
                )

        # Default spec
        return AgentSpec(
            id="default", name="Assistant", prompt="You are a helpful assistant."
        )


def migrate_agent_config_to_spec(
    config_path: Path, output_path: Optional[Path] = None
) -> AgentSpec:
    """Migrate a legacy agent config YAML to AgentSpec format.

    Args:
        config_path: Path to legacy config file
        output_path: Optional path to save migrated spec

    Returns:
        Migrated AgentSpec
    """
    spec = AgentSpec.from_yaml(config_path)

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with Path(output_path).open("w") as f:
            f.write(spec.to_yaml())
        logger.info(f"Migrated agent config to: {output_path}")

    return spec
