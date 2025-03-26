from typing import Iterator, List, Literal, Dict, Optional
from agno.agent.agent import Agent
from agno.run.response import RunResponse
from agno.models.message import Message as AgnoMessage
from agno.models.openai.chat import OpenAIChat
from src.models.chat import Message
import uuid
from src.logger import get_logger

logger = get_logger()

system_message = """
You are a helpful assistant.
"""


class AssistantService:
    def __init__(self):
        # Store agent sessions by session ID
        self.sessions: Dict[str, Agent] = {}
        self.default_agent = Agent(
            model=OpenAIChat(id="gpt-4o-mini"),
            markdown=False,
            debug_mode=True,
            telemetry=False,
            tools=[],
            system_message=system_message,
            add_datetime_to_instructions=True,
        )

    def _get_or_create_agent(self, session_id: Optional[str] = None) -> Agent:
        """Get an existing agent session or create a new one"""
        if not session_id:
            # Return the default agent if no session ID
            return self.default_agent
            
        if session_id not in self.sessions:
            # Create a new agent for this session
            logger.debug(f"Creating new agent session: {session_id}")
            self.sessions[session_id] = Agent(
                model=OpenAIChat(id="gpt-4o-mini"),
                markdown=False,
                debug_mode=True,
                telemetry=False,
                tools=[],
                system_message=system_message,
                add_datetime_to_instructions=True,
            )
        
        return self.sessions[session_id]

    def run_conversation(
        self,
        messages: List[Message] = [],
        stream: Literal[True] | Literal[False] = False,
        session_id: Optional[str] = None,
    ) -> RunResponse | Iterator[RunResponse]:
        """
        Run a conversation using the Agno agent
        
        Args:
            messages: List of messages in the conversation
            stream: Whether to stream the response
            session_id: Optional session ID to maintain conversation state
        """
        # Try to extract session ID from the system message if not provided
        if not session_id and messages and len(messages) > 0 and messages[0].role == "system":
            # Check if there's a session ID in the content
            content = messages[0].content
            if "ID:" in content:
                try:
                    # Extract session ID from the system message
                    session_id_part = content.split("ID:")[1].strip().split()[0]
                    session_id = session_id_part
                    logger.debug(f"Extracted session ID from system message: {session_id}")
                except:
                    logger.debug("Failed to extract session ID from system message")
        
        # Generate a random session ID if none was found
        if not session_id:
            session_id = str(uuid.uuid4())
            logger.debug(f"Generated new session ID: {session_id}")
        
        # Get or create an agent for this session
        agent = self._get_or_create_agent(session_id)

        # convert our messages to agno messages
        agno_messages = [
            AgnoMessage(role=msg.role, content=msg.content) for msg in messages
        ]

        # Log the number of messages being processed
        logger.debug(f"Processing {len(messages)} messages in conversation with session ID: {session_id}")
        
        # Run the conversation
        return agent.run(messages=agno_messages, stream=stream)
