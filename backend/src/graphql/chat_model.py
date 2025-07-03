"""GraphQL resolvers for chat model-related queries."""

from dataclasses import dataclass
from typing import List, Optional

import strawberry
from strawberry.types import Info  # noqa: TC002

from src.logger import get_logger
from src.models.chat import Model
from src.services.chat_model_service import ChatModelService

logger = get_logger()

# Create a singleton instance of ChatModelService
chat_model_service = ChatModelService()


@dataclass
@strawberry.type
class ChatModelType:
    """GraphQL type for chat models (LLMs + agents)."""

    id: str
    object: str
    created: int
    owned_by: str

    @classmethod
    def from_model(cls, model: Model) -> "ChatModelType":
        """Convert a Model object to GraphQL type."""
        return cls(
            id=model.id,
            object=model.object,
            created=model.created,
            owned_by=model.owned_by,
        )


@strawberry.type
class ChatModelQuery:
    """Chat model-related queries."""

    @strawberry.field
    async def chat_models(
        self, info: Info, provider: Optional[str] = None
    ) -> List[ChatModelType]:
        """Get all available chat models (LLMs + agents), optionally filtered by provider.

        Args:
            provider: Optional provider filter (openai, anthropic, ollama, agent)

        Returns:
            List of available chat models
        """
        try:
            if provider:
                models = await chat_model_service.get_chat_models_by_provider(provider)
            else:
                models = await chat_model_service.get_all_chat_models()

            return [ChatModelType.from_model(model) for model in models]
        except Exception as e:
            logger.error(f"Error fetching chat models: {e}")
            raise

    @strawberry.field
    async def chat_model(self, info: Info, id: str) -> Optional[ChatModelType]:
        """Get a specific chat model by ID.

        Args:
            id: The chat model ID

        Returns:
            Chat model details if found
        """
        try:
            model = await chat_model_service.get_chat_model_by_id(id)
            return ChatModelType.from_model(model) if model else None
        except Exception as e:
            logger.error(f"Error fetching chat model {id}: {e}")
            raise
