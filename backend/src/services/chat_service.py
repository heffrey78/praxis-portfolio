import time
import uuid
import os
import json
import traceback
from pathlib import Path
from src.logger import get_logger
from typing import List, Optional, AsyncGenerator, Union, Iterator, Any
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
from src.services.vector_store_manager import VectorStoreManager
from src.utils.input_validation import validate_input
from src.core.artifact_manager import ArtifactManager
from src.config import settings
from agno.run.response import RunResponse

logger = get_logger()

# Get the artifacts directory path from the environment or use a default
ARTIFACTS_DIR = os.getenv("PRAXIS_ARTIFACTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..", "artifacts"))
logger.info(f"Using artifacts directory: {ARTIFACTS_DIR}")

# Use singleton instances to maintain state across requests
assistant_service = AssistantService()
artifact_manager = ArtifactManager(base_dir=ARTIFACTS_DIR)
vector_store_manager = VectorStoreManager(artifact_manager)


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
    messages = request.messages.copy()  # Make a copy to avoid modifying the original
    logger.debug(f"Received {len(messages)} messages in the conversation history")
    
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
            
            context_added = False
            context_text = ""
            
            # List available files for debugging
            if task_dir.exists():
                logger.info(f"Files in task directory: {[f.name for f in task_dir.iterdir() if f.is_file()]}")
            if json_dir.exists():
                logger.info(f"Files in json directory: {[f.name for f in json_dir.iterdir() if f.is_file()]}")
            
            # Add transcript context
            if transcript_path.exists():
                try:
                    with open(transcript_path, 'r') as f:
                        transcript_text = f.read()
                    
                    # Add transcript text to context
                    context_text += f"Transcript: {transcript_text[:1500]}...\n\n"
                    context_added = True
                    logger.info(f"Added transcript context ({len(transcript_text)} chars)")
                except Exception as e:
                    logger.warning(f"Failed to add transcript context: {e}")
            
            # Add overview context
            if overview_path.exists():
                try:
                    with open(overview_path, 'r') as f:
                        overview_data = json.load(f)
                    
                    logger.info(f"Found overview data: {type(overview_data)}")
                    
                    if isinstance(overview_data, dict) and "content" in overview_data:
                        # Add overview text to context
                        context_text += f"Overview: {overview_data['overview']}\n\n"
                        context_added = True
                        logger.info(f"Added overview context ({len(overview_data['content'])} chars)")
                except Exception as e:
                    logger.warning(f"Failed to add overview context: {e}")
            
            # Add chapters context
            if chapters_path.exists():
                try:
                    with open(chapters_path, 'r') as f:
                        chapters_data = json.load(f)
                    
                    if isinstance(chapters_data, list) and chapters_data:
                        chapter_text = "Chapters:\n"
                        for i, chapter in enumerate(chapters_data):
                            if isinstance(chapter, dict) and "title" in chapter:
                                chapter_text += f"{i+1}. {chapter['title']}\n"
                        
                        context_text += f"{chapter_text}\n\n"
                        context_added = True
                        logger.info(f"Added chapters context ({len(chapter_text)} chars)")
                except Exception as e:
                    logger.warning(f"Failed to add chapters context: {e}")
            
            # If we found context, add it as a system message
            # --- REMOVE THIS BLOCK START ---
            # if context_added:
            #     context_msg = Message(
            #         role="system",
            #         content=f"Context for this conversation:\n\n{context_text}\n\nPlease use this information to answer the user's questions about the video content."
            #     )
            #     
            #     # Add at the beginning if there's no system message, otherwise after the first one
            #     if not messages or messages[0].role != "system":
            #         messages.insert(0, context_msg)
            #     else:
            #         messages.insert(1, context_msg)
            #     
            #     logger.info(f"Added context to messages: {len(context_text)} chars")
            # --- REMOVE THIS BLOCK END ---
            # Instead of adding context here, we rely on the Agent's knowledge retrieval
            if context_added:
                 logger.info("Context (Transcript/Chapters/Overview) was found in artifacts, but WILL NOT be directly injected into the prompt. Agent will use knowledge search instead.")
                    
        except Exception as e:
            logger.warning(f"Failed to process context from artifacts: {e}") # Keep warning if processing fails
            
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
                    vector_store=vector_store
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
            # Get non-streaming response from assistant with vector store if available
            response = assistant_service.run_conversation(
                messages, 
                stream=False,
                session_id=session_id,
                vector_store=vector_store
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
