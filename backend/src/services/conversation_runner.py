"""Conversation runner for executing agent conversations."""

import json
import logging
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import (
    Any,
    AsyncGenerator,
    Dict,
    List,
    Type,
    TypedDict,
    Union,
    cast,
)

import mlflow
from agents import Agent, Runner, RunResult, TResponseInputItem

from .history.base import ConversationHistoryManager
from .mcp.mcp_server_manager import MCPServerManager

logger = logging.getLogger(__name__)

# Import the exception only if running in pipeline context
try:
    from src.plugins.core.agent.pipeline_tools import (
        PipelineResumeException as _PipelineResumeException,
    )

    PipelineResumeException: Type[Exception] = _PipelineResumeException
except ImportError:
    # Define a dummy exception for when not running in pipeline context
    class _DummyPipelineResumeException(Exception):
        """Dummy exception when not in pipeline context."""

    PipelineResumeException = _DummyPipelineResumeException


# Type definitions for message items
class MessageItem(TypedDict, total=False):
    """Type for message items in conversation history."""

    role: str
    content: str


def extract_content_from_response_item(
    item: TResponseInputItem,
) -> Union[str, List[Any], None]:
    """Extract content from a TResponseInputItem, handling various types."""
    content = None

    # Check if it's a dict-like object with 'content' attribute
    if hasattr(item, "content"):
        content = getattr(item, "content", None)
    # For dict-like items, safely check for 'content' key
    elif hasattr(item, "get"):
        content = item.get("content")

    # If content is a structured format with 'type' and 'text', extract the text
    if isinstance(content, dict):
        # Cast to Dict[str, Any] to satisfy type checker
        content_dict = cast("Dict[str, Any]", content)
        if "type" in content_dict and content_dict["type"] == "output_text":
            return content_dict.get("text", "")

    # If content is a list, check each item for structured format
    if isinstance(content, list):
        text_parts = []
        for content_item in content:
            if isinstance(content_item, dict):
                if (
                    content_item.get("type") == "output_text"
                    or content_item.get("type") == "text"
                ):
                    text_parts.append(str(content_item.get("text", "")))
                elif "text" in content_item and len(content_item) == 1:
                    # Handle simple {"text": "..."} format
                    text_parts.append(str(content_item["text"]))
                else:
                    # For other dict formats, append as-is if it's the only item
                    if len(content) == 1:
                        return content
            else:
                # Non-dict items in list
                text_parts.append(str(content_item))

        # If we extracted text parts, join them
        if text_parts:
            return " ".join(text_parts)

    # Ensure return type matches the function signature
    if content is None:
        return None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return content
    # For other types, return None to match function signature
    return None


def get_role_from_response_item(item: TResponseInputItem) -> Union[str, None]:
    """Extract role from a TResponseInputItem, handling various types."""
    # Check if it's a dict-like object with 'role' attribute
    if hasattr(item, "role"):
        return getattr(item, "role", None)
    # For dict-like items, safely check for 'role' key
    if hasattr(item, "get"):
        result = item.get("role")
        return str(result) if result is not None else None
    return None


def serialize_response_item(item: TResponseInputItem) -> Dict[str, Any]:
    """Convert a TResponseInputItem to a serializable dictionary."""
    # Extract role and content
    role = get_role_from_response_item(item)
    content = extract_content_from_response_item(item)

    # Build a basic dictionary representation
    result: Dict[str, Any] = {}
    if role is not None:
        result["role"] = role
    if content is not None:
        result["content"] = content

    # Check for additional fields that might be present
    if hasattr(item, "get"):
        # For dict-like items, include type if present
        item_type = item.get("type")
        if item_type:
            result["type"] = item_type

    return result


