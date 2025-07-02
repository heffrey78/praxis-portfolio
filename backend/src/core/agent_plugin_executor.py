"""Agent plugin executor with unified session management."""

import logging
from typing import Any, AsyncIterator, Dict, List, Optional

from src.core.agent_session import AgentSession, AgentSessionManager, SessionState
from src.core.context import PipelineContext
from src.core.errors import PluginSuspendedException
from src.services.agent_service import AgentService

logger = logging.getLogger(__name__)


class AgentEvent:
    """Event emitted during agent execution."""

    def __init__(self, type: str, data: Dict[str, Any]) -> None:
        self.type = type
        self.data = data


class AgentPluginExecutor:
    """Handles agent plugin execution with session management."""

    def __init__(
        self,
        session_manager: AgentSessionManager,
        agent_service: AgentService,
    ) -> None:
        """Initialize the executor.

        Args:
            session_manager: Session manager instance
            agent_service: Agent service instance
        """
        self.session_manager = session_manager
        self.agent_service = agent_service

    async def execute_interactive(
        self,
        agent_name: str,
        interface: str,
        session_id: Optional[str] = None,
        initial_message: Optional[str] = None,
        stream: bool = True,
    ) -> AsyncIterator[AgentEvent]:
        """Execute agent in interactive mode with proper session tracking.

        Args:
            agent_name: Name of agent to execute (ignored if resuming)
            interface: Interface making the request
            session_id: Optional session ID to resume
            initial_message: Initial message for new sessions
            stream: Whether to stream responses

        Yields:
            AgentEvent objects with execution updates
        """
        # Create or resume session
        if session_id:
            session, state = await self.session_manager.resume_session(
                session_id, interface
            )
            state.get("history", [])
            agent_name = session.agent_name
            logger.info(f"Resumed session {session_id} for agent {agent_name}")
        else:
            session = await self.session_manager.create_session(
                agent_name, interface, initial_message
            )
            logger.info(f"Created session {session.session_id} for agent {agent_name}")

        yield AgentEvent(
            "session_started",
            {
                "session_id": session.session_id,
                "task_id": session.task_id,
                "agent_name": agent_name,
                "resumed": session_id is not None,
            },
        )

        # Configure agent with session context
        await self.agent_service._ensure_initialized()
        agent = self.agent_service.get_agent(agent_name)

        if not agent:
            available_agents = await self.agent_service.list_agents()
            error_msg = f"Agent '{agent_name}' not found. Available: {available_agents}"
            await self.session_manager.fail_session(session.session_id, error_msg)
            yield AgentEvent("error", {"message": error_msg})
            return

        # Update session to active
        await self.session_manager.update_session_state(
            session.session_id, SessionState.ACTIVE
        )

        try:
            # Start conversation
            if initial_message and not session_id:
                # Send initial message for new sessions
                response = await self.agent_service.run_conversation(
                    session_id=session.session_id,
                    user_message=initial_message,
                    stream=stream,
                )

                if isinstance(response, str):
                    yield AgentEvent(
                        "message",
                        {
                            "role": "assistant",
                            "content": response,
                            "partial": False,
                        },
                    )
                else:
                    # Handle streaming response if needed
                    async for chunk in response:
                        yield AgentEvent(
                            "message",
                            {
                                "role": "assistant",
                                "content": chunk,
                                "partial": True,
                            },
                        )

            # Continue with interactive conversation
            while True:
                # Get user input
                yield AgentEvent("waiting_for_input", {})

                # In actual implementation, this would wait for input
                # For now, we'll complete the session
                break

            # Complete session
            await self.session_manager.complete_session(session.session_id)
            yield AgentEvent(
                "completed",
                {
                    "session_id": session.session_id,
                    "task_id": session.task_id,
                },
            )

        except Exception as e:
            logger.error(f"Error in session {session.session_id}: {str(e)}")
            await self.session_manager.fail_session(session.session_id, str(e))
            yield AgentEvent("error", {"message": str(e)})

    async def execute_single_turn(
        self,
        agent_name: str,
        message: str,
        context: PipelineContext,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a single turn conversation.

        Args:
            agent_name: Name of agent to use
            message: Message to send
            context: Pipeline context
            session_id: Optional session to use

        Returns:
            Dict with conversation results
        """
        # Create session for tracking
        if not session_id:
            session = await self.session_manager.create_session(
                agent_name,
                interface="plugin",
                initial_message=message,
                task_id=context.task_id,
            )
            session_id = session.session_id
        else:
            retrieved_session = await self.session_manager.get_session(session_id)
            if not retrieved_session:
                raise ValueError(f"Session {session_id} not found")
            session = retrieved_session

        # Update to active
        await self.session_manager.update_session_state(session_id, SessionState.ACTIVE)

        try:
            # Get agent
            logger.info("Ensuring agent service is initialized")
            await self.agent_service._ensure_initialized()

            # Verify the agent exists
            logger.info(f"Verifying agent: {agent_name}")
            available_agents = await self.agent_service.list_agents()
            if agent_name not in available_agents:
                logger.error(
                    f"Agent '{agent_name}' not found. Available agents: {available_agents}"
                )
                raise ValueError(
                    f"Agent '{agent_name}' not found. Available: {available_agents}"
                )

            logger.info(f"Agent {agent_name} found, running conversation")

            # Run the conversation using agent service
            logger.info(f"Running conversation with message: {message}")
            response = await self.agent_service.run_conversation(
                session_id=session_id, user_message=message, stream=False
            )

            logger.info(f"Conversation completed, response type: {type(response)}")

            # Extract response text
            response_text = ""
            if isinstance(response, str):
                response_text = response
            elif hasattr(response, "content"):
                response_text = response.content
            elif isinstance(response, dict) and "content" in response:
                response_text = response["content"]
            else:
                response_text = str(response)

            logger.info(f"Response text length: {len(response_text)}")

            # Build transcript
            transcript = f"USER: {message}\n\nASSISTANT: {response_text}"

            # Complete session
            await self.session_manager.complete_session(
                session_id,
                metadata={
                    "turn_count": 1,
                    "final_response": response_text,
                },
            )

            return {
                "session_id": session_id,
                "response": response_text,
                "transcript": transcript,
                "summary": f"Single-turn conversation with {agent_name}",
            }

        except Exception as e:
            await self.session_manager.fail_session(session_id, str(e))
            raise

    async def create_session_for_pipeline(
        self,
        agent_name: str,
        task_id: str,
        initial_message: Optional[str] = None,
    ) -> AgentSession:
        """Create a session for pipeline execution.

        Args:
            agent_name: Agent to use
            task_id: Task ID from pipeline
            initial_message: Optional initial message

        Returns:
            Created session
        """
        return await self.session_manager.create_session(
            agent_name=agent_name,
            interface="pipeline",
            initial_message=initial_message,
            task_id=task_id,
        )

    async def resume_pipeline_session(
        self, session_id: str, context: PipelineContext
    ) -> Dict[str, Any]:
        """Resume a pipeline session after suspension.

        Args:
            session_id: Session to resume
            context: Pipeline context

        Returns:
            Dict with conversation results
        """
        session, state = await self.session_manager.resume_session(session_id)

        # Check if we have collected data
        collected_data = context.get("_collected_data", {})
        if collected_data:
            # Session was resumed with data, complete it
            await self.session_manager.complete_session(
                session_id,
                metadata={
                    "completed_by": "resume_pipeline",
                    "collected_data": collected_data,
                },
            )

            return {
                "session_id": session_id,
                "transcript": state.get("transcript", ""),
                "summary": f"Conversation with {session.agent_name} (resumed)",
                "collected_data": collected_data,
            }
        # Continue conversation - this would need actual implementation
        raise PluginSuspendedException(
            "Agent conversation needs to continue",
            suspend_info={"session_id": session_id},
        )

    def _format_transcript(self, messages: List[Dict[str, Any]]) -> str:
        """Format messages into a readable transcript.

        Args:
            messages: List of message dictionaries

        Returns:
            Formatted transcript string
        """
        transcript = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            transcript.append(f"{role.upper()}: {content}")
        return "\n\n".join(transcript)
