from fastapi import APIRouter, Depends, HTTPException

from src.auth import get_api_key
from src.logger import get_logger
from src.models.evaluation import EvaluationRequest, EvaluationResponse
from src.services.evaluation_service import EvaluationService

router = APIRouter()
logger = get_logger()


# Dependency Injection for the service
# FastAPI will create a single instance of EvaluationService and reuse it for subsequent requests
# (or create a new one if dependencies change, which they won't here)
async def get_evaluation_service() -> EvaluationService:
    # If service initialization could fail or needs async setup, do it here.
    # For now, simple instantiation works.
    try:
        return EvaluationService()
    except Exception as e:
        logger.critical(f"Failed to instantiate EvaluationService: {e}", exc_info=True)
        # Raise HTTPException to prevent app startup or requests if service is critical
        raise HTTPException(
            status_code=503, detail="Evaluation service is unavailable."
        ) from e


@router.post(
    "/v1/evaluate-answer",
    response_model=EvaluationResponse,
    summary="Evaluate Quiz Answer",
    description="Evaluates a user's free-response answer to a quiz question using an LLM.",
    tags=["Evaluation"],
)
async def evaluate_answer_endpoint(
    request: EvaluationRequest,
    api_key: str = Depends(get_api_key),
    service: EvaluationService = Depends(get_evaluation_service),
) -> EvaluationResponse:
    """Endpoint to evaluate a quiz answer."""
    try:
        logger.info(
            f"Received evaluation request for question: {request.question[:50]}..."
        )
        response = await service.evaluate(request)
        logger.info("Successfully evaluated answer.")
        return response
    except HTTPException as http_exc:
        # Re-raise HTTPExceptions raised by the service (e.g., validation, LLM errors)
        logger.warning(
            f"HTTPException during evaluation: {http_exc.status_code} - {http_exc.detail}"
        )
        raise http_exc
    except Exception as e:
        # Catch any other unexpected errors
        logger.error(f"Unexpected error during answer evaluation: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail="Internal server error during evaluation."
        ) from e
