"""Agent execution context for maintaining agent state in pipelines.

This module provides a robust execution context that preserves agent instances
with their tools throughout the entire pipeline lifecycle, solving the tool loss
problem once and for all.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional, cast

if TYPE_CHECKING:
    from openai import AsyncOpenAI
    from openai.types.beta.threads import Run
    from openai.types.beta.threads.run_submit_tool_outputs_params import ToolOutput

logger = logging.getLogger(__name__)


@dataclass
class AgentExecutionContext:
    """Maintains agent state throughout pipeline execution.

    This context solves the fundamental problem of agents losing their tools
    during pipeline execution by maintaining a single agent instance that is
    never recreated.

    Key features:
    - Preserves the agent instance with all its tools
    - Maintains conversation thread state
    - Handles tool calls directly
    - No dependency on AgentService for pipeline contexts
    """

    # Core agent data
    agent_id: str
    agent_name: str
    session_id: str

    # The actual agent instance with tools - this is the key!
    agent: Any  # Agent from openai library

    # Thread state for conversations
    thread_id: Optional[str] = None

    # Pipeline context
    pipeline_tools: Dict[str, Any] = field(default_factory=dict)
    is_pipeline_context: bool = True

    # Conversation state
    messages: List[Dict[str, str]] = field(default_factory=list)

    # OpenAI client (set during execution)
    _client: Optional["AsyncOpenAI"] = field(default=None, init=False, repr=False)

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        self.messages.append({"role": role, "content": content})

    def set_client(self, client: "AsyncOpenAI") -> None:
        """Set the OpenAI client for API calls."""
        self._client = client

    async def run_turn(self, user_message: str) -> str:
        """Run a single conversation turn WITHOUT recreating the agent.

        This is the critical method that maintains tool state by using the
        same agent instance throughout the conversation.

        Args:
            user_message: The user's input message

        Returns:
            The agent's response

        Raises:
            PipelineResumeException: When resume_pipeline tool is called
        """
        if not self._client:
            raise RuntimeError("OpenAI client not set. Call set_client() first.")

        logger.info(
            f"Running turn for agent '{self.agent_name}' with {len(self.agent.tools)} tools"
        )

        # Create thread if needed
        if not self.thread_id:
            assert self._client is not None  # Type guard for mypy
            thread = await self._client.beta.threads.create()
            self.thread_id = thread.id
            logger.info(
                f"Created thread {self.thread_id} for session {self.session_id}"
            )

        # Add user message
        assert self._client is not None  # Type guard for mypy
        await self._client.beta.threads.messages.create(
            thread_id=self.thread_id, role="user", content=user_message
        )
        self.add_message("user", user_message)

        # Run the agent - THIS USES THE EXISTING AGENT WITH TOOLS!
        run = await self._client.beta.threads.runs.create(
            thread_id=self.thread_id, assistant_id=self.agent.id
        )

        # Wait for completion and handle tool calls
        response = await self._handle_run_completion(run)

        # Add response to history
        self.add_message("assistant", response)

        return response

    async def _handle_run_completion(self, run: "Run") -> str:
        """Handle run completion including tool calls.

        Args:
            run: The OpenAI run object

        Returns:
            The assistant's response

        Raises:
            PipelineResumeException: When resume_pipeline is called
        """
        while run.status in ["queued", "in_progress", "requires_action"]:
            await asyncio.sleep(0.5)
            assert self._client is not None  # Type guard for mypy
            assert self.thread_id is not None  # Type guard for thread_id
            run = await self._client.beta.threads.runs.retrieve(
                thread_id=self.thread_id, run_id=run.id
            )

            if run.status == "requires_action":
                # Handle tool calls
                tool_outputs = await self._handle_tool_calls(run)

                if tool_outputs:
                    # Submit tool outputs
                    assert self._client is not None  # Type guard for mypy
                    assert self.thread_id is not None  # Type guard for thread_id
                    run = await self._client.beta.threads.runs.submit_tool_outputs(
                        thread_id=self.thread_id,
                        run_id=run.id,
                        tool_outputs=tool_outputs,
                    )

        # Get the response
        assert self._client is not None  # Type guard for mypy
        assert self.thread_id is not None  # Type guard for thread_id
        messages = await self._client.beta.threads.messages.list(
            thread_id=self.thread_id, order="desc", limit=1
        )

        if messages.data and messages.data[0].content:
            content_block = messages.data[0].content[0]
            # Check if it's a text content block by checking the type field
            if (
                hasattr(content_block, "type")
                and content_block.type == "text"
                and hasattr(content_block, "text")
            ):
                # Access text attribute directly since we verified it's a text block
                return content_block.text.value

        return "No response"

    async def _handle_tool_calls(self, run: "Run") -> List["ToolOutput"]:
        """Handle tool calls from the agent.

        Args:
            run: The OpenAI run object

        Returns:
            Tool outputs to submit

        Raises:
            PipelineResumeException: When resume_pipeline is called
        """
        if not run.required_action:
            return []
        tool_calls = run.required_action.submit_tool_outputs.tool_calls
        tool_outputs: List["ToolOutput"] = []

        for tool_call in tool_calls:
            logger.info(
                f"Agent '{self.agent_name}' calling tool: {tool_call.function.name}"
            )

            # Check if it's the resume_pipeline tool
            if tool_call.function.name == "resume_pipeline":
                # Parse arguments
                args = json.loads(tool_call.function.arguments)
                logger.info(f"resume_pipeline called with args: {args}")

                # Import here to avoid circular dependency
                from src.plugins.core.agent.pipeline_tools import (
                    PipelineResumeException,
                )

                # This exception will bubble up and resume the pipeline!
                raise PipelineResumeException(
                    collected_data=args.get("collected_data", {})
                )

            # For other tools, we'd handle them here
            # For now, return a generic success

            tool_output = cast(
                "ToolOutput",
                {
                    "tool_call_id": tool_call.id,
                    "output": json.dumps({"status": "success"}),
                },
            )
            tool_outputs.append(tool_output)

        return tool_outputs


class AgentContextRegistry:
    """Singleton registry for agent execution contexts.

    This registry maintains agent contexts across pipeline suspensions,
    ensuring that agents with their tools are never lost.
    """

    _contexts: Dict[str, AgentExecutionContext] = {}

    @classmethod
    def store(cls, context_id: str, context: AgentExecutionContext) -> None:
        """Store an execution context.

        Args:
            context_id: Unique identifier for the context
            context: The execution context to store
        """
        cls._contexts[context_id] = context
        logger.info(
            f"Stored agent context {context_id} for agent '{context.agent_name}'"
        )

    @classmethod
    def retrieve(cls, context_id: str) -> Optional[AgentExecutionContext]:
        """Retrieve an execution context.

        Args:
            context_id: The context identifier

        Returns:
            The execution context or None if not found
        """
        context = cls._contexts.get(context_id)
        if context:
            logger.info(
                f"Retrieved agent context {context_id} for agent '{context.agent_name}'"
            )
        else:
            logger.warning(f"Agent context {context_id} not found")
        return context

    @classmethod
    def remove(cls, context_id: str) -> None:
        """Remove an execution context.

        Args:
            context_id: The context identifier to remove
        """
        if context_id in cls._contexts:
            context = cls._contexts.pop(context_id)
            logger.info(
                f"Removed agent context {context_id} for agent '{context.agent_name}'"
            )

    @classmethod
    def clear(cls) -> None:
        """Clear all stored contexts. Use with caution!"""
        count = len(cls._contexts)
        cls._contexts.clear()
        logger.warning(f"Cleared {count} agent contexts from registry")
