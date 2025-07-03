"""Single point of agent creation ensuring consistent tool configuration.

This module provides the ONLY way to create agents in the system,
ensuring that tools are properly configured and never lost.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Any, List, Optional, Tuple, cast

from openai import AsyncOpenAI
from openai.types.beta import FunctionToolParam

from src.core.agent_context import AgentContext
from src.plugins.core.agent.data_schema import (
    create_data_schema_from_dict,
    get_schema_by_name,
)
from src.plugins.core.agent.plugin_tool_adapter import PipelineResumeToolAdapter

if TYPE_CHECKING:
    from src.core.context import PipelineContext
    from src.plugins.core.agent.models import AgentConfig

logger = logging.getLogger(__name__)


class AgentBuilder:
    """The ONLY way to create agents in the system.

    This builder ensures that:
    1. Agents are created with all necessary tools
    2. Pipeline tools are automatically added when in pipeline context
    3. Agent and context are created together
    4. No tools are ever lost after creation
    """

    @staticmethod
    async def build_agent(
        config: "AgentConfig",
        client: Optional[AsyncOpenAI] = None,
        configured_tools: Optional[List[Any]] = None,
        pipeline_context: Optional["PipelineContext"] = None,
        agent_configs_path: Optional[Path] = None,
    ) -> Tuple[Any, AgentContext]:
        """Create agent and context together.

        This is the ONLY method that should be used to create agents.
        It ensures proper tool configuration and creates both the agent
        and its context atomically.

        Args:
            config: Agent configuration
            client: OpenAI client (will create one if not provided)
            configured_tools: Pre-configured tools from tool registry
            pipeline_context: Pipeline context if in pipeline mode

        Returns:
            Tuple of (agent, context)

        Raises:
            RuntimeError: If agent creation fails
        """
        if not client:
            client = AsyncOpenAI()

        logger.info(f"Building agent '{config.agent_name}' with AgentBuilder")

        # Build complete tools list
        final_tools = []

        # Add configured tools
        if configured_tools:
            final_tools.extend(configured_tools)
            logger.info(f"Added {len(configured_tools)} configured tools")

        # Create context early so we can use it for resume tool configuration
        # Get the data schema if one was configured
        data_schema = None
        if config.data_schema_name:
            data_schema = get_schema_by_name(config.data_schema_name)
            logger.info(f"Got schema by name: {data_schema}")
        elif config.data_schema:
            data_schema = create_data_schema_from_dict(
                config.data_schema, name="DataCollectionSchema"
            )
            logger.info(f"Created schema from dict: {data_schema}")

        # Create a temporary context for tool configuration
        temp_context = AgentContext(
            agent_id="temp",  # Will be replaced
            agent_name=config.agent_name or "Assistant",
            session_id=str(uuid.uuid4()),
            tools=[],  # Will be updated
            pipeline_context=pipeline_context,
            is_pipeline=pipeline_context is not None,
            data_schema=data_schema,
        )

        # Add pipeline tools if in pipeline context
        if pipeline_context:
            # Create resume tool using the adapter with context
            resume_tool = PipelineResumeToolAdapter.create_resume_tool(temp_context)
            final_tools.append(resume_tool)
            logger.info("Added resume_pipeline tool for pipeline context")

        # Log final tool list
        tool_names: List[str] = [getattr(t, "name", "unknown") for t in final_tools]
        logger.info(f"Final tools for agent '{config.agent_name}': {tool_names}")

        # Create the agent ONCE with all tools
        try:
            # Load agent config from file if specified
            agent_data = None
            if config.agent_config_file:
                # Load from YAML file
                config_path = Path(config.agent_config_file)
                if not config_path.is_absolute() and agent_configs_path:
                    config_path = agent_configs_path / config_path

                if config_path.exists():
                    import yaml

                    with config_path.open() as f:
                        file_config = yaml.safe_load(f)
                        # Get the default agent or first agent
                        agents = file_config.get("agents", [])
                        default_name = file_config.get("default_agent_name")

                        if default_name:
                            for agent in agents:
                                if agent.get("name") == default_name:
                                    agent_data = agent
                                    break
                        elif agents:
                            agent_data = agents[0]

                    logger.info(f"Loaded agent config from {config_path}")
            elif config.agent_config:
                # Handle inline config which has agents array
                logger.info(
                    f"Processing inline agent config: {list(config.agent_config.keys())}"
                )
                if "agents" in config.agent_config:
                    agents = config.agent_config.get("agents", [])
                    default_name = config.agent_config.get("default_agent_name")
                    logger.info(f"Found {len(agents)} agents, default: {default_name}")

                    if default_name:
                        for agent in agents:
                            if agent.get("name") == default_name:
                                agent_data = agent
                                logger.info(f"Selected agent: {agent.get('name')}")
                                break
                    elif agents:
                        agent_data = agents[0]
                        logger.info(f"Selected first agent: {agent_data.get('name')}")
                else:
                    # Direct agent data format
                    agent_data = config.agent_config
                    logger.info("Using direct agent data format")

            # Build instructions from agent data
            instructions: str = ""
            if agent_data:
                logger.info(
                    f"Agent data keys: {list(agent_data.keys()) if isinstance(agent_data, dict) else 'not a dict'}"
                )
                instructions = agent_data.get("prompt", "") or agent_data.get(
                    "instructions", ""
                )
                logger.info(
                    f"Instructions found: {instructions[:100]}..."
                    if instructions
                    else "No instructions found"
                )
                # Also update agent name if not explicitly set
                if not config.agent_name and agent_data.get("name"):
                    config.agent_name = agent_data["name"]

            if not instructions:
                instructions = "You are a helpful assistant."
                logger.warning("Using default instructions")

            # Add pipeline-specific instructions if needed
            if pipeline_context and "resume_pipeline" in tool_names:
                pipeline_instructions = (
                    "\n\nIMPORTANT: You have access to the 'resume_pipeline' tool. "
                    "Once you have collected all required information from the user, "
                    "you MUST call this tool to continue the pipeline execution."
                )

                # Add schema-specific instructions if data schema is configured
                if data_schema:
                    schema_info = data_schema.model_json_schema()
                    required_fields = schema_info.get("required", [])
                    properties = schema_info.get("properties", {})

                    pipeline_instructions += f"\n\nThe collected_data must include these fields: {', '.join(required_fields)}. "

                    # Add field descriptions
                    field_descriptions = []
                    for field, info in properties.items():
                        desc = info.get("description", field)
                        field_descriptions.append(f"- {field}: {desc}")

                    if field_descriptions:
                        pipeline_instructions += (
                            "\n\nField descriptions:\n" + "\n".join(field_descriptions)
                        )

                instructions = instructions + pipeline_instructions

            # Get model from agent data or use default
            model: str = "gpt-4o-mini"  # default
            if agent_data:
                model = agent_data.get("model", model)

            # Convert FunctionTool objects to OpenAI format
            openai_tools: List[FunctionToolParam] = []
            for tool in final_tools:
                if hasattr(tool, "name") and hasattr(tool, "description"):
                    # This is a FunctionTool - convert to OpenAI format
                    # Get parameters from params_json_schema
                    params = getattr(tool, "params_json_schema", None) or getattr(
                        tool,
                        "parameters",
                        {"type": "object", "properties": {}, "required": []},
                    )

                    tool_spec = FunctionToolParam(
                        type="function",
                        function={
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": params,
                        },
                    )
                    openai_tools.append(tool_spec)
                else:
                    # Already in OpenAI format - cast it
                    openai_tools.append(cast(FunctionToolParam, tool))

            # Note: We don't use response_format for structured outputs in this implementation
            # The data schema is used to validate the resume_pipeline tool's collected_data parameter
            response_format = None

            # Create the agent
            create_params = {
                "name": config.agent_name or "Assistant",
                "instructions": instructions,
                "model": model,
                "tools": openai_tools,
            }

            # Only add response_format if configured
            if response_format:
                create_params["response_format"] = response_format

            agent = await client.beta.assistants.create(**create_params)

            logger.info(
                f"Successfully created agent '{agent.name}' (ID: {agent.id}) "
                f"with {len(final_tools)} tools"
            )

        except Exception as e:
            logger.error(f"Failed to create agent: {e}")
            raise RuntimeError(f"Agent creation failed: {e}") from e

        # Update the context with the actual agent ID
        # Ensure agent_name is always a string
        agent_name: str = (
            config.agent_name if config.agent_name is not None else str(agent.name)
        )

        context = AgentContext(
            agent_id=agent.id,
            agent_name=agent_name,
            session_id=temp_context.session_id,  # Reuse the same session ID
            tools=final_tools,
            pipeline_context=pipeline_context,
            is_pipeline=pipeline_context is not None,
            data_schema=data_schema,  # Already extracted above
        )

        logger.info(
            f"Created AgentContext for '{config.agent_name}' "
            f"(session: {context.session_id}, pipeline: {context.is_pipeline})"
        )

        return agent, context

    @staticmethod
    async def cleanup_agent(
        agent_id: str, client: Optional[AsyncOpenAI] = None
    ) -> None:
        """Clean up an agent when no longer needed.

        Args:
            agent_id: The OpenAI agent ID to clean up
            client: OpenAI client (will create one if not provided)
        """
        if not client:
            client = AsyncOpenAI()

        try:
            await client.beta.assistants.delete(agent_id)
            logger.info(f"Cleaned up agent {agent_id}")
        except Exception as e:
            logger.warning(f"Failed to clean up agent {agent_id}: {e}")
