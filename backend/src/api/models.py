from fastapi import APIRouter, Depends, HTTPException

from src.auth import get_api_key
from src.config import settings
from src.logger import get_logger
from src.models.chat import Model, ModelList
from src.services.model_service import ModelService

router = APIRouter()
logger = get_logger()

# Create a singleton instance of ModelService
model_service = ModelService()


@router.get("/v1/models", dependencies=[Depends(get_api_key)], response_model=ModelList)
async def list_models() -> ModelList:
    """
    Retrieve a list of all available language models.

    This endpoint returns information about all language models that are available for use with the API,
    including models from OpenAI, Anthropic, Ollama (if available), and Praxis agents.

    Returns:
        ModelList: A list of Model objects containing information about each available model.

    Raises:
        HTTPException: If there's an error retrieving the list of models.

    Security:
        Requires a valid API key to be provided in the Authorization header.
    """
    try:
        logger.info("Models list requested")
        logger.debug(f"Current environment: {settings.ENVIRONMENT}")
        logger.debug(f"Allowed hosts: {settings.ALLOWED_HOSTS}")
        models = await model_service.get_all_models()
        logger.debug(f"Retrieved {len(models)} models")
        return ModelList(object="list", data=models)
    except Exception as e:
        logger.error(f"Error listing models: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error") from e


@router.get(
    "/v1/models/{model_id}", dependencies=[Depends(get_api_key)], response_model=Model
)
async def get_model(model_id: str) -> Model:
    """
    Retrieve details of a specific language model.

    Args:
        model_id (str): The ID of the model to retrieve.

    Returns:
        Model: Detailed information about the requested model.

    Raises:
        HTTPException: If the model is not found or there's an error retrieving the model details.
    """
    try:
        logger.info(f"Model details requested for {model_id}")
        model = await model_service.get_model_by_id(model_id)
        if model is None:
            raise HTTPException(status_code=404, detail="Model not found")
        return model
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving model {model_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error") from e
