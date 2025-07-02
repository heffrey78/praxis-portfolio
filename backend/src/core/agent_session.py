"""Agent session management for unified interactive experience across interfaces."""

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import aiofiles


class SessionState(Enum):
    """States an agent session can be in."""

    CREATED = "created"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class AgentSession:
    """Represents an agent conversation session."""

    session_id: str
    task_id: str
    agent_name: str
    interface: str  # cli, api, graphql, webhook
    state: SessionState
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)
    checkpoint_id: Optional[str] = None
    parent_session_id: Optional[str] = None  # For forked sessions

    def to_dict(self) -> Dict[str, Any]:
        """Convert session to dictionary for serialization."""
        return {
            "session_id": self.session_id,
            "task_id": self.task_id,
            "agent_name": self.agent_name,
            "interface": self.interface,
            "state": self.state.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata,
            "checkpoint_id": self.checkpoint_id,
            "parent_session_id": self.parent_session_id,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentSession":
        """Create session from dictionary."""
        return cls(
            session_id=data["session_id"],
            task_id=data["task_id"],
            agent_name=data["agent_name"],
            interface=data["interface"],
            state=SessionState(data["state"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            metadata=data.get("metadata", {}),
            checkpoint_id=data.get("checkpoint_id"),
            parent_session_id=data.get("parent_session_id"),
        )


class AgentSessionManager:
    """Centralized session management for all agent interfaces."""

    def __init__(self, storage_dir: Path, task_manager: Any) -> None:
        """Initialize the session manager.

        Args:
            storage_dir: Directory for storing session data
            task_manager: TaskManager instance for task tracking
        """
        self.storage_dir = storage_dir
        self.sessions_dir = storage_dir / "agent_sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self.checkpoints_dir = storage_dir / "agent_checkpoints"
        self.checkpoints_dir.mkdir(parents=True, exist_ok=True)
        self.task_manager = task_manager

    async def create_session(
        self,
        agent_name: str,
        interface: str,
        initial_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
    ) -> AgentSession:
        """Create a new agent session with associated task.

        Args:
            agent_name: Name of the agent to use
            interface: Interface creating the session (cli, api, etc)
            initial_message: Optional initial message
            metadata: Optional metadata to store with session
            task_id: Optional existing task ID to use

        Returns:
            Created AgentSession
        """
        # Create or use provided task for tracking
        if not task_id:
            task_id = self.task_manager.create_task(
                pipeline_id=f"agent:{agent_name}",
                params={
                    "interface": interface,
                    "initial_message": initial_message,
                    "source": interface,
                },
            )

        # Create session
        if task_id is None:
            raise ValueError("Task ID is required for agent session")

        session = AgentSession(
            session_id=str(uuid.uuid4()),
            task_id=task_id,
            agent_name=agent_name,
            interface=interface,
            state=SessionState.CREATED,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            metadata=metadata or {},
        )

        # Save session
        await self._save_session(session)

        # Update task status
        self.task_manager.update_task_status(task_id, "running")

        return session

    async def get_session(self, session_id: str) -> Optional[AgentSession]:
        """Get a session by ID.

        Args:
            session_id: Session ID to retrieve

        Returns:
            AgentSession if found, None otherwise
        """
        session_file = self.sessions_dir / f"{session_id}.json"
        if not session_file.exists():
            return None

        async with aiofiles.open(session_file, "r") as f:
            data = json.loads(await f.read())
            return AgentSession.from_dict(data)

    async def update_session_state(self, session_id: str, state: SessionState) -> None:
        """Update session state.

        Args:
            session_id: Session ID to update
            state: New state
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        session.state = state
        session.updated_at = datetime.now(timezone.utc)
        await self._save_session(session)

        # Update task status based on session state
        task_status = {
            SessionState.ACTIVE: "running",
            SessionState.SUSPENDED: "suspended",
            SessionState.COMPLETED: "completed",
            SessionState.FAILED: "failed",
        }.get(state, "running")

        self.task_manager.update_task_status(session.task_id, task_status)

    async def suspend_session(
        self,
        session_id: str,
        conversation_state: Dict[str, Any],
        reason: str = "user_requested",
    ) -> str:
        """Suspend a session with checkpoint.

        Args:
            session_id: Session ID to suspend
            conversation_state: Current conversation state to checkpoint
            reason: Reason for suspension

        Returns:
            Checkpoint ID
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        # Create checkpoint
        checkpoint_id = str(uuid.uuid4())
        checkpoint_file = self.checkpoints_dir / f"{checkpoint_id}.json"

        checkpoint_data = {
            "checkpoint_id": checkpoint_id,
            "session_id": session_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "conversation_state": conversation_state,
        }

        async with aiofiles.open(checkpoint_file, "w") as f:
            await f.write(json.dumps(checkpoint_data, indent=2))

        # Update session
        session.state = SessionState.SUSPENDED
        session.checkpoint_id = checkpoint_id
        session.updated_at = datetime.now(timezone.utc)
        session.metadata["suspend_reason"] = reason

        await self._save_session(session)
        self.task_manager.update_task_status(session.task_id, "suspended")

        return checkpoint_id

    async def resume_session(
        self, session_id: str, interface: Optional[str] = None
    ) -> Tuple[AgentSession, Dict[str, Any]]:
        """Resume a suspended session.

        Args:
            session_id: Session ID to resume
            interface: Optional interface to switch to

        Returns:
            Tuple of (session, conversation_state)
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        if session.state != SessionState.SUSPENDED:
            raise ValueError(f"Session {session_id} is not suspended")

        # Load checkpoint
        if not session.checkpoint_id:
            raise ValueError(f"Session {session_id} has no checkpoint")

        checkpoint_file = self.checkpoints_dir / f"{session.checkpoint_id}.json"
        if not checkpoint_file.exists():
            raise ValueError(f"Checkpoint {session.checkpoint_id} not found")

        async with aiofiles.open(checkpoint_file, "r") as f:
            checkpoint_data = json.loads(await f.read())

        conversation_state = checkpoint_data["conversation_state"]

        # Update session
        session.state = SessionState.ACTIVE
        session.updated_at = datetime.now(timezone.utc)
        if interface:
            session.interface = interface  # Allow interface switching

        await self._save_session(session)
        self.task_manager.update_task_status(session.task_id, "running")

        return session, conversation_state

    async def complete_session(
        self, session_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Mark a session as completed.

        Args:
            session_id: Session ID to complete
            metadata: Optional completion metadata
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        session.state = SessionState.COMPLETED
        session.updated_at = datetime.now(timezone.utc)
        if metadata:
            session.metadata.update(metadata)

        await self._save_session(session)
        self.task_manager.update_task_status(session.task_id, "completed")

    async def fail_session(
        self, session_id: str, error: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Mark a session as failed.

        Args:
            session_id: Session ID to fail
            error: Error message
            metadata: Optional failure metadata
        """
        session = await self.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        session.state = SessionState.FAILED
        session.updated_at = datetime.now(timezone.utc)
        session.metadata["error"] = error
        if metadata:
            session.metadata.update(metadata)

        await self._save_session(session)
        self.task_manager.update_task_status(session.task_id, "failed")

    async def list_sessions(
        self,
        state: Optional[SessionState] = None,
        agent_name: Optional[str] = None,
        interface: Optional[str] = None,
        limit: int = 100,
    ) -> List[AgentSession]:
        """List sessions with optional filters.

        Args:
            state: Filter by state
            agent_name: Filter by agent name
            interface: Filter by interface
            limit: Maximum number of sessions to return

        Returns:
            List of matching sessions
        """
        sessions = []

        # Read all session files
        for session_file in self.sessions_dir.glob("*.json"):
            async with aiofiles.open(session_file, "r") as f:
                data = json.loads(await f.read())
                session = AgentSession.from_dict(data)

                # Apply filters
                if state and session.state != state:
                    continue
                if agent_name and session.agent_name != agent_name:
                    continue
                if interface and session.interface != interface:
                    continue

                sessions.append(session)

        # Sort by updated_at descending
        sessions.sort(key=lambda s: s.updated_at, reverse=True)

        return sessions[:limit]

    async def get_session_by_task(self, task_id: str) -> Optional[AgentSession]:
        """Get session associated with a task ID.

        Args:
            task_id: Task ID to look up

        Returns:
            AgentSession if found, None otherwise
        """
        # This could be optimized with an index
        sessions = await self.list_sessions()
        for session in sessions:
            if session.task_id == task_id:
                return session
        return None

    async def _save_session(self, session: AgentSession) -> None:
        """Save session to storage.

        Args:
            session: Session to save
        """
        session_file = self.sessions_dir / f"{session.session_id}.json"
        async with aiofiles.open(session_file, "w") as f:
            await f.write(json.dumps(session.to_dict(), indent=2))

    async def cleanup_old_sessions(self, days: int = 30) -> int:
        """Clean up old completed/failed sessions.

        Args:
            days: Sessions older than this many days will be cleaned

        Returns:
            Number of sessions cleaned up
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        cleaned = 0

        for session_file in self.sessions_dir.glob("*.json"):
            async with aiofiles.open(session_file, "r") as f:
                data = json.loads(await f.read())
                session = AgentSession.from_dict(data)

            if (
                session.state in (SessionState.COMPLETED, SessionState.FAILED)
                and session.updated_at < cutoff
            ):
                # Remove session file
                session_file.unlink()

                # Remove checkpoint if exists
                if session.checkpoint_id:
                    checkpoint_file = (
                        self.checkpoints_dir / f"{session.checkpoint_id}.json"
                    )
                    if checkpoint_file.exists():
                        checkpoint_file.unlink()

                cleaned += 1

        return cleaned
