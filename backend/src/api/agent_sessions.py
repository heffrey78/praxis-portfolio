"""API endpoints for agent session management."""

import logging
from typing import Any, AsyncIterator, Dict, List, Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.core.agent_plugin_executor import AgentPluginExecutor
from src.core.agent_session import AgentSessionManager, SessionState
from src.core.task_manager import TaskManager
from src.services.agent_service import AgentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agent-sessions", tags=["agent-sessions"])


# Request/Response models
class CreateSessionRequest(BaseModel):
    """Request to create a new agent session."""

    agent_name: str
    initial_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class SessionResponse(BaseModel):
    """Response containing session information."""

    session_id: str
    task_id: str
    agent_name: str
    interface: str
    state: str
    created_at: str
    updated_at: str
    metadata: Dict[str, Any]
    checkpoint_id: Optional[str] = None


class MessageRequest(BaseModel):
    """Request to send a message to a session."""

    message: str
    stream: bool = False


class MessageResponse(BaseModel):
    """Response from sending a message."""

    session_id: str
    turn_id: int
    content: str
    metadata: Optional[Dict[str, Any]] = None


class SuspendRequest(BaseModel):
    """Request to suspend a session."""

    reason: Optional[str] = "api_requested"


class SuspendResponse(BaseModel):
    """Response from suspending a session."""

    session_id: str
    checkpoint_id: str
    message: str


class ListSessionsRequest(BaseModel):
    """Request to list sessions."""

    state: Optional[str] = None
    agent_name: Optional[str] = None
    interface: Optional[str] = None
    limit: int = 100


# Dependencies
def get_session_manager() -> AgentSessionManager:
    """Get session manager instance."""
    from pathlib import Path

    storage_dir = Path("./artifacts")
    task_manager = TaskManager("./artifacts")
    return AgentSessionManager(storage_dir, task_manager)


