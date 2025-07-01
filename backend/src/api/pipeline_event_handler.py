"""API event handler for pipeline execution with web interface support."""

import asyncio
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional

from src.core.pipeline_events import (
    AgentInteractionEvent,
    EventType,
    PipelineEvent,
    PipelineEventHandler,
)


class APIPipelineEventHandler(PipelineEventHandler):
    """API handler for pipeline events with SSE/WebSocket support."""

    def __init__(self) -> None:
        self._event_queue: asyncio.Queue = asyncio.Queue()
        self._input_queues: Dict[str, asyncio.Queue] = {}  # session_id -> input queue
        self._event_history: List[Dict[str, Any]] = []
        self._active_sessions: Dict[str, Dict[str, Any]] = {}

    async def handle_event(self, event: PipelineEvent) -> None:
        """Handle pipeline events for API consumption."""
        # Convert event to dict for JSON serialization
        event_dict = {
            "type": event.type.value,
            "pipeline_id": event.pipeline_id,
            "task_id": event.task_id,
            "timestamp": event.timestamp,
            "data": event.data,
        }

        # Add agent-specific fields if applicable
        if isinstance(event, AgentInteractionEvent):
            update_dict: Dict[str, Any] = {
                "session_id": event.session_id,
                "agent_name": event.agent_name,
                "step_name": event.step_name,
            }
            if event.message is not None:
                update_dict["message"] = event.message
            if event.metadata is not None:
                update_dict["metadata"] = event.metadata
            event_dict.update(update_dict)

        # Store in history
        self._event_history.append(event_dict)

        # Queue for SSE/WebSocket streaming
        await self._event_queue.put(event_dict)

        # Handle special cases
        if event.type == EventType.USER_INPUT_REQUIRED:
            if isinstance(event, AgentInteractionEvent):
                # Create input queue for this session
                if event.session_id not in self._input_queues:
                    self._input_queues[event.session_id] = asyncio.Queue()

                # Mark session as waiting for input
                self._active_sessions[event.session_id] = {
                    "status": "waiting_for_input",
                    "agent_name": event.agent_name,
                    "step_name": event.step_name,
                    "last_event": event_dict,
                }

        elif event.type == EventType.STEP_SUSPENDED:
            # Store suspension info for resume
            step_name = event.data.get("step_name")
            if step_name:
                self._active_sessions[step_name] = {
                    "status": "suspended",
                    "suspend_data": event.data,
                }

    async def wait_for_user_input(self, event: AgentInteractionEvent) -> str:
        """Wait for user input via API."""
        session_id = event.session_id

        # Ensure input queue exists
        if session_id not in self._input_queues:
            self._input_queues[session_id] = asyncio.Queue()

        # Send event indicating we're waiting for input
        await self.handle_event(event)

        # Wait for input to arrive via API
        try:
            # Wait with timeout to prevent hanging
            user_input = await asyncio.wait_for(
                self._input_queues[session_id].get(),
                timeout=300.0,  # 5 minute timeout
            )

            # Send event that input was received
            input_event = AgentInteractionEvent(
                type=EventType.USER_INPUT_RECEIVED,
                pipeline_id=event.pipeline_id,
                task_id=event.task_id,
                timestamp=datetime.now(timezone.utc).timestamp(),
                session_id=session_id,
                agent_name=event.agent_name,
                step_name=event.step_name,
                message=user_input,
                data={"user_input": user_input},
            )
            await self.handle_event(input_event)

            return user_input

        except asyncio.TimeoutError:
            # Timeout waiting for input
            return "/cancel"  # Cancel the session

    async def send_user_input(self, session_id: str, user_input: str) -> bool:
        """Send user input to waiting session."""
        if session_id in self._input_queues:
            await self._input_queues[session_id].put(user_input)
            return True
        return False

    async def get_events_stream(self) -> AsyncGenerator[Any, None]:
        """Get event stream for SSE/WebSocket."""
        while True:
            event = await self._event_queue.get()
            yield event

    def get_session_status(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a session."""
        return self._active_sessions.get(session_id)

    def get_event_history(self, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get event history, optionally filtered by task."""
        if task_id:
            return [e for e in self._event_history if e["task_id"] == task_id]
        return self._event_history.copy()

    def cleanup_session(self, session_id: str) -> None:
        """Clean up session resources."""
        if session_id in self._input_queues:
            del self._input_queues[session_id]
        if session_id in self._active_sessions:
            del self._active_sessions[session_id]
