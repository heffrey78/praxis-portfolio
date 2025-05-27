"""Service for managing and listing available chat models (LLMs + agents) for chat completions."""

import asyncio
from typing import List, Dict, Optional
from datetime import datetime
import time

from src.logger import get_logger
from src.models.chat import Model
from src.core.dependency_container import DependencyContainer
from src.services.model_service import ModelService

logger = get_logger()


class ChatModelService:
    """Service for managing available chat models (LLMs + agents) for chat completions."""
    
    def __init__(self):
        self.container = DependencyContainer()
        self.model_service = ModelService()
        self._cache: Optional[List[Model]] = None
        self._cache_time: Optional[float] = None
        self._cache_duration = 300  # Cache for 5 minutes
    
    async def get_all_chat_models(self) -> List[Model]:
        """Get all available chat models (LLMs + agents) for chat completions.
        
        Returns:
            List of Model objects from all LLM providers and agents
        """
        # Check cache
        if (self._cache is not None and 
            self._cache_time is not None and 
            time.time() - self._cache_time < self._cache_duration):
            return self._cache
        
        models = []
        timestamp = int(datetime.now().timestamp())
        
        # Get LLM models from ModelService
        try:
            llm_models = await self.model_service.get_all_models()
            models.extend(llm_models)
        except Exception as e:
            logger.error(f"Failed to get LLM models: {e}")
        
        # Add agent models
        try:
            agent_service = self.container.get_agent_info_service()
            for agent_info in agent_service.get_all_agents():
                models.append(Model(
                    id=f"agent:{agent_info.id}",
                    object="model",
                    created=timestamp,
                    owned_by=f"praxis-agent-{agent_info.id}"
                ))
        except Exception as e:
            logger.warning(f"Failed to load agent models: {e}")
        
        # Sort models by provider and then by ID
        models.sort(key=lambda m: (m.owned_by, m.id))
        
        # Update cache
        self._cache = models
        self._cache_time = time.time()
        
        logger.info(f"Found {len(models)} total chat models (LLMs + agents)")
        return models
    
    async def get_chat_model_by_id(self, model_id: str) -> Optional[Model]:
        """Get a specific chat model by ID.
        
        Args:
            model_id: The model ID to look up
            
        Returns:
            Model object if found, None otherwise
        """
        models = await self.get_all_chat_models()
        return next((model for model in models if model.id == model_id), None)
    
    async def get_chat_models_by_provider(self, provider: str) -> List[Model]:
        """Get all chat models from a specific provider.
        
        Args:
            provider: Provider name (openai, anthropic, ollama, agent)
            
        Returns:
            List of models from the specified provider
        """
        models = await self.get_all_chat_models()
        return [model for model in models if model.id.startswith(f"{provider}:")]
    
    def clear_cache(self):
        """Clear the chat model cache to force a refresh on next request."""
        self._cache = None
        self._cache_time = None
        # Also clear the underlying model service cache
        self.model_service.clear_cache() 