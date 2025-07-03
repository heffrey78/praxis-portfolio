"""Pipeline-aware agent runner that bypasses the agent service."""

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, cast

import yaml
from agents import Agent, Runner
from agents.tool import FunctionTool, Tool
from openai.types.responses import EasyInputMessageParam

if TYPE_CHECKING:
    from agents import TResponseInputItem

from src.plugins.core.agent.pipeline_tools import PipelineResumeException

logger = logging.getLogger(__name__)


class PipelineAgentRunner:
    """Runs agents with pipeline tools without using the agent service."""

    def __init__(self) -> None:
        """Initialize the runner."""
        self.agents: Dict[str, Agent] = {}
        self.pipeline_tools: Dict[str, FunctionTool] = {}

    def set_pipeline_tools(self, tools: Dict[str, Any]) -> None:
        """Set pipeline tools for agents.

        Args:
            tools: Dictionary of tool name to FunctionTool objects
        """
        self.pipeline_tools = {}
        for name, tool in tools.items():
            if isinstance(tool, FunctionTool):
                self.pipeline_tools[name] = tool
                logger.info(f"Registered pipeline tool: {name}")
            else:
                logger.warning(f"Skipping non-FunctionTool: {name} ({type(tool)})")

    def create_agent_from_config(self, agent_config: Dict[str, Any]) -> Agent:
        """Create an agent from configuration with pipeline tools.

        Args:
            agent_config: Agent configuration dict

        Returns:
            Configured Agent instance
        """
        # Extract agent details
        name = agent_config.get("name", "Assistant")
        prompt = agent_config.get("prompt", "You are a helpful assistant")
        model = agent_config.get("model", "gpt-4.1-nano")

        # Collect all tools
        tools: List[FunctionTool] = []

        # Add pipeline tools first (they take precedence)
        tool_names = agent_config.get("tools", [])
        print(
            f"[DEBUG] PipelineAgentRunner - agent '{name}' requested tools: {tool_names}"
        )
        print(f"[DEBUG] Available pipeline tools: {list(self.pipeline_tools.keys())}")

        # IMPORTANT: If no tools are explicitly requested but we have pipeline tools,
        # automatically add the resume_pipeline tool as it's required for pipeline execution
        if not tool_names and "resume_pipeline" in self.pipeline_tools:
            logger.info(
                f"Automatically adding 'resume_pipeline' tool to agent '{name}' (required for pipeline execution)"
            )
            tool_names = ["resume_pipeline"]

        for tool_name in tool_names:
            if tool_name in self.pipeline_tools:
                tools.append(self.pipeline_tools[tool_name])
                logger.info(f"Added pipeline tool '{tool_name}' to agent '{name}'")
            else:
                logger.warning(f"Tool '{tool_name}' not found in pipeline tools")

        # Create the agent
        # Cast to the broader Tool type to satisfy mypy
        agent = Agent(
            name=name, instructions=prompt, model=model, tools=cast(List[Tool], tools)
        )

        logger.info(f"Created agent '{name}' with {len(tools)} tools")
        print(
            f"[DEBUG] Agent '{name}' tools: {[t.name if hasattr(t, 'name') else str(t) for t in tools]}"
        )
        print(f"[DEBUG] Agent object has tools attribute: {hasattr(agent, 'tools')}")
        if hasattr(agent, "tools"):
            print(f"[DEBUG] Agent.tools contains: {len(agent.tools)} items")

        return agent

    def create_agent_from_file(self, config_path: Path) -> Agent:
        """Create an agent from a config file.

        Args:
            config_path: Path to agent config directory

        Returns:
            Configured Agent instance
        """
        config_file = config_path / "agent_config.yaml"
        if not config_file.exists():
            raise FileNotFoundError(f"Agent config not found: {config_file}")

        with Path(config_file).open() as f:
            config = yaml.safe_load(f)

        # Get the default agent
        agents = config.get("agents", [])
        if not agents:
            raise ValueError("No agents defined in config")

        default_name = config.get("default_agent_name")
        if default_name:
            # Find the agent with this name
            for agent_config in agents:
                if agent_config.get("name") == default_name:
                    return self.create_agent_from_config(agent_config)

        # Fall back to first agent
        return self.create_agent_from_config(agents[0])

    async def run_single_turn(self, agent_name: str, message: str) -> Dict[str, Any]:
        """Run a single turn conversation.

        Args:
            agent_name: Name of the agent
            message: User message

        Returns:
            Dict with response and metadata
        """
        agent = self.agents.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found")

        logger.info(
            f"Running single turn for agent '{agent_name}' with {len(agent.tools)} tools"
        )

        try:
            result = await Runner.run(agent, [{"role": "user", "content": message}])

            # Extract response
            response_items = result.to_input_list()
            response_text = ""

            for item in reversed(response_items):
                # response_items are always dicts, so just check role
                if item.get("role") == "assistant":
                    content = item.get("content", "")
                    if isinstance(content, list):
                        for content_item in content:
                            if (
                                isinstance(content_item, dict)
                                and content_item.get("type") == "output_text"
                            ):
                                response_text = content_item.get("text", "")
                                break
                    else:
                        response_text = str(content)

                    if response_text:
                        break

            return {
                "response": response_text,
                "history": response_items,
                "agent_name": agent_name,
            }

        except PipelineResumeException:
            # Re-raise pipeline exceptions
            raise
        except Exception as e:
            logger.error(f"Error in single turn: {e}")
            raise

    async def run_conversation(
        self, agent_name: str, history: List[Dict[str, str]], user_message: str
    ) -> Dict[str, Any]:
        """Run a conversation turn with history.

        Args:
            agent_name: Name of the agent
            history: Conversation history
            user_message: New user message

        Returns:
            Dict with response and updated history
        """
        agent = self.agents.get(agent_name)
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found")

        logger.info(
            f"Running conversation for agent '{agent_name}' with {len(agent.tools)} tools"
        )
        print(
            f"[DEBUG] About to run agent with tools: {[t.name if hasattr(t, 'name') else str(t) for t in agent.tools]}"
        )

        # Prepare input items as TResponseInputItem
        input_items: List[TResponseInputItem] = []
        for msg in history:
            role = msg.get("role", "user")
            # Ensure role is one of the valid literal types
            if role not in ["user", "assistant", "system", "developer"]:
                role = "user"  # Default to user if invalid role
            input_items.append(
                EasyInputMessageParam(
                    role=cast(Any, role),  # Cast to satisfy literal type
                    content=msg.get("content", ""),
                )
            )

        # Add new message
        input_items.append(EasyInputMessageParam(role="user", content=user_message))

        try:
            result = await Runner.run(agent, input_items)

            # Extract response and updated history
            response_items = result.to_input_list()
            response_text = ""

            # Find last assistant message
            for item in reversed(response_items):
                # response_items are always dicts, so just check role
                if item.get("role") == "assistant":
                    content = item.get("content", "")
                    if isinstance(content, list):
                        for content_item in content:
                            if (
                                isinstance(content_item, dict)
                                and content_item.get("type") == "output_text"
                            ):
                                response_text = content_item.get("text", "")
                                break
                    else:
                        response_text = str(content)

                    if response_text:
                        break

            return {
                "response": response_text,
                "history": response_items,
                "agent_name": agent_name,
            }

        except PipelineResumeException:
            # Re-raise pipeline exceptions
            raise
        except Exception as e:
            logger.error(f"Error in conversation: {e}")
            raise
