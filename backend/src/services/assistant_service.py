"""Assistant service for handling conversations with the agent."""

import logging
from typing import List, Optional, Dict, Any, Union, Iterator
from pathlib import Path
from agno.agent.agent import Agent
from agno.run.response import RunResponse
from agno.models.message import Message as AgnoMessage
from agno.models.openai.chat import OpenAIChat
from src.models.chat import Message
import uuid
from src.logger import get_logger

logger = logging.getLogger(__name__)

system_message = """
You are a helpful assistant.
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
        vector_store: Optional[Any] = None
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
            from agno.agent.agent import Agent
            from agno.run.response import RunResponse
            from agno.models.message import Message as AgnoMessage
            
            # Convert messages to agno format
            agno_messages = []
            for msg in messages:
                if hasattr(msg, 'role') and hasattr(msg, 'content'):
                    agno_messages.append(AgnoMessage(role=msg.role, content=msg.content))
            
            # Get the user's query from the last message
            user_query = ""
            if messages and len(messages) > 0:
                user_query = messages[-1].content
                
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
                    return self._create_error_response(f"Error generating response: {e}")
                
        except ImportError as e:
            logger.error(f"Required packages not available: {e}")
            return self._create_error_response(f"Agent framework not available: {e}")
        except Exception as e:
            logger.error(f"Error in assistant service: {e}")
            return self._create_error_response(f"Error generating response: {e}")
            
    def _get_or_create_agent(self, session_id: Optional[str], vector_store: Optional[Any] = None) -> Any:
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
        needs_new_agent = (
            cache_key not in self._agents or
            (vector_store is not None and self._agents[cache_key].get("has_vector_store", False) != bool(vector_store))
        )
        
        if needs_new_agent:
            # Create agent configuration - only use args that are supported
            agent_kwargs = {
                "model": OpenAIChat(id="gpt-4o-mini"),
                "markdown": False,
                "debug_mode": True,
                "telemetry": False,
                "system_message": system_message,
                "add_datetime_to_instructions": True,
                # tools are handled separately in Agno 1.2.10+
            }
            
            # Add knowledge base if vector store is provided
            if vector_store:
                logger.info(f"Creating agent with vector store for session: {cache_key}")
                try:
                    # For Milvus, we can directly use the vector store as a knowledge base
                    agent_kwargs["knowledge_base"] = vector_store
                    logger.info("Successfully added vector store as knowledge base")
                except Exception as e:
                    logger.error(f"Error setting knowledge base: {str(e)}")
                    logger.info("Creating agent without knowledge base due to error")
                
            # Create the agent
            try:
                agent = Agent(**agent_kwargs)
                
                # Activate tools separately if supported
                if hasattr(agent, 'activate_tools'):
                    try:
                        agent.activate_tools()
                        logger.info("Activated tools for agent")
                    except Exception as tool_e:
                        logger.warning(f"Failed to activate tools: {tool_e}")
                        
            except Exception as e:
                logger.error(f"Error creating agent with kwargs {agent_kwargs}: {e}")
                # Create agent with absolute minimum args
                agent = Agent(
                    model=OpenAIChat(id="gpt-4o-mini"),
                    system_message=system_message
                )
                logger.info("Created fallback agent with minimal args")
            
            # Cache the agent
            self._agents[cache_key] = {
                "agent": agent,
                "has_vector_store": bool(vector_store)
            }
            
            return agent
        else:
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
            return RunResponse(content=f"I'm sorry, I encountered an error: {error_message}")
        except ImportError:
            # If agno is not available, return a simple dict
            return {"content": f"I'm sorry, I encountered an error: {error_message}"}
            
    def clear_sessions(self) -> None:
        """Clear all stored sessions."""
        self._agents.clear()
        logger.info("Cleared all assistant sessions")
