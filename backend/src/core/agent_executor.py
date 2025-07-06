"""Unified agent executor - the permanent solution for agent execution.

This module provides the ONLY way to execute agents in the system, ensuring
that agents and their tools are never lost or recreated.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type, cast

from openai import AsyncOpenAI

from src.plugins.core.agent.pipeline_tools import PipelineResumeException

if TYPE_CHECKING:
    from openai.types.beta.threads import Run
    from openai.types.beta.threads.run_submit_tool_outputs_params import ToolOutput
    from pydantic import BaseModel

    from src.core.agent_context import AgentContext

logger = logging.getLogger(__name__)


class AgentResponse:
    """Response from agent execution."""

    def __init__(
        self,
        content: str,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
        pipeline_resumed: bool = False,
        collected_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.content = content
        self.tool_calls = tool_calls or []
        self.pipeline_resumed = pipeline_resumed
        self.collected_data = collected_data or {}


class AgentExecutor:
    """The ONLY way to execute agents in the system.

    This executor maintains a single agent instance throughout its lifecycle,
    ensuring tools are never lost and state is properly maintained.

    Key principles:
    1. Agent instance is immutable after creation
    2. All state is maintained in the context
    3. Direct execution without intermediaries
    4. Clear error handling and logging
    """

    def __init__(self, agent: Any, context: "AgentContext") -> None:
        """Initialize the executor with an agent and context.

        Args:
            agent: The OpenAI agent instance (created ONCE)
            context: The agent context with all state
        """
        self.agent = agent  # Never changes!
        self.context = context  # All mutable state here
        self._client: Optional[AsyncOpenAI] = None

        logger.info(
            f"Created AgentExecutor for agent '{agent.name}' "
            f"with {len(agent.tools)} tools"
        )

    def set_client(self, client: AsyncOpenAI) -> None:
        """Set the OpenAI client for API calls.

        Args:
            client: The AsyncOpenAI client instance
        """
        self._client = client

    async def execute_turn(self, message: str) -> AgentResponse:
        """Execute one conversation turn.

        This is the core method that runs the agent for one turn of conversation.
        It handles tool calls, maintains state, and returns a structured response.

        Args:
            message: The user's input message

        Returns:
            AgentResponse with content and metadata

        Raises:
            RuntimeError: If client not set
            ValueError: If message is empty or whitespace-only
            PipelineResumeException: Propagated when resume_pipeline is called
        """
        # Validate message content before processing
        if not message or not message.strip():
            raise ValueError("Message content must be non-empty")

        if not self._client:
            # Try to create one
            self._client = AsyncOpenAI()

        logger.info(f"Executing turn for agent '{self.agent.name}'")

        # Create thread if needed
        if not self.context.thread_id:
            thread = await self._client.beta.threads.create()
            self.context.thread_id = thread.id
            logger.info(f"Created thread {self.context.thread_id}")

        # Add user message
        await self._client.beta.threads.messages.create(
            thread_id=self.context.thread_id, role="user", content=message
        )

        # Record in context
        self.context.add_message("user", message)

        # Run the agent - using the SAME instance with all its tools!
        run = await self._client.beta.threads.runs.create(
            thread_id=self.context.thread_id, assistant_id=self.agent.id
        )

        # Wait for completion and handle tool calls
        try:
            response_content = await self._handle_run_completion(run)

            # Normal response
            return AgentResponse(
                content=response_content, tool_calls=self.context.last_tool_calls
            )

        except PipelineResumeException as e:
            # Pipeline resume was called
            logger.info("Pipeline resume triggered")
            return AgentResponse(
                content="Pipeline resuming...",
                pipeline_resumed=True,
                collected_data=e.collected_data,
            )

    async def _handle_run_completion(self, run: "Run") -> str:
        """Handle run completion including tool calls.

        Args:
            run: The OpenAI run object

        Returns:
            The assistant's response content

        Raises:
            PipelineResumeException: When resume_pipeline is called
        """
        while run.status in ["queued", "in_progress", "requires_action"]:
            await asyncio.sleep(0.5)
            if not self._client:
                raise RuntimeError("OpenAI client not initialized")
            if not self.context.thread_id:
                raise RuntimeError("Thread ID not set")
            run = await self._client.beta.threads.runs.retrieve(
                thread_id=self.context.thread_id, run_id=run.id
            )

            if run.status == "requires_action":
                # Handle tool calls
                tool_outputs = await self._handle_tool_calls(run)

                if tool_outputs:
                    # Submit tool outputs
                    if not self._client:
                        raise RuntimeError("OpenAI client not initialized")
                    if not self.context.thread_id:
                        raise RuntimeError("Thread ID not set")
                    run = await self._client.beta.threads.runs.submit_tool_outputs(
                        thread_id=self.context.thread_id,
                        run_id=run.id,
                        tool_outputs=tool_outputs,
                    )

        # Get the response
        if not self._client:
            raise RuntimeError("OpenAI client not initialized")
        if not self.context.thread_id:
            raise RuntimeError("Thread ID not set")
        messages = await self._client.beta.threads.messages.list(
            thread_id=self.context.thread_id, order="desc", limit=1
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
                content = content_block.text.value
                self.context.add_message("assistant", content)
                return content

        return "No response"

    async def _handle_tool_calls(self, run: "Run") -> List["ToolOutput"]:
        """Handle tool calls from the agent.

        Args:
            run: The OpenAI run object with tool calls

        Returns:
            Tool outputs to submit back to the run

        Raises:
            PipelineResumeException: When resume_pipeline is called
        """
        if not run.required_action:
            return []
        tool_calls = run.required_action.submit_tool_outputs.tool_calls
        tool_outputs: List["ToolOutput"] = []
        self.context.last_tool_calls = []

        for tool_call in tool_calls:
            logger.info(
                f"Agent '{self.agent.name}' calling tool: {tool_call.function.name}"
            )

            # Record tool call
            self.context.last_tool_calls.append(
                {
                    "name": tool_call.function.name,
                    "arguments": tool_call.function.arguments,
                }
            )

            # Special handling for resume_pipeline
            if tool_call.function.name == "resume_pipeline":
                logger.info(
                    "resume_pipeline tool called - extracting data from conversation"
                )

                # Extract collected data using structured outputs if schema is available
                collected_data = {}
                if self.context.data_schema:
                    try:
                        # Use structured outputs to extract data from conversation history
                        collected_data = await self._extract_data_with_schema(
                            self.context.data_schema
                        )
                        logger.info(f"Extracted structured data: {collected_data}")
                    except Exception as e:
                        logger.error(f"Failed to extract structured data: {e}")
                        # Try to parse arguments as fallback
                        try:
                            args = json.loads(tool_call.function.arguments)
                            collected_data = args.get("collected_data", {})
                        except json.JSONDecodeError:
                            logger.warning(
                                "Could not parse tool arguments, using empty data"
                            )
                else:
                    # No schema, try to parse the arguments
                    try:
                        args = json.loads(tool_call.function.arguments)
                        collected_data = args.get("collected_data", {})
                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to parse tool arguments: {e}")
                        logger.error(f"Raw arguments: {tool_call.function.arguments}")
                        collected_data = {}

                # This exception will bubble up and trigger pipeline resume
                raise PipelineResumeException(collected_data=collected_data)

            # For other tools, execute them
            # TODO: Implement general tool execution
            tool_outputs.append(
                cast(
                    "ToolOutput",
                    {
                        "tool_call_id": tool_call.id,
                        "output": json.dumps({"status": "success"}),
                    },
                )
            )

        return tool_outputs

    def get_conversation_history(self) -> List[Dict[str, str]]:
        """Get the full conversation history.

        Returns:
            List of messages with role and content
        """
        return self.context.messages.copy()

    async def _extract_data_with_schema(
        self, schema_class: Type[BaseModel]
    ) -> Dict[str, Any]:
        """Extract structured data from conversation using the provided schema.

        Uses OpenAI's structured outputs to extract data that matches the
        pipeline's data schema from the conversation history.

        Args:
            schema_class: Pydantic model class defining the expected data structure

        Returns:
            Dictionary of extracted data matching the schema

        Raises:
            Exception: If data extraction fails
        """
        # Build extraction prompt with conversation history
        conversation_text = "\n".join(
            [
                f"{msg['role'].upper()}: {msg['content']}"
                for msg in self.context.messages
            ]
        )

        extraction_prompt = f"""
Based on the following conversation, extract the information that was collected:

{conversation_text}

Extract all the information that matches the required schema and return it as structured data.
"""

        # Use OpenAI's beta.chat.completions.parse for structured output
        try:
            if not self._client:
                raise RuntimeError("OpenAI client not set on executor")

            response = await self._client.beta.chat.completions.parse(
                model="gpt-4.1-nano",  # Use a model that supports structured outputs
                messages=[
                    {
                        "role": "system",
                        "content": "You are a data extraction assistant. Extract information from conversations and return it in the requested format.",
                    },
                    {"role": "user", "content": extraction_prompt},
                ],
                response_format=schema_class,
            )

            # Get the parsed data
            if response.choices and response.choices[0].message.parsed:
                extracted_data = response.choices[0].message.parsed
                # Convert Pydantic model to dict
                if hasattr(extracted_data, "model_dump"):
                    return extracted_data.model_dump()
                if hasattr(extracted_data, "dict"):
                    return extracted_data.dict()
                return dict(extracted_data)
            logger.warning("No parsed data in response")
            return {}

        except Exception as e:
            logger.error(f"Failed to extract data with schema: {e}")
            raise
