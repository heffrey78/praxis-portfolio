"""Agent plugin using the unified execution model.

This is the new implementation that uses AgentBuilder and AgentExecutor
to ensure agents and their tools are never lost during execution.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from openai import AsyncOpenAI

# Temporary AgentOutput that matches what the plugin expects
from pydantic import BaseModel, Field

from src.core.agent_builder import AgentBuilder
from src.core.agent_executor import AgentExecutor
from src.core.context import PipelineContext
from src.core.errors import PluginError, PluginSuspendedException
from src.core.executor_registry import ExecutorRegistry
from src.plugins.plugin_base import PluginBase

from .models import AgentConfig, AgentInput
from .pipeline_tools import PipelineResumeException


class AgentOutput(BaseModel):
    """Agent output that matches pipeline expectations."""

    # Primary fields expected by pipelines
    transcript: str = Field(default="", description="Conversation transcript")
    metadata: Dict[str, Any] = Field(default_factory=dict)

    # Additional fields
    response: str = Field(default="", description="Agent response")
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)
    messages: List[Dict[str, str]] = Field(default_factory=list)
    final_answer: str = Field(default="")
    conversation_complete: bool = Field(default=False)
    extracted_data: Dict[str, Any] = Field(default_factory=dict)


logger = logging.getLogger(__name__)


class AgentPlugin(PluginBase):
    """Agent plugin using the unified execution model.

    This implementation ensures:
    1. Agents are created ONCE with all their tools
    2. Agent state is maintained through ExecutorRegistry
    3. No recreation of agents during suspension/resume
    4. Pipeline tools are automatically injected
    """

    InputModel = AgentInput
    OutputModel = AgentOutput
    ConfigModel = AgentConfig

    def __init__(self, **kwargs: Any) -> None:
        """Initialize agent plugin."""
        self.step_name = kwargs.pop("step_name", "agent")
        super().__init__(**kwargs)

    def get_inputs(self, context: PipelineContext) -> AgentInput:
        """Get typed inputs from context.

        Args:
            context: Pipeline context

        Returns:
            Typed AgentInput model
        """
        # Get raw inputs from context
        raw_inputs = context.get("inputs", {})
        if isinstance(raw_inputs, dict):
            return AgentInput(**raw_inputs)
        if isinstance(raw_inputs, AgentInput):
            return raw_inputs
        # Create empty inputs if none provided
        return AgentInput(topic=None, context=None)

    def get_typed_config(self) -> AgentConfig:
        """Get typed config.

        Returns:
            Typed AgentConfig model
        """
        if isinstance(self.config, AgentConfig):
            return self.config
        if isinstance(self.config, dict):
            return AgentConfig(**self.config)
        # This shouldn't happen but handle it gracefully
        # Explicitly provide all fields to help mypy
        return AgentConfig(
            mode="interactive",
            agent_config=None,
            agent_config_file=None,
            agent_name=None,
            initial_message=None,
            user_message=None,
            system_prompt_postfix=None,
            session_id=None,
            mcp_servers=None,
            plugin_tools=None,
            completion=None,
            dialogue=None,
            prompt=None,
            dialogue_mode=None,
            data_schema=None,
            data_schema_name=None,
        )

    async def run(self, context: PipelineContext) -> AgentOutput:
        """Execute agent with unified model.

        Args:
            context: Pipeline execution context

        Returns:
            Agent output with response

        Raises:
            PluginSuspendedException: For interactive mode
            PluginError: On configuration errors
        """
        logger.info("AgentPlugin starting execution")

        # Get typed inputs and config
        inputs = self.get_inputs(context)
        config = self.get_typed_config()

        logger.info(f"Agent config: mode={config.mode}, agent_name={config.agent_name}")
        logger.info(f"Agent config_file: {config.agent_config_file}")
        logger.info(f"Agent config user_message: {config.user_message}")

        # Prepare configured tools if any
        configured_tools = await self._prepare_configured_tools(config, context)

        # Build agent ONCE with AgentBuilder
        agent, agent_context = await AgentBuilder.build_agent(
            config,
            configured_tools=configured_tools,
            pipeline_context=context,  # This ensures resume_pipeline tool is added
            agent_configs_path=Path(
                "./agent_configs"
            ),  # Default agent configs location
        )

        # Update config with actual agent name from built agent
        if not config.agent_name:
            config.agent_name = agent.name

        logger.info(
            f"Built agent '{agent.name}' with {len(agent_context.tools)} tools: "
            f"{agent_context.get_tool_names()}"
        )

        # Create executor
        executor = AgentExecutor(agent, agent_context)

        if config.mode == "interactive":
            # Store executor in registry for suspension
            executor_id = ExecutorRegistry.store(executor)
            logger.info(f"Stored executor with ID: {executor_id}")
            logger.info(f"Agent model: {agent.model}")

            # Use configured initial message if provided
            initial_greeting = config.initial_message

            # Suspend pipeline for interactive session
            raise PluginSuspendedException(
                message=f"Interactive agent session for {config.agent_name}",
                suspend_info={
                    "executor_id": executor_id,
                    "agent_name": config.agent_name,
                    "agent_model": agent.model,  # Include model information
                    "session_id": agent_context.session_id,
                    "step_name": self.step_name,
                    "use_unified_executor": True,  # Flag for interactive executor
                    "initial_greeting": initial_greeting,  # Agent's contextual greeting
                },
            )
        # Single turn execution
        try:
            # Handle initial greeting if provided (as assistant message)
            if config.initial_message and config.user_message:
                logger.info(
                    f"Using new flow: greeting='{config.initial_message[:50]}...', user_message='{config.user_message}'"
                )
                # Add the greeting as an assistant message to set context
                await self._add_assistant_greeting(executor, config.initial_message)
                # Use the configured user message
                user_message = config.user_message
            else:
                logger.info(
                    f"Using old flow: initial_message='{config.initial_message[:50] if config.initial_message else 'None'}', topic='{inputs.topic}'"
                )
                # Fallback to old behavior: use initial_message OR topic as user message
                user_message = config.initial_message or inputs.topic or ""

            if not user_message:
                raise PluginError("No user message provided for single turn mode")

            # Execute turn with user's actual message
            response = await executor.execute_turn(user_message)

            # Check if pipeline was resumed
            if response.pipeline_resumed:
                # Store collected data in context for downstream steps
                context[f"{self.step_name}_collected_data"] = response.collected_data

            # Format transcript
            history = executor.get_conversation_history()
            transcript_lines = []
            for msg in history:
                role = "User" if msg["role"] == "user" else "Assistant"
                transcript_lines.append(f"{role}: {msg['content']}")
            transcript = "\n\n".join(transcript_lines)

            # Save transcript and conversation history as artifacts
            if hasattr(context, "save_artifact"):
                import json

                # Save transcript as text
                await context.save_artifact(
                    "agent_transcript.txt", transcript, subdir="agent"
                )

                # Save conversation history as JSON
                await context.save_artifact(
                    "conversation_history.json",
                    json.dumps(history, indent=2),
                    subdir="agent",
                )

                # Save collected data if any
                if response.collected_data:
                    await context.save_artifact(
                        "collected_data.json",
                        json.dumps(response.collected_data, indent=2),
                        subdir="agent",
                    )

            return AgentOutput(
                transcript=transcript,
                response=response.content,
                conversation_history=history,
                messages=history,
                final_answer=response.content,
                conversation_complete=response.pipeline_resumed,
                extracted_data=response.collected_data,
                metadata={
                    "pipeline_resumed": response.pipeline_resumed,
                    "collected_data": response.collected_data,
                },
            )

        except PipelineResumeException as e:
            # This should be caught by execute_turn but just in case
            logger.info("Pipeline resume triggered in single turn mode")
            context[f"{self.step_name}_collected_data"] = e.collected_data
            return AgentOutput(
                response="Pipeline resumed with collected data",
                metadata={"pipeline_resumed": True, "collected_data": e.collected_data},
            )
        finally:
            # Clean up agent in single turn mode
            await AgentBuilder.cleanup_agent(agent.id)

    async def _add_assistant_greeting(
        self, executor: AgentExecutor, greeting: str
    ) -> None:
        """Add an assistant greeting message to the conversation.

        This allows the agent to set context with a greeting before
        receiving the user's actual input.

        Args:
            executor: The agent executor
            greeting: The greeting message to add
        """
        # Ensure we have a thread
        if not executor.context.thread_id:
            if not executor._client:
                executor._client = AsyncOpenAI()
            thread = await executor._client.beta.threads.create()
            executor.context.thread_id = thread.id
            logger.info(f"Created thread {executor.context.thread_id}")

        # Add the greeting as an assistant message
        if not executor._client:
            executor._client = AsyncOpenAI()

        await executor._client.beta.threads.messages.create(
            thread_id=executor.context.thread_id, role="assistant", content=greeting
        )

        # Record in context
        executor.context.add_message("assistant", greeting)
        logger.info("Added assistant greeting to conversation")

    async def _prepare_configured_tools(
        self, config: AgentConfig, context: PipelineContext
    ) -> Optional[List[Any]]:
        """Prepare any configured tools from the agent config.

        Args:
            config: Agent configuration
            context: Pipeline context

        Returns:
            List of configured tools or None
        """
        # This is where we'd integrate with tool registry
        # For now, return None to use only pipeline tools
        return None
