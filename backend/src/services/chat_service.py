import json
import os
import time
import uuid
from pathlib import Path
from typing import AsyncGenerator, Iterator, List, Optional, Union

from agno.run.response import RunResponse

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
from src.services.assistant_service import AssistantService
from src.services.vector_store_manager import VectorStoreManager
from src.utils.input_validation import validate_input

logger = get_logger()

# Get the artifacts directory path from the environment or use a default
ARTIFACTS_DIR = os.getenv(
    "PRAXIS_ARTIFACTS_DIR",
    str(Path(__file__).resolve().parent.parent.parent / "artifacts"),
)
logger.info(f"Using artifacts directory: {ARTIFACTS_DIR}")

# Use singleton instances to maintain state across requests
assistant_service = AssistantService()
artifact_manager = ArtifactManager(base_dir=ARTIFACTS_DIR)
vector_store_manager = VectorStoreManager(artifact_manager)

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
            raise ValueError(
                f"Agent '{agent_id}' not found or could not be initialized"
            ) from e
    return _agent_services[agent_id]


async def get_models() -> List[Model]:
    """Get list of available models including discovered agents."""
    models = [
        Model(id="agent", object="model", created=1677610602, owned_by="praxis"),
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
                delta=ChatCompletionChunkDelta(content=content, role=role),
                finish_reason=finish_reason,
                logprobs=None,
            )
        ],
    )


def extract_session_id(messages: List[Message]) -> Optional[str]:
    """
    Extract session ID from the conversation messages

    We'll look for it in:
    1. System message that might contain "ID: xxxx"
    2. A message content that contains a UUID pattern
    """
    # First, check if there's a system message with ID
    if messages and messages[0].role == "system":
        content = messages[0].content
        if "ID:" in content:
            try:
                # Extract session ID from the system message
                session_id = content.split("ID:")[1].strip().split()[0]
                logger.debug(f"Extracted session ID from system message: {session_id}")
                return session_id
            except (IndexError, AttributeError):
                pass

    # Next, try to find a folder path or ID in any message
    for msg in messages:
        content = msg.content
        if "folderPath" in content or "ID:" in content:
            try:
                if "folderPath" in content:
                    # Try to extract from something like folderPath: '38193f74-4dad-46b2-85db-f30b454b3754'
                    parts = content.split("folderPath:")
                    if len(parts) > 1:
                        folder_path = parts[1].split("'")[1]
                        logger.debug(
                            f"Extracted session ID from folder path: {folder_path}"
                        )
                        return folder_path
            except (IndexError, AttributeError):
                pass

    return None


