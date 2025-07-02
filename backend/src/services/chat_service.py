"""Simplified chat service using only agent service."""

import os
import time
import uuid
from pathlib import Path
from typing import AsyncGenerator, List, Optional, Union

from src.core.artifact_manager import ArtifactManager
from src.logger import get_logger
from src.models.chat import (
    ChatCompletionChoice,
    ChatCompletionChunk,
    ChatCompletionChunkChoice,
    ChatCompletionChunkDelta,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatCompletionUsage,
    Message,
    Model,
)
from src.services.agent_service import AgentService
from src.utils.input_validation import validate_input

logger = get_logger()

# Get the artifacts directory path from the environment or use a default
ARTIFACTS_DIR = os.getenv(
    "PRAXIS_ARTIFACTS_DIR",
    str(Path(__file__).resolve().parent.parent.parent / "artifacts"),
)
logger.info(f"Using artifacts directory: {ARTIFACTS_DIR}")

artifact_manager = ArtifactManager(base_dir=ARTIFACTS_DIR)

# Cache for agent service instances (by agent_id)
_agent_services: dict[str, AgentService] = {}


def get_or_create_agent_service(agent_id: str) -> AgentService:
    """Get or create an agent service instance for the given agent ID."""
    if agent_id not in _agent_services:
        logger.info(f"Creating new AgentService instance for agent: {agent_id}")
        try:
            _agent_services[agent_id] = AgentService(agent_name=agent_id)
        except Exception as e:
            logger.error(f"Failed to create AgentService for {agent_id}: {e}")
            # Try default agent as fallback
            if agent_id != "default":
                logger.info("Falling back to default agent")
                return get_or_create_agent_service("default")
            raise ValueError(
                f"Agent '{agent_id}' not found or could not be initialized"
            ) from e
    return _agent_services[agent_id]


async def get_models() -> List[Model]:
    """Get list of available models including discovered agents."""
    models = [
        Model(id="agent", object="model", created=1677610602, owned_by="praxis"),
        Model(
            id="agent:default", object="model", created=1677610602, owned_by="praxis"
        ),
    ]

    # Add discovered agents as models
    try:
        from src.core.dependency_container import DependencyContainer

        container = DependencyContainer()
        agent_service = container.get_agent_info_service()

        for agent_info in agent_service.get_all_agents():
            models.append(
                Model(
                    id=f"agent:{agent_info.id}",
                    object="model",
                    created=1677610602,
                    owned_by=f"praxis-agent-{agent_info.id}",
                )
            )
    except Exception as e:
        logger.warning(f"Failed to load agent models: {e}")

    return models


async def get_model_by_id(model_id: str) -> Optional[Model]:
    models = await get_models()
    return next((model for model in models if model.id == model_id), None)


def create_chat_completion_chunk(
    model: str,
    content: Optional[str] = None,
    role: Optional[str] = None,
    finish_reason: Optional[str] = None,
) -> ChatCompletionChunk:
    return ChatCompletionChunk(
        id=str(uuid.uuid4()),
        object="chat.completion.chunk",
        created=int(time.time()),
        model=model,
        system_fingerprint=None,
        choices=[
            ChatCompletionChunkChoice(
                index=0,
                delta=ChatCompletionChunkDelta(role=role, content=content)
                if content is not None or role is not None
                else ChatCompletionChunkDelta(role=None, content=None),
                finish_reason=finish_reason,
                logprobs=None,
            )
        ],
    )


def extract_session_id_from_messages(messages: List[Message]) -> Optional[str]:
    """Extract session/task ID from messages if present."""
    for message in messages:
        if message.role == "system" and message.content:
            content = message.content
            # Look for task ID pattern
            if "Task ID:" in content:
                try:
                    task_id = content.split("Task ID:")[1].strip().split()[0]
                    logger.debug(f"Extracted task ID from system message: {task_id}")
                    return task_id
                except IndexError:
                    pass
            # Look for session ID pattern
            if "session_id:" in content.lower():
                try:
                    session_id = (
                        content.lower().split("session_id:")[1].strip().split()[0]
                    )
                    logger.debug(
                        f"Extracted session ID from system message: {session_id}"
                    )
                    return session_id
                except IndexError:
                    pass
    return None


