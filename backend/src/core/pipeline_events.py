"""Event system for pipeline execution with interactive support."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, Optional


class EventType(Enum):
    """Pipeline event types."""

    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    STEP_FAILED = "step_failed"
    STEP_SUSPENDED = "step_suspended"

    # Interactive events
    AGENT_MESSAGE = "agent_message"
    USER_INPUT_REQUIRED = "user_input_required"
    USER_INPUT_RECEIVED = "user_input_received"

    # Pipeline events
    PIPELINE_STARTED = "pipeline_started"
    PIPELINE_COMPLETED = "pipeline_completed"
    PIPELINE_FAILED = "pipeline_failed"
    PIPELINE_SUSPENDED = "pipeline_suspended"
    PIPELINE_RESUMED = "pipeline_resumed"


@dataclass
class PipelineEvent:
    """Base pipeline event."""

    type: EventType
    pipeline_id: str
    task_id: str
    timestamp: float
    data: Dict[str, Any]


@dataclass
class AgentInteractionEvent(PipelineEvent):
    """Event for agent interactions."""

    session_id: str
    agent_name: str
    step_name: str
    message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    agent_model: Optional[str] = None


class PipelineEventHandler(ABC):
    """Abstract base class for pipeline event handlers."""

    @abstractmethod
    async def handle_event(self, event: PipelineEvent) -> Optional[Any]:
        """Handle a pipeline event."""

    @abstractmethod
    async def wait_for_user_input(self, event: AgentInteractionEvent) -> str:
        """Wait for user input (CLI, API, etc)."""


class PipelineEventBus:
    """Central event bus for pipeline execution."""

    def __init__(self) -> None:
        self._handlers: Dict[str, PipelineEventHandler] = {}
        self._event_callbacks: Dict[EventType, list[Callable]] = {}

    def register_handler(self, interface: str, handler: PipelineEventHandler) -> None:
        """Register an event handler for an interface (cli, api, etc)."""
        self._handlers[interface] = handler

    def subscribe(
        self,
        event_type: EventType,
        callback: Callable[[PipelineEvent], Awaitable[None]],
    ) -> None:
        """Subscribe to specific event types."""
        if event_type not in self._event_callbacks:
            self._event_callbacks[event_type] = []
        self._event_callbacks[event_type].append(callback)

    async def publish(self, event: PipelineEvent) -> None:
        """Publish an event to all subscribers."""
        # Call type-specific callbacks
        if event.type in self._event_callbacks:
            for callback in self._event_callbacks[event.type]:
                await callback(event)

        # Let handlers process the event
        for handler in self._handlers.values():
            await handler.handle_event(event)

    def get_handler(self, interface: str) -> Optional[PipelineEventHandler]:
        """Get handler for specific interface."""
        return self._handlers.get(interface)
