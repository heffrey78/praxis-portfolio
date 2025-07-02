"""Lightweight agent runner for pipeline contexts."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from agents import Agent, Runner
from agents.tool import FunctionTool

from src.plugins.core.agent.pipeline_tools import PipelineResumeException

logger = logging.getLogger(__name__)


class LightweightAgentRunner:
    """Run agents directly without the full agent service overhead."""

    def __init__(
        self, agent_config_path: Path, pipeline_tools: Optional[Dict[str, Any]] = None
    ) -> None:
        """Initialize the runner.

        Args:
            agent_config_path: Path to agent config directory
            pipeline_tools: Pipeline-specific tools to inject
        """
        self.agent_config_path = agent_config_path
        self.pipeline_tools = pipeline_tools or {}
        self.agent = None

    def load_config(self) -> Dict[str, Any]:
        """Load agent configuration from file."""
        config_file = self.agent_config_path / "agent_config.yaml"
        if not config_file.exists():
            raise FileNotFoundError(f"Agent config not found: {config_file}")

        with Path(config_file).open() as f:
            return yaml.safe_load(f)

    def create_agent(self) -> Agent:
        """Create agent with pipeline tools."""
        config = self.load_config()

        # Get the first agent from config
        agents_list = config.get("agents", [])
        if not agents_list:
            raise ValueError("No agents defined in config")

        agent_config = agents_list[0]

        # Prepare tools
        tools = []

        # Add pipeline tools
        for tool_name, tool_obj in self.pipeline_tools.items():
            if isinstance(tool_obj, FunctionTool):
                tools.append(tool_obj)
                logger.info(f"Added pipeline tool: {tool_name}")
            else:
                logger.warning(f"Skipping non-FunctionTool: {tool_name}")

        # Load prompt
        prompt = agent_config.get("prompt", "You are a helpful assistant")

        # Create agent
        self.agent = Agent(
            name=agent_config.get("name", "Assistant"),
            instructions=prompt,
            model=agent_config.get("model", "gpt-4o-mini"),
            tools=tools,
        )

        assert self.agent is not None
        logger.info(f"Created agent '{self.agent.name}' with {len(tools)} tools")
        return self.agent

    async def run_conversation(self, messages: List[Dict[str, str]]) -> str:
        """Run a conversation turn.

        Args:
            messages: Conversation history

        Returns:
            Agent response

        Raises:
            PipelineResumeException: When resume_pipeline is called
        """
        if not self.agent:
            self.create_agent()

        assert self.agent is not None
        logger.info(f"Running conversation with {len(messages)} messages")
        logger.info(f"Agent has {len(self.agent.tools)} tools")

        try:
            # Convert messages to the format expected by Runner
            input_items = []
            for msg in messages:
                input_items.append(
                    {"role": msg.get("role", "user"), "content": msg.get("content", "")}
                )

            # Run the agent
            result = await Runner.run(self.agent, input_items)

            # Extract response
            response_items = result.to_input_list()
            last_message = ""

            for item in reversed(response_items):
                # response_items are always dicts, so just check role
                if item.get("role") == "assistant":
                    content = item.get("content", "")
                    if isinstance(content, list):
                        # Handle structured content
                        for content_item in content:
                            if (
                                isinstance(content_item, dict)
                                and content_item.get("type") == "output_text"
                            ):
                                last_message = content_item.get("text", "")
                                break
                    else:
                        last_message = str(content)

                    if last_message:
                        break

            return last_message

        except PipelineResumeException:
            # Re-raise pipeline resume exceptions
            raise
        except Exception as e:
            logger.error(f"Error running agent: {e}")
            return f"Error: {str(e)}"
