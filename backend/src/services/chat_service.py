import time
import uuid
from src.logger import get_logger
from typing import List, Optional, AsyncGenerator, Union, Iterator
from src.models.chat import (
    Model,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Message,
    ChatCompletionChunk,
    ChatCompletionChunkChoice,
    ChatCompletionChunkDelta,
    ChatCompletionUsage,
    ChatCompletionChoice,
)
from src.services.assistant_service import AssistantService
from src.utils.input_validation import validate_input
from agno.run.response import RunResponse

logger = get_logger()

# Use a singleton instance to maintain the same agent across requests
assistant_service = AssistantService()


async def get_models() -> List[Model]:
    return [
        Model(id="agent", object="model", created=1677610602, owned_by="praxis"),
    ]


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
        choices=[
            ChatCompletionChunkChoice(
                index=0,
                delta=ChatCompletionChunkDelta(content=content, role=role),
                finish_reason=finish_reason,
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
            except:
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
                        logger.debug(f"Extracted session ID from folder path: {folder_path}")
                        return folder_path
            except:
                pass
    
    return None


async def generate_chat_completion(
    request: ChatCompletionRequest,
) -> Union[ChatCompletionResponse, AsyncGenerator[ChatCompletionChunk, None]]:
    messages = request.messages
    logger.debug(f"Received {len(messages)} messages in the conversation history")
    
    # Try to extract a session ID from the messages
    session_id = extract_session_id(messages)
    
    # Log the session being used
    if session_id:
        logger.debug(f"Using session ID: {session_id}")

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
                # Get streaming response from assistant
                response = assistant_service.run_conversation(
                    messages, 
                    stream=True,
                    session_id=session_id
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
    else:
        if not is_valid:
            content = (
                "I'm sorry, due to system guardrails, I can't process that request. Please rephrase or ask something else appropriate for this service."
                if reason == "jailbreak"
                else "I'm sorry, we've detected language that's not appropriate for this service. Please rephrase or ask something else appropriate for this service."
            )
        else:
            # Get non-streaming response from assistant
            response = assistant_service.run_conversation(
                messages, 
                stream=False,
                session_id=session_id
            )
            content = ""
            if isinstance(response, RunResponse):
                if response.content:
                    content = response.content
                elif response.messages and len(response.messages) > 0:
                    content = response.messages[-1].content
            else:
                content = "Error: Unexpected response type from assistant"

        return ChatCompletionResponse(
            id=str(uuid.uuid4()),
            object="chat.completion",
            created=int(time.time()),
            model=request.model,
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=Message(
                        role="assistant",
                        content=content,
                    ),
                    finish_reason="stop",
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
