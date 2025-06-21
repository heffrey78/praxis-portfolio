"""Slack agent integration using OpenAI agents framework."""

import logging
from typing import Tuple

from src.services.agent_service import AgentService

logger = logging.getLogger(__name__)


async def run_agent_for_slack(
    prompt: str,
    mcp_url: str,
    mcp_transport: str = "sse",
) -> Tuple[str, str]:
    """
    Run agent for Slack integration.

    Args:
        prompt: User prompt
        mcp_url: MCP server URL
        mcp_transport: MCP transport type

    Returns:
        Tuple of (response, error_message)
    """
    agent_service = None
    try:
        # Create agent service for default agent
        agent_service = AgentService(agent_name="default")

        # Initialize the agent service
        await agent_service._ensure_initialized()

        # Run conversation
        response = await agent_service.run_conversation(
            session_id=f"slack_{hash(prompt)}", user_message=prompt, stream=False
        )

        # Convert response to string
        response_text = str(response) if response else "I couldn't generate a response."

        return response_text, ""

    except Exception as e:
        logger.error(f"Error running agent for Slack: {e}", exc_info=True)
        return "", f"Error: {str(e)}"
    finally:
        # Cleanup if needed
        if agent_service:
            try:
                await agent_service.cleanup()
            except Exception as e:
                logger.error(f"Error during cleanup: {e}")
