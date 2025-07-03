"""Unified agent context for maintaining state throughout execution.

This module provides a centralized context that carries all agent state,
ensuring that tools and configuration are never lost during execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type

if TYPE_CHECKING:
    from pydantic import BaseModel

    from src.core.context import PipelineContext


@dataclass
class AgentContext:
    """All agent state in one place.

    This context carries all mutable state for an agent execution,
    while the agent instance itself remains immutable.

    Attributes:
        agent_id: The OpenAI agent ID
        agent_name: Human-readable agent name
        session_id: Unique session identifier
        thread_id: OpenAI thread ID (created on first message)
        tools: List of tools (immutable after creation)
        pipeline_context: Optional pipeline context if in pipeline mode
        is_pipeline: Whether this is a pipeline execution
        messages: Conversation history
        last_tool_calls: Most recent tool calls for tracking
        metadata: Additional metadata for the session
    """

    # Identity
    agent_id: str
    agent_name: str
    session_id: str

    # Execution state
    thread_id: Optional[str] = None

    # Tools (immutable after creation)
    tools: List[Any] = field(default_factory=list)

    # Pipeline specific (optional)
    pipeline_context: Optional[PipelineContext] = None
    is_pipeline: bool = False

    # Conversation state
    messages: List[Dict[str, str]] = field(default_factory=list)
    last_tool_calls: List[Dict[str, Any]] = field(default_factory=list)

    # Additional metadata
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Data collection schema (optional)
    data_schema: Optional[Type[BaseModel]] = None

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation history.

        Args:
            role: Message role ('user' or 'assistant')
            content: Message content
        """
        self.messages.append({"role": role, "content": content})

    def get_tool_names(self) -> List[str]:
        """Get list of tool names available to the agent.

        Returns:
            List of tool names
        """
        return [tool.name for tool in self.tools if hasattr(tool, "name")]

    def has_pipeline_tools(self) -> bool:
        """Check if the agent has pipeline-specific tools.

        Returns:
            True if resume_pipeline tool is present
        """
        return "resume_pipeline" in self.get_tool_names()

    def to_dict(self) -> Dict[str, Any]:
        """Convert context to dictionary for serialization.

        Returns:
            Dictionary representation of the context
        """
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "session_id": self.session_id,
            "thread_id": self.thread_id,
            "tool_names": self.get_tool_names(),
            "is_pipeline": self.is_pipeline,
            "message_count": len(self.messages),
            "metadata": self.metadata,
        }