async def generate_chat_completion(
    request: ChatCompletionRequest,
) -> Union[ChatCompletionResponse, AsyncGenerator[ChatCompletionChunk, None]]:
    """Generate chat completion using agent service."""
    messages = request.messages.copy()
    logger.debug(f"Received {len(messages)} messages in the conversation history")

    # Determine agent ID
    agent_id = "default"  # Default agent

    if request.agent_id:
        # Explicit agent_id provided
        agent_id = request.agent_id
        logger.info(f"Using explicit agent_id: {agent_id}")
    elif request.model.startswith("agent:"):
        # Agent specified via model name (e.g., "agent:hello-world")
        agent_id = request.model.split(":", 1)[1]
        logger.info(f"Using agent from model name: {agent_id}")
    elif request.model == "agent":
        # Generic "agent" model - use default
        agent_id = "default"
        logger.info("Using default agent")

    # Get or create agent service
    try:
        agent_service = get_or_create_agent_service(agent_id)
    except ValueError as e:
        # Return error response
        error_content = f"Error: {str(e)}"
        if request.stream:

            async def stream_error() -> AsyncGenerator[ChatCompletionChunk, None]:
                yield create_chat_completion_chunk(
                    request.model, content=error_content, role="assistant"
                )
                yield create_chat_completion_chunk(request.model, finish_reason="stop")

            return stream_error()

        return ChatCompletionResponse(
            id=str(uuid.uuid4()),
            object="chat.completion",
            created=int(time.time()),
            model=request.model,
            system_fingerprint=None,
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=Message(
                        role="assistant", content=error_content, refusal=None
                    ),
                    finish_reason="stop",
                    logprobs=None,
                )
            ],
            usage=ChatCompletionUsage(
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                prompt_tokens_details={"cached_tokens": 0},
                completion_tokens_details={"reasoning_tokens": 0},
            ),
        )

    # Generate or extract session_id
    session_id = request.session_id
    if not session_id:
        session_id = extract_session_id_from_messages(messages)
    if not session_id:
        session_id = request.task_id or f"session_{uuid.uuid4().hex[:8]}"

    logger.info(f"Routing to agent {agent_id} with session {session_id}")

    # Extract user message
    user_message = ""
    if messages:
        # Get the last user message
        for msg in reversed(messages):
            if msg.role == "user":
                user_message = msg.content
                break

    if not user_message:
        user_message = "Hello"

    # Add context from artifacts if task_id is provided
    if request.task_id:
        try:
            artifacts_info = artifact_manager.list_artifacts(request.task_id)
            if artifacts_info:
                # Add artifacts context as a system message
                artifacts_context = "Available artifacts from pipeline:\n"
                for artifact in artifacts_info:
                    # ArtifactCommand uses filename, not name
                    artifact_name = artifact.filename
                    # Use metadata for description if available
                    artifact_desc = (
                        artifact.metadata.get("description", "No description")
                        if artifact.metadata
                        else "No description"
                    )
                    artifacts_context += f"- {artifact_name}: {artifact_desc}\n"

                # Prepend to user message
                user_message = f"{artifacts_context}\n\nUser query: {user_message}"
                logger.debug(f"Added {len(artifacts_info)} artifacts to context")
        except Exception as e:
            logger.warning(f"Failed to load artifacts for task {request.task_id}: {e}")

    # Validate input if guardrails are enabled
    # Note: guardrails_enabled is not part of the standard ChatCompletionRequest model
    # Check if it exists as an extra attribute
    if getattr(request, "guardrails_enabled", False):
        is_valid, reason = validate_input(user_message)
        if not is_valid:
            content = (
                "I'm sorry, due to system guardrails, I can't process that request. "
                "Please rephrase or ask something else."
            )

            if request.stream:

                async def stream_guardrail_response() -> (
                    AsyncGenerator[ChatCompletionChunk, None]
                ):
                    yield create_chat_completion_chunk(
                        request.model, content=content, role="assistant"
                    )
                    yield create_chat_completion_chunk(
                        request.model, finish_reason="stop"
                    )

                return stream_guardrail_response()

            return ChatCompletionResponse(
                id=str(uuid.uuid4()),
                object="chat.completion",
                created=int(time.time()),
                model=request.model,
                system_fingerprint=None,
                choices=[
                    ChatCompletionChoice(
                        index=0,
                        message=Message(
                            role="assistant", content=content, refusal=None
                        ),
                        finish_reason="stop",
                        logprobs=None,
                    )
                ],
                usage=ChatCompletionUsage(
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    prompt_tokens_details={"cached_tokens": 0},
                    completion_tokens_details={"reasoning_tokens": 0},
                ),
            )

    # Get response from agent service
    try:
        agent_response = await agent_service.run_conversation(
            session_id=session_id,
            user_message=user_message,
            stream=request.stream or False,
        )

        if request.stream:
            # For streaming, convert agent response format
            async def stream_agent_response() -> (
                AsyncGenerator[ChatCompletionChunk, None]
            ):
                if hasattr(agent_response, "__aiter__"):
                    # If it's already an async iterator
                    async for chunk in agent_response:
                        if hasattr(chunk, "content") and chunk.content:
                            yield create_chat_completion_chunk(
                                request.model,
                                content=chunk.content,
                                role="assistant",
                            )
                        elif isinstance(chunk, str):
                            yield create_chat_completion_chunk(
                                request.model,
                                content=chunk,
                                role="assistant",
                            )
                else:
                    # If it's a simple response, stream it as one chunk
                    content = (
                        str(agent_response)
                        if agent_response
                        else "I apologize, but I didn't receive a response."
                    )
                    yield create_chat_completion_chunk(
                        request.model, content=content, role="assistant"
                    )

                # Final chunk to indicate completion
                yield create_chat_completion_chunk(request.model, finish_reason="stop")

            return stream_agent_response()

        # Non-streaming response
        content = (
            str(agent_response)
            if agent_response
            else "I apologize, but I didn't receive a response."
        )

        return ChatCompletionResponse(
            id=str(uuid.uuid4()),
            object="chat.completion",
            created=int(time.time()),
            model=request.model,
            system_fingerprint=None,
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=Message(
                        role="assistant",
                        content=content,
                        refusal=None,
                    ),
                    finish_reason="stop",
                    logprobs=None,
                )
            ],
            usage=ChatCompletionUsage(
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                prompt_tokens_details={"cached_tokens": 0},
                completion_tokens_details={"reasoning_tokens": 0},
            ),
        )

    except Exception as e:
        logger.error(f"Error in agent conversation: {e}", exc_info=True)
        error_content = f"Error processing request: {str(e)}"

        if request.stream:

            async def stream_error() -> AsyncGenerator[ChatCompletionChunk, None]:
                yield create_chat_completion_chunk(
                    request.model, content=error_content, role="assistant"
                )
                yield create_chat_completion_chunk(request.model, finish_reason="stop")

            return stream_error()

        return ChatCompletionResponse(
            id=str(uuid.uuid4()),
            object="chat.completion",
            created=int(time.time()),
            model=request.model,
            system_fingerprint=None,
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=Message(
                        role="assistant", content=error_content, refusal=None
                    ),
                    finish_reason="stop",
                    logprobs=None,
                )
            ],
            usage=ChatCompletionUsage(
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                prompt_tokens_details={"cached_tokens": 0},
                completion_tokens_details={"reasoning_tokens": 0},
            ),
        )
