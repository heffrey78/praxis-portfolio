"""Utility functions for LLM operations."""

import json
from typing import Any, Dict, List, Optional

from src.core.errors import PluginExecutionError

from .types import Message


def prepare_messages(
    messages: List[Dict[str, str]], system_prompt: Optional[str] = None
) -> List[Message]:
    """Prepare messages for chat request.

    Args:
        messages: List of message dictionaries
        system_prompt: Optional system prompt to prepend

    Returns:
        List of Message objects

    Raises:
        PluginExecutionError: If messages are invalid
    """
    prepared_messages: List[Message] = []

    # Add system prompt if provided
    if system_prompt:
        prepared_messages.append(Message(role="system", content=system_prompt))

    # Validate and convert user messages
    for msg in messages:
        if not isinstance(msg, dict):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise PluginExecutionError(
                f"Invalid message format: expected dict, got {type(msg).__name__}"
            )

        role = msg.get("role")
        content = msg.get("content")

        if not role or not content:
            raise PluginExecutionError(
                "Each message must have 'role' and 'content' fields"
            )

        if role not in ["system", "user", "assistant"]:
            raise PluginExecutionError(
                f"Invalid role '{role}'. Must be 'system', 'user', or 'assistant'"
            )

        prepared_messages.append(
            Message(role=role, content=content, name=msg.get("name"))
        )

    if not prepared_messages:
        raise PluginExecutionError("No messages provided for chat")

    return prepared_messages


def format_messages_for_api(messages: List[Message]) -> List[Dict[str, Any]]:
    """Format messages for API call.

    Args:
        messages: List of Message objects

    Returns:
        List of message dictionaries for API
    """
    formatted = []
    for msg in messages:
        msg_dict: Dict[str, Any] = {"role": msg.role, "content": msg.content}
        if msg.name:
            msg_dict["name"] = msg.name
        formatted.append(msg_dict)
    return formatted


def parse_json_response(response: str, expected_keys: List[str]) -> Dict[str, Any]:
    """Parse JSON response from LLM.

    Args:
        response: Raw response string
        expected_keys: Keys that should be in the response

    Returns:
        Parsed JSON dictionary

    Raises:
        PluginExecutionError: If parsing fails or keys missing
    """
    try:
        # Try to extract JSON from markdown code blocks
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            if end > start:
                response = response[start:end].strip()

        parsed = json.loads(response)

        # Validate expected keys
        missing_keys = set(expected_keys) - set(parsed.keys())
        if missing_keys:
            raise PluginExecutionError(
                f"Missing required keys in response: {missing_keys}"
            )

        return parsed

    except json.JSONDecodeError as e:
        raise PluginExecutionError(f"Failed to parse JSON response: {e}") from e


def create_dialogue_response_prompt(
    agent_question: str, dialogue_context: List[str], persona: Optional[str] = None
) -> str:
    """Create a prompt for generating dialogue responses.

    Args:
        agent_question: The question from the agent
        dialogue_context: Previous responses for context
        persona: Optional persona description

    Returns:
        Formatted prompt for LLM
    """
    prompt_parts = []

    if persona:
        prompt_parts.append(f"You are responding as: {persona}")

    prompt_parts.append(
        "Generate a natural, contextually appropriate response to the following question."
    )

    if dialogue_context:
        prompt_parts.append(
            f"\nPrevious responses for context: {', '.join(dialogue_context[-3:])}"
        )

    prompt_parts.append(f"\nQuestion: {agent_question}")
    prompt_parts.append("\nProvide only the direct response, no explanations.")

    return "\n".join(prompt_parts)
