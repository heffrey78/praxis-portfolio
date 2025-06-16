"""Conversation runner for executing agent conversations."""

import json
import logging
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import (
    Any,
    Dict,
    List,
    Protocol,
    TypedDict,
    Union,
)

import mlflow

from .history.base import ConversationHistoryManager
from .mcp.mcp_server_manager import MCPServerManager

logger = logging.getLogger(__name__)


# Type definitions for message items
class MessageItem(TypedDict, total=False):
    """Type for message items in conversation history."""

    role: str
    content: str


# Define Agent protocol for internal use
class AgentProtocol(Protocol):
    """Protocol defining the Agent interface we need."""

    name: str
    model: Union[str, Any, None]  # Real agent can have Model object or None
    tools: List[Any]  # More flexible type for tools


# Define Response protocol
class ResponseProtocol(Protocol):
    """Protocol for response objects."""

    final_output: str
    last_agent: AgentProtocol

    def to_input_list(self) -> List[Dict[str, Any]]:
        """Convert to input list."""
        ...


# Stub implementations
class _AgentStub:
    """Stub Agent implementation."""

    def __init__(self, name: str = "stub-agent", **kwargs: Any) -> None:
        self.name = name
        self.model = kwargs.get("model", "gpt-4")
        self.tools = kwargs.get("tools", [])


class _RunConfigStub:
    """Stub RunConfig implementation."""


class _MockResponse:
    """Mock response for testing."""

    def __init__(self, agent: AgentProtocol) -> None:
        self.final_output = "Mock response"
        self.last_agent = agent

    def to_input_list(self) -> List[Dict[str, Any]]:
        return [{"role": "assistant", "content": self.final_output}]


class _RunnerStub:
    """Stub Runner implementation."""

    @staticmethod
    async def run(agent: Any, input_items: Any, **kwargs: Any) -> ResponseProtocol:
        """Stub run method."""
        # Unused arguments are part of the interface
        _ = input_items
        _ = kwargs
        return _MockResponse(agent)


# Import from the actual openai-agents package
try:
    from openai_agents import Agent, RunConfig, Runner, TResponseInputItem

    _agents_available = True
except ImportError:
    # For environments where openai-agents is not installed
    # Use the local stub for testing
    try:
        import agents

        Agent = agents.Agent
        # These don't exist in the stub, so define them
        RunConfig = Any
        Runner = _RunnerStub
        TResponseInputItem = Dict[str, Any]
        _agents_available = False
    except ImportError:
        # Fallback to complete stubs
        Agent = _AgentStub
        RunConfig = Any
        Runner = _RunnerStub
        TResponseInputItem = Dict[str, Any]
        _agents_available = False


class ConversationRunner:
    """Handles the execution of agent conversations."""

    def __init__(
        self,
        history_manager: ConversationHistoryManager,
        mcp_manager: MCPServerManager,
        enable_mlflow: bool = True,
    ):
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
        agent_map: Dict[str, AgentProtocol],
        default_agent_name: str,
        stream: bool = False,
    ) -> Union[str, Any]:  # Returns string or async generator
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
        """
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

        # Prepare conversation input
        filtered_input_items = self._filter_history(full_history_items)
        current_input_items = list(filtered_input_items)
        current_input_items.append({"role": "user", "content": user_message})

        # Create run config
        run_config = RunConfig()
        run_kwargs = {"run_config": run_config, "context": context_obj}

        # Execute the conversation
        try:
            response = await self._execute_with_mlflow(
                current_agent, current_input_items, session_id, run_kwargs
            )

            # Save updated history
            updated_history_items = response.to_input_list()
            final_agent_name = response.last_agent.name
            await self.history_manager.save_history(
                session_id, updated_history_items, final_agent_name, context_obj
            )

            logger.info(
                f"Saved history ({len(updated_history_items)} items) for session {session_id}"
            )

            # Return response
            if stream:

                async def stream_generator() -> Any:
                    yield response.final_output

                return stream_generator()
            return response.final_output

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
            if (
                isinstance(item, dict)
                and item.get("role")
                not in [
                    "tool_call",
                    "tool_output",
                ]
                or not isinstance(item, dict)
            ):
                filtered_items.append(item)
        return filtered_items

    async def _execute_with_mlflow(
        self,
        agent: AgentProtocol,
        input_items: List[Dict[str, Any]],
        session_id: str,
        run_kwargs: Dict[str, Any],
    ) -> ResponseProtocol:
        """Execute agent run with MLflow tracking."""
        if not self.enable_mlflow:
            # Runner.run returns ResponseProtocol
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
            response = await Runner.run(agent, input_items, **run_kwargs)
            execution_time = time.time() - start_time

            # Log metrics
            mlflow.log_metric("execution_time_seconds", execution_time)
            mlflow.log_metric("response_length", len(response.final_output))

            # Log conversation history as artifact
            with tempfile.NamedTemporaryFile(
                mode="w", delete=False, suffix=".json"
            ) as f:
                json.dump(response.to_input_list(), f, indent=2)
                history_path = f.name

            mlflow.log_artifact(history_path, "conversation_history")
            Path(history_path).unlink()

            logger.info(f"MLflow run created: {run.info.run_id}")

            return response