async def generate_chat_completion(
    request: ChatCompletionRequest,
) -> Union[ChatCompletionResponse, AsyncGenerator[ChatCompletionChunk, None]]:
    messages = request.messages.copy()  # Make a copy to avoid modifying the original
    logger.debug(f"Received {len(messages)} messages in the conversation history")

    # Check if this is an agent request
    is_agent_request = False
    agent_id = None

    # Determine if this is an agent request and which agent to use
    if request.agent_id:
        # Explicit agent_id provided
        agent_id = request.agent_id
        is_agent_request = True
        logger.info(f"Using explicit agent_id: {agent_id}")
    elif request.model.startswith("agent:"):
        # Agent specified via model name (e.g., "agent:hello-world")
        agent_id = request.model.split(":", 1)[1]
        is_agent_request = True
        logger.info(f"Using agent from model name: {agent_id}")
    elif request.model == "agent" and not request.task_id:
        # Generic "agent" model without task_id - use default agent
        agent_id = "hello-world"  # Default agent
        is_agent_request = True
        logger.info(f"Using default agent: {agent_id}")

    # Route to agent service if this is an agent request
    if is_agent_request and agent_id:
        try:
            agent_service = get_or_create_agent_service(agent_id)

            # Generate or use provided session_id
            session_id = request.session_id or f"session_{uuid.uuid4().hex[:8]}"

            # Convert messages to the last user message for agent conversation
            user_message = ""
            if messages:
                # Get the last user message
                for msg in reversed(messages):
                    if msg.role == "user":
                        user_message = msg.content
                        break

            if not user_message:
                user_message = "Hello"

            logger.info(f"Routing to agent {agent_id} with session {session_id}")

            # Get response from agent service
            agent_response = await agent_service.run_conversation(
                session_id=session_id,
                user_message=user_message,
                stream=request.stream or False,
            )

            if request.stream:
                # For streaming, we need to convert agent response format
                async def stream_agent_response():
                    if hasattr(agent_response, "__aiter__"):
                        # If it's already an async iterator
                        async for chunk in agent_response:
                            if hasattr(chunk, "content") and chunk.content:
                                yield create_chat_completion_chunk(
                                    request.model,
                                    content=chunk.content,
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
                    yield create_chat_completion_chunk(
                        request.model, finish_reason="stop"
                    )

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

        except ValueError as e:
            # Agent not found or initialization error
            error_content = f"Error: {str(e)}"
            if request.stream:

                async def stream_error():
                    yield create_chat_completion_chunk(
                        request.model, content=error_content, role="assistant"
                    )
                    yield create_chat_completion_chunk(
                        request.model, finish_reason="stop"
                    )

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
        except Exception as e:
            logger.error(f"Error in agent conversation: {e}")
            error_content = (
                "I apologize, but there was an error processing your request."
            )

            if request.stream:

                async def stream_error():
                    yield create_chat_completion_chunk(
                        request.model, content=error_content, role="assistant"
                    )
                    yield create_chat_completion_chunk(
                        request.model, finish_reason="stop"
                    )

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

    # Continue with original logic for non-agent requests
    # Try to extract a session ID from the messages
    session_id = extract_session_id(messages)

    # Get the task_id from the request
    task_id = request.task_id

    # Log the session/task being used
    if task_id:
        logger.info(f"Using task_id for knowledge retrieval: {task_id}")

        # Add context about the artifacts if we have a task_id
        try:
            # Get artifact directory
            artifacts_dir = ARTIFACTS_DIR
            task_dir = Path(artifacts_dir) / task_id
            json_dir = task_dir / "json"
            text_dir = task_dir / "text"
            logger.info(f"Looking for context in task directory: {task_dir}")
            logger.info(f"JSON directory: {json_dir}, exists: {json_dir.exists()}")

            # Look for transcript.json, overview.json, etc.
            transcript_path = text_dir / "transcript.txt"
            overview_path = json_dir / "overview.json"
            chapters_path = json_dir / "chapters.json"
            content_metadata_path = (
                task_dir / "metadata.json"
            )  # Path for content metadata

            context_added = False  # Flag if any large context was processed
            title_context_added = False  # Flag specifically for title
            context_text = (
                ""  # For large context (transcript, etc.) - will NOT be injected
            )
            title_text = ""  # For title only

            # List available files for debugging
            if task_dir.exists():
                logger.info(
                    f"Files in task directory: {[f.name for f in task_dir.iterdir() if f.is_file()]}"
                )
            if json_dir.exists():
                logger.info(
                    f"Files in json directory: {[f.name for f in json_dir.iterdir() if f.is_file()]}"
                )

            # Add content title context
            if content_metadata_path.exists():
                try:
                    with Path(content_metadata_path).open("r") as f:
                        content_meta = json.load(f)
                    if isinstance(content_meta, dict) and content_meta.get("title"):
                        title_text = content_meta["title"]
                        logger.info(f'Added content title context: "{title_text}"')
                        title_context_added = True
                except Exception as e:
                    logger.warning(f"Failed to add content metadata context: {e}")

            # --- Process other context BUT DO NOT INJECT ---
            # Add transcript context
            if transcript_path.exists():
                try:
                    with Path(transcript_path).open("r") as f:
                        transcript_text = f.read()
                    context_text += f"Transcript: {transcript_text[:1500]}...\n\n"  # Build but don't use
                    context_added = True
                    # logger.info(f"Found transcript context ({len(transcript_text)} chars)")
                except Exception as e:
                    logger.warning(f"Failed to process transcript context: {e}")

            # Add overview context
            if overview_path.exists():
                try:
                    with Path(overview_path).open("r") as f:
                        overview_data = json.load(f)
                    if isinstance(overview_data, dict) and "overview" in overview_data:
                        context_text += f"Overview: {overview_data['overview']}\n\n"  # Build but don't use
                        context_added = True
                        # logger.info(f"Found overview context ({len(overview_data.get('content', 'N/A'))} chars)")
                except Exception as e:
                    logger.warning(f"Failed to process overview context: {e}")

            # Add chapters context
            if chapters_path.exists():
                try:
                    with Path(chapters_path).open("r") as f:
                        chapters_data = json.load(f)
                    if isinstance(chapters_data, list) and chapters_data:
                        chapter_text = "Chapters:\n"
                        for i, chapter in enumerate(chapters_data):
                            if isinstance(chapter, dict) and "title" in chapter:
                                chapter_text += f"{i+1}. {chapter['title']}\n"
                        context_text += f"{chapter_text}\n\n"  # Build but don't use
                        context_added = True
                        # logger.info(f"Found chapters context ({len(chapter_text)} chars)")
                except Exception as e:
                    logger.warning(f"Failed to process chapters context: {e}")

            # --- INJECT ONLY THE TITLE CONTEXT ---
            if title_context_added:
                title_msg = Message(
                    role="system",
                    content=f'The title of the content being discussed is: "{title_text}"',
                    refusal=None,
                )
                # Add near the beginning, after any potential initial system message
                if not messages or messages[0].role != "system":
                    messages.insert(0, title_msg)
                else:
                    messages.insert(1, title_msg)
                logger.info("Injected content title system message into the prompt.")

            # Log if other context was found but not used
            if context_added:
                logger.info(
                    "Other context (Transcript/Chapters/Overview) was found in artifacts, but WILL NOT be directly injected. Agent will use knowledge search for details."
                )

        except Exception as e:
            logger.warning(f"Failed to process context from artifacts: {e}")

    if session_id:
        logger.debug(f"Using session ID: {session_id}")

    # Load vector store if task_id is provided
    vector_store = None
    if task_id:
        try:
            vector_store = await vector_store_manager.get_vector_store(task_id)
            if vector_store:
                logger.info(f"Successfully loaded vector store for task {task_id}")
            else:
                logger.warning(f"No vector store found for task {task_id}")
        except Exception as e:
            logger.error(f"Error loading vector store for task {task_id}: {e}")

    # Apply input guardrails
    is_valid, reason = validate_input(messages[-1].content)
    logger.info(f"Input validation: {is_valid}, reason: {reason}")

    if request.stream:

        async def stream_response():
            if not is_valid:
                content = (
                    "I'm sorry, due to system guardrails, I can't process that request. Please rephrase or ask something else related to medical office tasks."
                    if reason == "jailbreak"
                    else "I'm sorry, we've detected language that's not appropriate for this service. Please rephrase or ask something else related to medical office tasks."
                )
                yield create_chat_completion_chunk(
                    request.model, content=content, role="assistant"
                )
            else:
                # Get streaming response from assistant with vector store if available
                response = assistant_service.run_conversation(
                    messages,
                    stream=True,
                    session_id=session_id,
                    vector_store=vector_store,
                )
                if isinstance(response, Iterator):
                    for chunk in response:
                        if isinstance(chunk, RunResponse) and chunk.content:
                            yield create_chat_completion_chunk(
                                request.model, content=chunk.content, role="assistant"
                            )

            # Final chunk to indicate completion
            yield create_chat_completion_chunk(request.model, finish_reason="stop")

        return stream_response()
    if not is_valid:
        content = (
            "I'm sorry, due to system guardrails, I can't process that request. Please rephrase or ask something else appropriate for this service."
            if reason == "jailbreak"
            else "I'm sorry, we've detected language that's not appropriate for this service. Please rephrase or ask something else appropriate for this service."
        )
    else:
        # Get non-streaming response from assistant with vector store if available
        response = assistant_service.run_conversation(
            messages, stream=False, session_id=session_id, vector_store=vector_store
        )
        content = ""
        if isinstance(response, RunResponse):
            if response.content:
                content = str(response.content)
            elif response.messages and len(response.messages) > 0:
                content = str(response.messages[-1].content)
        else:
            content = "Error: Unexpected response type from assistant"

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


async def chat_completion(
    request: ChatCompletionRequest,
) -> Union[ChatCompletionResponse, AsyncGenerator[ChatCompletionChunk, None]]:
    return await generate_chat_completion(request)
