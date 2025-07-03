"""GraphQL resolvers for model-related queries."""

from dataclasses import dataclass
from typing import List, Optional

import strawberry
from strawberry.types import Info  # noqa: TC002

from src.logger import get_logger
from src.models.chat import Model
from src.services.model_service import ModelService

logger = get_logger()

# Create a singleton instance of ModelService
model_service = ModelService()


@dataclass
@strawberry.type
class ModelType:
    """GraphQL type for LLM models."""

    id: str
    object: str
    created: int
    owned_by: str

    @classmethod
    def from_model(cls, model: Model) -> "ModelType":
        """Convert a Model object to GraphQL type."""
        return cls(
            id=model.id,
            object=model.object,
            created=model.created,
            owned_by=model.owned_by,
        )


@strawberry.type
class ModelQuery:
    """Model-related queries."""

    @strawberry.field
    async def models(
        self, info: Info, provider: Optional[str] = None
    ) -> List[ModelType]:
        """Get all available models, optionally filtered by provider.

        Args:
            provider: Optional provider filter (openai, anthropic, ollama, agent)

        Returns:
            List of available models
        """
        try:
            if provider:
                models = await model_service.get_models_by_provider(provider)
            else:
                models = await model_service.get_all_models()

            return [ModelType.from_model(model) for model in models]
        except Exception as e:
            logger.error(f"Error fetching models: {e}")
            raise

    @strawberry.field
    async def model(self, info: Info, id: str) -> Optional[ModelType]:
        """Get a specific model by ID.

        Args:
            id: The model ID

        Returns:
            Model details if found
        """
        try:
            model = await model_service.get_model_by_id(id)
            return ModelType.from_model(model) if model else None
        except Exception as e:
            logger.error(f"Error fetching model {id}: {e}")
            raise
