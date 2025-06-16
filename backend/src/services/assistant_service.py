"""Assistant service for handling conversations with the agent."""

import logging
from typing import Any, List, Optional

from agno.agent.agent import Agent
from agno.models.openai.chat import OpenAIChat

logger = logging.getLogger(__name__)

system_message = """
You are a helpful assistant.
When answering questions, especially about specific content:
1. Prioritize using the `search_knowledge_base` tool to find relevant information from the provided knowledge source (e.g., transcripts, summaries).
2. Analyze the information retrieved by the tool.
3. Synthesize the retrieved information with your general knowledge to provide a comprehensive answer.
4. If the retrieved information (like lyrics) strongly implies an answer (like a song title or artist) that isn't explicitly stated, it's okay to state the likely answer based on your knowledge, mentioning that it's derived from the context.
5. If the search tool returns no relevant information and you cannot answer from general knowledge, then state that you don't have the specific information.
"""


class AssistantService:
    """Service for handling conversations with the agent."""

    def __init__(self):
        """Initialize the assistant service."""
        self._agents = {}
        self.default_agent = Agent(
            model=OpenAIChat(id="gpt-4o-mini"),
            markdown=False,
            debug_mode=True,
            telemetry=False,
            tools=[],
            system_message=system_message,
            add_datetime_to_instructions=True,
        )

    def run_conversation(
        self,
        messages: List[Any],
        stream: bool = False,
        session_id: Optional[str] = None,
        vector_store: Optional[Any] = None,
    ) -> Any:
        """Run a conversation with the assistant.

        Args:
            messages: List of conversation messages
            stream: Whether to stream the response
            session_id: Optional session ID for continuing conversations
            vector_store: Optional vector store for knowledge retrieval

        Returns:
            Response from the agent
        """
        try:
            # Import agno only when needed to avoid startup dependency
            from agno.models.message import Message as AgnoMessage
            from agno.run.response import RunResponse

            # Convert messages to agno format
            agno_messages = []
            for msg in messages:
                if hasattr(msg, "role") and hasattr(msg, "content"):
                    agno_messages.append(
                        AgnoMessage(role=msg.role, content=msg.content)
                    )

            # Extract the user's last message – this is often useful for downstream
            # logging or routing, but we do not need to access the attribute without using
            # it (which Ruff flags as B018).
            user_query = messages[-1].content if messages else ""
            if user_query:
                logger.debug(
                    "AssistantService received user query: %s", user_query[:80]
                )

            # Create or get agent with vector store if available
            agent = self._get_or_create_agent(session_id, vector_store)

            # Generate response
            if stream:
                # Use the run method with stream=True
                try:
                    logger.info("Generating streaming response")
                    return agent.run(messages=agno_messages, stream=True)
                except Exception as e:
                    logger.error(f"Error streaming response: {e}")
                    return self._create_error_response(f"Error streaming response: {e}")
            else:
                # Use the run method for complete response
                try:
                    logger.info("Generating complete response")
                    response = agent.run(messages=agno_messages, stream=False)

                    # If response is already RunResponse, return it
                    if hasattr(response, "content") and hasattr(response, "messages"):
                        return response

                    # Otherwise, create a RunResponse
                    return RunResponse(content=str(response))
                except Exception as e:
                    logger.error(f"Error generating response: {e}")
                    return self._create_error_response(
                        f"Error generating response: {e}"
                    )

        except ImportError as e:
            logger.error(f"Required packages not available: {e}")
            return self._create_error_response(f"Agent framework not available: {e}")
        except Exception as e:
            logger.error(f"Error in assistant service: {e}")
            return self._create_error_response(f"Error generating response: {e}")

    def _get_or_create_agent(
        self, session_id: Optional[str], vector_store: Optional[Any] = None
    ) -> Any:
        """Get or create an agent for the session.

        Args:
            session_id: Optional session ID for agent persistence
            vector_store: Optional vector store for knowledge retrieval

        Returns:
            Agent instance
        """
        from agno.agent.agent import Agent

        # Use session_id as cache key if available
        cache_key = session_id if session_id else "default"

        # Create a new agent if needed or if vector store configuration changed
        needs_new_agent = cache_key not in self._agents or (
            vector_store is not None
            and self._agents[cache_key].get("has_vector_store", False)
            != bool(vector_store)
        )

        if needs_new_agent:
            # Base agent configuration
            model = OpenAIChat(id="gpt-4o-mini")
            knowledge_source = None
            agent_instructions = []
            enable_search = False

            # Add knowledge and related settings if vector store is provided
            if vector_store:
                logger.info(
                    f"Creating agent with vector store for session: {cache_key}"
                )
                try:
                    knowledge_source = (
                        vector_store  # This should be the AgentKnowledge object
                    )
                    enable_search = True
                    agent_instructions = [
                        "Always search your knowledge base first before answering any question about the content.",
                        "Use the search_knowledge_base tool to find relevant information.",
                    ]
                    logger.info(
                        "Agent will use vector store, knowledge search enabled, instructions added."
                    )
                except Exception as e:
                    logger.error(f"Error setting knowledge base: {str(e)}")
                    logger.info("Creating agent without knowledge base due to error")

            # Create the agent with direct parameters
            try:
                agent = Agent(
                    # Core settings
                    model=model,
                    system_message=system_message,
                    # Knowledge settings (conditional)
                    knowledge=knowledge_source,  # Will be None if not provided/failed
                    search_knowledge=enable_search,
                    instructions=agent_instructions
                    if agent_instructions
                    else None,  # Pass instructions or None
                    # Debug and display settings from test script
                    show_tool_calls=True,
                    debug_mode=True,
                    markdown=True,
                    # Other settings from original kwargs
                    telemetry=False,  # Kept from original kwargs
                    add_datetime_to_instructions=True,  # Kept from original kwargs
                    # Explicit IDs if needed, otherwise let Agent generate
                    # agent_id=...,
                    # session_id=...,
                )
                logger.info("Created agent with direct parameters and debug settings")

            except Exception as e:
                logger.error(
                    f"Error creating agent with direct parameters: {e}", exc_info=True
                )
                # Fallback agent with minimal args
                agent = Agent(
                    model=OpenAIChat(id="gpt-4o-mini"),
                    system_message=system_message,
                    debug_mode=True,  # Keep debug on for fallback
                    show_tool_calls=True,
                )
                logger.info("Created fallback agent with minimal args")

            # Cache the agent
            self._agents[cache_key] = {
                "agent": agent,
                "has_vector_store": bool(vector_store),
            }

            return agent
        # Return existing agent
        logger.debug(f"Using existing agent for session: {cache_key}")
        return self._agents[cache_key]["agent"]

    def _create_error_response(self, error_message: str) -> Any:
        """Create an error response.

        Args:
            error_message: Error message to include

        Returns:
            Response object
        """
        try:
            from agno.run.response import RunResponse

            return RunResponse(
                content=f"I'm sorry, I encountered an error: {error_message}"
            )
        except ImportError:
            # If agno is not available, return a simple dict
            return {"content": f"I'm sorry, I encountered an error: {error_message}"}

    def clear_sessions(self) -> None:
        """Clear all stored sessions."""
        self._agents.clear()
        logger.info("Cleared all assistant sessions")
