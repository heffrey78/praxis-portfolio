from fastapi import APIRouter, Depends, HTTPException

from src.auth import get_api_key
from src.config import settings
from src.logger import get_logger
from src.models.chat import Model, ModelList
from src.services.chat_model_service import ChatModelService

router = APIRouter()
logger = get_logger()

# Create a singleton instance of ChatModelService
chat_model_service = ChatModelService()


@router.get(
    "/v1/chat/models", dependencies=[Depends(get_api_key)], response_model=ModelList
)
async def list_chat_models() -> ModelList:
    """
    Retrieve a list of all available chat models (LLMs + agents).

    This endpoint returns information about all models that can be used for chat completions,
    including models from OpenAI, Anthropic, Ollama (if available), and Praxis agents.

    Returns:
        ModelList: A list of Model objects containing information about each available chat model.

    Raises:
        HTTPException: If there's an error retrieving the list of chat models.

    Security:
        Requires a valid API key to be provided in the Authorization header.
    """
    try:
        logger.info("Chat models list requested")
        logger.debug(f"Current environment: {settings.ENVIRONMENT}")
        logger.debug(f"Allowed hosts: {settings.ALLOWED_HOSTS}")
        models = await chat_model_service.get_all_chat_models()
        logger.debug(f"Retrieved {len(models)} chat models")
        return ModelList(object="list", data=models)
    except Exception as e:
        logger.error(f"Error listing chat models: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get(
    "/v1/chat/models/{model_id}",
    dependencies=[Depends(get_api_key)],
    response_model=Model,
)
async def get_chat_model(model_id: str) -> Model:
    """
    Retrieve details of a specific chat model.

    Args:
        model_id (str): The ID of the chat model to retrieve.

    Returns:
        Model: Detailed information about the requested chat model.

    Raises:
        HTTPException: If the model is not found or there's an error retrieving the model details.
    """
    try:
        logger.info(f"Chat model details requested for {model_id}")
        model = await chat_model_service.get_chat_model_by_id(model_id)
        if model is None:
            raise HTTPException(status_code=404, detail="Chat model not found")
        return model
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving chat model {model_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error") from e
