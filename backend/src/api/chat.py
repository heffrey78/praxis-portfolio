from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse, JSONResponse
from src.logger import get_logger
from pydantic import ValidationError
from src.models.chat import ChatCompletionRequest, ChatCompletionResponse, ChatCompletionChunk
from src.services.chat_service import generate_chat_completion, vector_store_manager
from src.auth import get_api_key
from typing import AsyncGenerator
import json
from src.config import settings
import os
from pathlib import Path

router = APIRouter()
logger = get_logger()


@router.post("/v1/chat/completions", dependencies=[Depends(get_api_key)])
async def create_chat_completion(
    request: ChatCompletionRequest, api_key: str = Depends(get_api_key)
):
    """
    Generate a chat completion based on the provided messages and model.

    This endpoint takes a chat completion request containing a model ID and a list of messages,
    and returns a generated response from the specified language model. It supports both streaming
    and non-streaming responses.

    Args:
        request (ChatCompletionRequest): The request containing the model and messages for chat completion.

    Returns:
        Union[ChatCompletionResponse, StreamingResponse]: The generated chat completion response,
        either as a full response or a streaming response.

    Raises:
        HTTPException: If there's an error generating the chat completion or if the requested model
        is not available.

    Security:
        Requires a valid API key to be provided in the Authorization header.
        Any API key is accepted in development or test environment.

    Example:
        Request body:
        {
            "model": "agent",
            "messages": [
                {"role": "user", "content": "Hello, how are you?"}
            ],
            "stream": false
        }
    """
    # logger.debug(f"Received chat completion request: {request}")
    # logger.debug(f"Current environment: {settings.ENVIRONMENT}")
    # logger.debug(f"API Key: {api_key}")
    # logger.debug(f"Allowed hosts: {settings.ALLOWED_HOSTS}")
    try:
        # logger.info("Chat completion requested")

        response = await generate_chat_completion(request)

        if request.stream:
            if isinstance(response, AsyncGenerator):
                async def stream_generator():
                    try:
                        async for chunk in response:
                            if isinstance(chunk, ChatCompletionChunk):
                                yield f"data: {json.dumps(chunk.model_dump())}\n\n"
                        yield "data: [DONE]\n\n"
                    except Exception as e:
                        logger.error(f"Error in stream generation: {str(e)}")
                        raise HTTPException(status_code=500, detail="Stream generation error")

                return StreamingResponse(stream_generator(), media_type="text/event-stream")
            else:
                raise HTTPException(status_code=500, detail="Invalid streaming response type")
        else:
            if isinstance(response, ChatCompletionResponse):
                return JSONResponse(
                    content=json.loads(json.dumps(response.model_dump(), indent=2)),
                    media_type="application/json",
                )
            else:
                raise HTTPException(status_code=500, detail="Invalid response type")
    except ValidationError as ve:
        logger.error(f"Validation error: {str(ve)}")
        raise HTTPException(status_code=422, detail=str(ve))
    except Exception as e:
        logger.error(f"Error in chat completion: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/v1/chat/completions/{task_id}", dependencies=[Depends(get_api_key)])
async def create_chat_completion_with_task(
    task_id: str,
    request: ChatCompletionRequest, 
    api_key: str = Depends(get_api_key)
):
    """
    Generate a chat completion with knowledge from a specific task's vector store.

    This endpoint takes a chat completion request and a task ID, and returns a generated
    response that incorporates knowledge from the vector store associated with the task.

    Args:
        task_id (str): The ID of the task containing a vector store.
        request (ChatCompletionRequest): The request containing the model and messages.

    Returns:
        Union[ChatCompletionResponse, StreamingResponse]: The generated chat completion response,
        either as a full response or a streaming response.

    Security:
        Requires a valid API key to be provided in the Authorization header.
    """
    # Set the task_id in the request object
    if not request.task_id:
        request.task_id = task_id
    
    # Process with the same logic as the standard endpoint
    return await create_chat_completion(request, api_key)


@router.get("/v1/chat/test_vector_store/{task_id}", dependencies=[Depends(get_api_key)])
async def test_vector_store(
    task_id: str,
    api_key: str = Depends(get_api_key)
):
    """
    Test endpoint to verify vector store loading for a specific task ID.
    
    Args:
        task_id (str): The ID of the task containing a vector store.
        
    Returns:
        Dict with information about the vector store status.
    """
    from src.services.chat_service import vector_store_manager
    
    try:
        # Get information about the artifacts directory
        artifacts_dir = os.getenv("PRAXIS_ARTIFACTS_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../artifacts"))
        task_dir = Path(artifacts_dir) / task_id
        
        # Get information about DB files
        milvus_files = []
        if task_dir.exists():
            milvus_files = list(Path(task_dir).glob("milvus_*.db"))
            milvus_files = [str(f) for f in milvus_files if "mock" not in f.name]
        
        # Attempt to load the vector store
        vector_store = await vector_store_manager.get_vector_store(task_id)
        
        if vector_store:
            # Return information about the loaded vector store
            return {
                "status": "success",
                "task_id": task_id,
                "vector_store_found": True,
                "vector_store_type": str(type(vector_store).__name__),
                "collection_info": getattr(vector_store, "collection", "unknown"),
                "uri_info": getattr(vector_store, "uri", "unknown"),
                "task_dir": str(task_dir),
                "task_dir_exists": task_dir.exists(),
                "milvus_files": milvus_files
            }
        else:
            # Vector store not found
            return {
                "status": "error",
                "task_id": task_id,
                "vector_store_found": False,
                "message": "Vector store not found or could not be loaded",
                "task_dir": str(task_dir),
                "task_dir_exists": task_dir.exists(),
                "milvus_files": milvus_files
            }
    except Exception as e:
        # Error loading vector store
        import traceback
        return {
            "status": "error",
            "task_id": task_id,
            "message": f"Error loading vector store: {str(e)}",
            "traceback": traceback.format_exc()
        }