def get_agent_executor(
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> AgentPluginExecutor:
    """Get agent executor instance."""
    from pathlib import Path

    agent_service = AgentService(
        agent_name="default",
        agents_base_path=Path("agent_configs"),
        history_storage="memory",
    )
    return AgentPluginExecutor(session_manager, agent_service)


# Endpoints
@router.post("/create", response_model=SessionResponse)
async def create_session(
    request: CreateSessionRequest,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> SessionResponse:
    """Create a new agent session."""
    try:
        session = await session_manager.create_session(
            agent_name=request.agent_name,
            interface="api",
            initial_message=request.initial_message,
            metadata=request.metadata,
        )

        return SessionResponse(
            session_id=session.session_id,
            task_id=session.task_id,
            agent_name=session.agent_name,
            interface=session.interface,
            state=session.state.value,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat(),
            metadata=session.metadata,
            checkpoint_id=session.checkpoint_id,
        )

    except Exception as e:
        logger.error(f"Error creating session: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> SessionResponse:
    """Get session details."""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")

    return SessionResponse(
        session_id=session.session_id,
        task_id=session.task_id,
        agent_name=session.agent_name,
        interface=session.interface,
        state=session.state.value,
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat(),
        metadata=session.metadata,
        checkpoint_id=session.checkpoint_id,
    )


@router.post("/list", response_model=List[SessionResponse])
async def list_sessions(
    request: ListSessionsRequest,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> List[SessionResponse]:
    """List sessions with optional filters."""
    # Parse state if provided
    state_enum = None
    if request.state:
        try:
            state_enum = SessionState(request.state)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid state: {request.state}. Valid states: {[s.value for s in SessionState]}",
            ) from None

    sessions = await session_manager.list_sessions(
        state=state_enum,
        agent_name=request.agent_name,
        interface=request.interface,
        limit=request.limit,
    )

    return [
        SessionResponse(
            session_id=s.session_id,
            task_id=s.task_id,
            agent_name=s.agent_name,
            interface=s.interface,
            state=s.state.value,
            created_at=s.created_at.isoformat(),
            updated_at=s.updated_at.isoformat(),
            metadata=s.metadata,
            checkpoint_id=s.checkpoint_id,
        )
        for s in sessions
    ]


@router.post("/{session_id}/messages", response_model=None)
async def send_message(
    session_id: str,
    request: MessageRequest,
    executor: AgentPluginExecutor = Depends(get_agent_executor),
) -> Union[StreamingResponse, MessageResponse]:
    """Send a message to an active session."""
    if request.stream:
        # Return streaming response
        async def event_stream() -> AsyncIterator[str]:
            import json

            try:
                async for event in executor.execute_interactive(
                    agent_name="",  # Will be loaded from session
                    interface="api",
                    session_id=session_id,
                    initial_message=request.message,
                    stream=True,
                ):
                    # Convert to SSE format
                    yield f"data: {json.dumps({'type': event.type, 'data': event.data})}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'data': {'message': str(e)}})}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")
    # Non-streaming response
    try:
        response_content = ""
        turn_id = 0

        async for event in executor.execute_interactive(
            agent_name="",  # Will be loaded from session
            interface="api",
            session_id=session_id,
            initial_message=request.message,
            stream=False,
        ):
            if event.type == "message" and event.data.get("role") == "assistant":
                response_content += event.data.get("content", "")
                turn_id += 1

        return MessageResponse(
            session_id=session_id,
            turn_id=turn_id,
            content=response_content,
        )

    except Exception as e:
        logger.error(f"Error sending message to session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/{session_id}/suspend", response_model=SuspendResponse)
async def suspend_session(
    session_id: str,
    request: SuspendRequest,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> SuspendResponse:
    """Suspend an active session."""
    try:
        # Get current session
        session = await session_manager.get_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404, detail=f"Session {session_id} not found"
            )

        if session.state != SessionState.ACTIVE:
            raise HTTPException(
                status_code=400,
                detail=f"Session is not active (current state: {session.state.value})",
            )

        # In a real implementation, would need to get conversation state
        # from the running executor
        checkpoint_id = await session_manager.suspend_session(
            session_id,
            conversation_state={"api_suspend": True},  # Placeholder
            reason=request.reason or "api_requested",
        )

        return SuspendResponse(
            session_id=session_id,
            checkpoint_id=checkpoint_id,
            message="Session suspended successfully",
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error suspending session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/{session_id}/resume", response_model=SessionResponse)
async def resume_session(
    session_id: str,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> SessionResponse:
    """Resume a suspended session."""
    try:
        session, _ = await session_manager.resume_session(session_id, interface="api")

        return SessionResponse(
            session_id=session.session_id,
            task_id=session.task_id,
            agent_name=session.agent_name,
            interface=session.interface,
            state=session.state.value,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat(),
            metadata=session.metadata,
            checkpoint_id=session.checkpoint_id,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error resuming session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/{session_id}/complete")
async def complete_session(
    session_id: str,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> Dict[str, str]:
    """Mark a session as completed."""
    try:
        await session_manager.complete_session(session_id)
        return {"status": "completed", "session_id": session_id}

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.error(f"Error completing session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    session_manager: AgentSessionManager = Depends(get_session_manager),
) -> Dict[str, str]:
    """Delete a session (only if completed or failed)."""
    try:
        session = await session_manager.get_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404, detail=f"Session {session_id} not found"
            )

        if session.state not in (SessionState.COMPLETED, SessionState.FAILED):
            raise HTTPException(
                status_code=400,
                detail=f"Can only delete completed or failed sessions (current: {session.state.value})",
            )

        # Delete session file
        from pathlib import Path

        session_file = Path(f"./artifacts/agent_sessions/{session_id}.json")
        if session_file.exists():
            session_file.unlink()

        # Delete checkpoint if exists
        if session.checkpoint_id:
            checkpoint_file = Path(
                f"./artifacts/agent_checkpoints/{session.checkpoint_id}.json"
            )
            if checkpoint_file.exists():
                checkpoint_file.unlink()

        return {"status": "deleted", "session_id": session_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e)) from e
