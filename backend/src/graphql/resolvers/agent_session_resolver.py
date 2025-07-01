"""GraphQL resolvers for agent session management."""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Dict, List, Optional

import strawberry
from strawberry import field
from strawberry.types import Info

from src.core.agent_plugin_executor import AgentPluginExecutor
from src.core.agent_session import AgentSessionManager, SessionState
from src.core.task_manager import TaskManager
from src.services.agent_service import AgentService

logger = logging.getLogger(__name__)


# GraphQL Type definitions would normally be in a separate file
# but including here for completeness
@strawberry.type
@dataclass
class AgentSessionType:
    """GraphQL type for agent sessions."""

    session_id: str
    task_id: str
    agent_name: str
    interface: str
    state: str
    created_at: str
    updated_at: str
    metadata: Dict[str, Any]
    checkpoint_id: Optional[str]

    @field
    async def task(self, info: Info) -> Optional[Any]:
        """Resolve associated task."""
        # Get task manager from context
        task_manager = info.context.get("task_manager")
        if task_manager:
            return await task_manager.get_task(self.task_id)
        return None

    @field
    async def conversation_history(self, info: Info) -> List[Dict[str, Any]]:
        """Resolve conversation history."""
        # This would load from checkpoint or history storage
        return []


class AgentSessionResolver:
    """Resolvers for agent session operations."""

    def __init__(self) -> None:
        """Initialize resolver."""
        self.session_manager: Optional[AgentSessionManager] = None
        self.executor: Optional[AgentPluginExecutor] = None

    def _get_session_manager(self, info: Info) -> AgentSessionManager:
        """Get or create session manager."""
        if not self.session_manager:
            from pathlib import Path

            storage_dir = Path("./artifacts")
            task_manager = info.context.get("task_manager", TaskManager("./artifacts"))
            self.session_manager = AgentSessionManager(storage_dir, task_manager)
        return self.session_manager

    def _get_executor(self, info: Info) -> AgentPluginExecutor:
        """Get or create executor."""
        if not self.executor:
            from pathlib import Path

            session_manager = self._get_session_manager(info)
            agent_service = AgentService(
                agent_name="default",
                agents_base_path=Path("agent_configs"),
                history_storage="memory",
            )
            self.executor = AgentPluginExecutor(session_manager, agent_service)
        return self.executor

    # Query resolvers
    async def agent_session(
        self, info: Info, session_id: str
    ) -> Optional[AgentSessionType]:
        """Get a specific agent session."""
        session_manager = self._get_session_manager(info)
        session = await session_manager.get_session(session_id)

        if not session:
            return None

        return AgentSessionType(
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

    async def agent_sessions(
        self,
        info: Info,
        state: Optional[str] = None,
        agent_name: Optional[str] = None,
        interface: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """List agent sessions with filters."""
        session_manager = self._get_session_manager(info)

        # Parse state
        state_enum = None
        if state:
            try:
                state_enum = SessionState(state)
            except ValueError:
                raise ValueError(
                    f"Invalid state: {state}. Valid states: {[s.value for s in SessionState]}"
                ) from None

        # Get all matching sessions
        all_sessions = await session_manager.list_sessions(
            state=state_enum,
            agent_name=agent_name,
            interface=interface,
            limit=limit + offset,  # Get enough for pagination
        )

        # Apply pagination
        paginated_sessions = all_sessions[offset : offset + limit]

        # Convert to GraphQL types
        session_types = [
            AgentSessionType(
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
            for s in paginated_sessions
        ]

        return {
            "sessions": session_types,
            "total": len(all_sessions),
            "hasMore": len(all_sessions) > offset + limit,
        }

    # Mutation resolvers
    async def create_agent_session(
        self,
        info: Info,
        agent_name: str,
        initial_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentSessionType:
        """Create a new agent session."""
        session_manager = self._get_session_manager(info)

        session = await session_manager.create_session(
            agent_name=agent_name,
            interface="graphql",
            initial_message=initial_message,
            metadata=metadata,
        )

        return AgentSessionType(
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

    async def send_message_to_session(
        self, info: Info, session_id: str, message: str
    ) -> Dict[str, Any]:
        """Send a message to an active session."""
        executor = self._get_executor(info)

        response_content = ""
        turn_id = 0

        try:
            async for event in executor.execute_interactive(
                agent_name="",  # Will be loaded from session
                interface="graphql",
                session_id=session_id,
                initial_message=message,
                stream=False,
            ):
                if event.type == "message" and event.data.get("role") == "assistant":
                    response_content += event.data.get("content", "")
                    turn_id += 1

            return {
                "sessionId": session_id,
                "turnId": turn_id,
                "content": response_content,
                "metadata": {},
            }

        except Exception as e:
            logger.error(f"Error sending message to session {session_id}: {str(e)}")
            raise

    async def suspend_agent_session(
        self, info: Info, session_id: str, reason: str = "user_requested"
    ) -> Dict[str, Any]:
        """Suspend an active session."""
        session_manager = self._get_session_manager(info)

        # Get current session
        session = await session_manager.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        if session.state != SessionState.ACTIVE:
            raise ValueError(
                f"Session is not active (current state: {session.state.value})"
            )

        # Suspend session
        checkpoint_id = await session_manager.suspend_session(
            session_id,
            conversation_state={"graphql_suspend": True},  # Placeholder
            reason=reason,
        )

        return {
            "sessionId": session_id,
            "checkpointId": checkpoint_id,
            "message": "Session suspended successfully",
        }

    async def resume_agent_session(
        self, info: Info, session_id: str
    ) -> AgentSessionType:
        """Resume a suspended session."""
        session_manager = self._get_session_manager(info)

        session, _ = await session_manager.resume_session(
            session_id, interface="graphql"
        )

        return AgentSessionType(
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

    async def complete_agent_session(
        self, info: Info, session_id: str
    ) -> AgentSessionType:
        """Mark a session as completed."""
        session_manager = self._get_session_manager(info)

        await session_manager.complete_session(session_id)

        # Get updated session
        session = await session_manager.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found after completion")

        return AgentSessionType(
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

    # Subscription resolvers
    async def agent_session_events(
        self, info: Info, session_id: str
    ) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to agent session events."""
        executor = self._get_executor(info)

        async for event in executor.execute_interactive(
            agent_name="",  # Will be loaded from session
            interface="graphql",
            session_id=session_id,
            stream=True,
        ):
            yield {
                "type": event.type,
                "sessionId": session_id,
                "data": event.data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }


# Create resolver instance
agent_session_resolver = AgentSessionResolver()