class ConversationRunner:
    """Handles the execution of agent conversations."""

    def __init__(
        self,
        history_manager: ConversationHistoryManager,
        mcp_manager: MCPServerManager,
        enable_mlflow: bool = True,
    ) -> None:
        """
        Initialize conversation runner.

        Args:
            history_manager: Manages conversation history
            mcp_manager: Manages MCP server connections
            enable_mlflow: Whether to enable MLflow tracking
        """
        self.history_manager = history_manager
        self.mcp_manager = mcp_manager
        self.enable_mlflow = enable_mlflow

        if self.enable_mlflow:
            try:
                from mlflow.openai import autolog

                autolog()
                mlflow.set_experiment("OpenAI Agent")
            except ImportError:
                logger.info("MLflow not available, disabling tracking")
                self.enable_mlflow = False

    async def run_conversation(
        self,
        session_id: str,
        user_message: str,
        agent_map: Dict[str, Agent],
        default_agent_name: str,
        stream: bool = False,
    ) -> Union[str, AsyncGenerator[str, None]]:
        """
        Run a conversation turn.

        Args:
            session_id: Unique session identifier
            user_message: User's message
            agent_map: Map of agent names to Agent instances
            default_agent_name: Default agent to start with
            stream: Whether to stream responses

        Returns:
            Agent response (string or async generator if streaming)

        Raises:
            ValueError: If user_message is empty or whitespace-only
        """
        # Validate user message content before processing
        if not user_message or not user_message.strip():
            raise ValueError("User message content must be non-empty")

        logger.info(f"\n--- Running conversation turn for session: {session_id} ---")

        # Load history
        (
            full_history_items,
            last_agent_name,
            context_obj,
        ) = await self.history_manager.load_history(session_id)
        logger.info(
            f"Loaded history: {len(full_history_items)} items. Last agent: {last_agent_name}"
        )

        # Determine current agent
        start_agent_name = default_agent_name
        if last_agent_name and last_agent_name in agent_map:
            start_agent_name = last_agent_name

        current_agent = agent_map.get(start_agent_name)
        if not current_agent:
            return "Error: Agent not found"

        logger.info(f"Starting with agent: {current_agent.name}")
        logger.info(f"Agent has {len(getattr(current_agent, 'tools', []))} tools")

        # CRITICAL FIX: Check for pipeline context and inject tools if needed
        if hasattr(context_obj, "_pipeline_tools"):
            pipeline_tools = context_obj._pipeline_tools
            logger.info(f"Found {len(pipeline_tools)} pipeline tools in context")

            # Check if agent is missing resume_pipeline tool
            has_resume_tool = any(
                getattr(tool, "name", "") == "resume_pipeline"
                for tool in getattr(current_agent, "tools", [])
            )

            if not has_resume_tool and "resume_pipeline" in pipeline_tools:
                logger.warning(
                    f"Agent '{current_agent.name}' missing resume_pipeline tool - injecting now"
                )
                if not hasattr(current_agent, "tools"):
                    current_agent.tools = []
                current_agent.tools.append(pipeline_tools["resume_pipeline"])
                logger.info(
                    f"✅ Injected resume_pipeline tool - agent now has {len(current_agent.tools)} tools"
                )

        if hasattr(current_agent, "tools"):
            for tool in current_agent.tools:
                logger.info(f"  - Tool: {getattr(tool, 'name', 'unnamed')}")

        # Prepare conversation input
        filtered_input_items = self._filter_history(full_history_items)
        current_input_items: List[TResponseInputItem] = []

        # Convert filtered items to TResponseInputItem format
        for item in filtered_input_items:
            if item.get("role") and item.get("content"):
                # Create a simple message item that conforms to EasyInputMessageParam
                current_input_items.append(cast("TResponseInputItem", item))

        # Add the user message
        current_input_items.append(
            cast("TResponseInputItem", {"role": "user", "content": user_message})
        )

        # Create run kwargs with context
        run_kwargs = {"context": context_obj}

        # Execute the conversation
        try:
            response = await self._execute_with_mlflow(
                current_agent, current_input_items, session_id, run_kwargs
            )

            # Save updated history
            updated_history_items = response.to_input_list()
            final_agent_name = response.last_agent.name

            # Log tool calls for debugging
            logger.info(f"Response items count: {len(updated_history_items)}")
            for idx, response_item in enumerate(updated_history_items):
                # Use helper functions to extract role and type safely
                role = get_role_from_response_item(response_item) or "unknown"
                # Check for type if item has a get method
                item_type = "unknown"
                if hasattr(response_item, "get"):
                    type_val = response_item.get("type")
                    item_type = str(type_val) if type_val is not None else "unknown"

                if item_type == "function_call" or role == "tool_call":
                    logger.info(
                        f"🔧 TOOL CALL DETECTED at index {idx}: {response_item}"
                    )
                elif item_type == "function_call_output" or role == "tool_output":
                    logger.info(f"📤 TOOL OUTPUT at index {idx}: {response_item}")

            # Convert TResponseInputItem list to Dict[str, Any] list for history manager
            history_items: List[Dict[str, Any]] = []
            for response_item in updated_history_items:
                # Convert each item to a simple dict
                item_role = get_role_from_response_item(response_item)
                item_content = extract_content_from_response_item(response_item)
                if item_role is not None and item_content is not None:
                    history_items.append({"role": item_role, "content": item_content})

            await self.history_manager.save_history(
                session_id, history_items, final_agent_name, context_obj
            )

            logger.info(
                f"Saved history ({len(updated_history_items)} items) for session {session_id}"
            )

            # Extract the final output from the response
            # The last assistant message in the list is the response
            final_output = ""
            for response_item in reversed(updated_history_items):
                role_value = get_role_from_response_item(response_item)
                content = extract_content_from_response_item(response_item)

                if role_value == "assistant" and content:
                    # Handle structured content format from OpenAI agents
                    if isinstance(content, list):
                        # Extract text from structured content
                        text_parts: List[str] = []
                        for content_item in content:
                            if (
                                isinstance(content_item, dict)
                                and content_item.get("type") == "output_text"
                            ):
                                text_parts.append(str(content_item.get("text", "")))
                        final_output = "".join(text_parts)
                    else:
                        # Simple string content
                        final_output = str(content)
                    break

            # Return response
            if stream:
                # For streaming, return the final output directly
                # The CLI will handle it as a non-streaming response
                return final_output
            return final_output

        except PipelineResumeException:
            # Re-raise PipelineResumeException so it can be caught by the agent plugin
            raise
        except Exception as e:
            logger.info(f"Error during conversation: {e}")
            import traceback

            traceback.print_exc()
            return "An error occurred while processing your request."

    def _filter_history(
        self, full_history_items: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Filter out tool calls and outputs from history."""
        filtered_items: List[Dict[str, Any]] = []
        for item in full_history_items:
            # Skip items that have tool_call or tool_output role
            if item.get("role") not in [
                "tool_call",
                "tool_output",
            ]:
                filtered_items.append(item)
        return filtered_items

    async def _execute_with_mlflow(
        self,
        agent: Agent,
        input_items: List[TResponseInputItem],
        session_id: str,
        run_kwargs: Dict[str, Any],
    ) -> RunResult:
        """Execute agent run with MLflow tracking."""
        if not self.enable_mlflow:
            return await Runner.run(agent, input_items, **run_kwargs)

        # Create MLflow run
        timestamp = int(time.time())
        formatted_time = datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime(
            "%H:%M:%S"
        )
        run_name = f"Agent: {agent.name} | Session: {session_id[:8]} | {formatted_time}"

        with mlflow.start_run(run_name=run_name) as run:
            # Log metadata
            mlflow.set_tag("session_id", session_id)
            mlflow.set_tag("agent_name", agent.name)
            mlflow.set_tag("model", agent.model)
            mlflow.set_tag("tools_count", len(agent.tools))

            # Execute
            start_time = time.time()
            try:
                response = await Runner.run(agent, input_items, **run_kwargs)
            except PipelineResumeException:
                # Re-raise PipelineResumeException so it can be caught by the agent plugin
                raise

            execution_time = time.time() - start_time

            # Log metrics
            mlflow.log_metric("execution_time_seconds", execution_time)

            # Get final output for metrics
            final_output = ""
            for item in reversed(response.to_input_list()):
                role_mlflow = get_role_from_response_item(item)
                content = extract_content_from_response_item(item)

                if role_mlflow == "assistant" and content:
                    # Handle structured content format from OpenAI agents
                    if isinstance(content, list):
                        # Extract text from structured content
                        text_parts: List[str] = []
                        for content_item in content:
                            if (
                                isinstance(content_item, dict)
                                and content_item.get("type") == "output_text"
                            ):
                                text_parts.append(str(content_item.get("text", "")))
                        final_output = "".join(text_parts)
                    else:
                        # Simple string content
                        final_output = str(content)
                    break
            mlflow.log_metric("response_length", len(final_output))

            # Log conversation history as artifact
            with tempfile.NamedTemporaryFile(
                mode="w", delete=False, suffix=".json"
            ) as f:
                # Convert response items to serializable format
                serializable_history = []
                for item in response.to_input_list():
                    serialized = serialize_response_item(item)
                    if serialized:  # Only add non-empty dicts
                        serializable_history.append(serialized)
                json.dump(serializable_history, f, indent=2)
                history_path = f.name

            mlflow.log_artifact(history_path, "conversation_history")
            Path(history_path).unlink()

            logger.info(f"MLflow run created: {run.info.run_id}")

            return response
