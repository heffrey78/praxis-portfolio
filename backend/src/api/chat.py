import json
from typing import AsyncGenerator, Union

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import ValidationError

from src.auth import get_api_key
from src.logger import get_logger
from src.models.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
)
from src.services.chat_service import generate_chat_completion

router = APIRouter()
logger = get_logger()


@router.post(
    "/v1/chat/completions", dependencies=[Depends(get_api_key)], response_model=None
)
async def create_chat_completion(
    request: ChatCompletionRequest, api_key: str = Depends(get_api_key)
) -> Union[JSONResponse, StreamingResponse]:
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

                async def stream_generator() -> AsyncGenerator[str, None]:
                    try:
                        async for chunk in response:
                            yield f"data: {json.dumps(chunk.model_dump())}\n\n"
                        yield "data: [DONE]\n\n"
                    except Exception as e:
                        logger.error(f"Error in stream generation: {str(e)}")
                        raise HTTPException(
                            status_code=500, detail="Stream generation error"
                        ) from e

                return StreamingResponse(
                    stream_generator(), media_type="text/event-stream"
                )
            raise HTTPException(
                status_code=500, detail="Invalid streaming response type"
            )
        if isinstance(response, ChatCompletionResponse):
            return JSONResponse(
                content=json.loads(json.dumps(response.model_dump(), indent=2)),
                media_type="application/json",
            )
        raise HTTPException(status_code=500, detail="Invalid response type")
    except ValidationError as ve:
        logger.error(f"Validation error: {str(ve)}")
        raise HTTPException(status_code=422, detail=str(ve)) from ve
    except Exception as e:
        logger.error(f"Error in chat completion: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.post(
    "/v1/chat/completions/{task_id}",
    dependencies=[Depends(get_api_key)],
    response_model=None,
)
async def create_chat_completion_with_task(
    task_id: str, request: ChatCompletionRequest, api_key: str = Depends(get_api_key)
) -> Union[JSONResponse, StreamingResponse]:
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
