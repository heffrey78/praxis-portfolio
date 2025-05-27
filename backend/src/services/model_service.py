"""Service for managing and listing available LLM models from all providers."""

import asyncio
import re
from typing import List, Dict, Optional
from datetime import datetime
import time

from src.logger import get_logger
from src.models.chat import Model
from src.core.dependency_container import DependencyContainer
from src.core.providers.openai import OpenAIChatProvider
from src.core.providers.ollama import OllamaChatProvider
from src.core.providers.anthropic import AnthropicChatProvider

logger = get_logger()


class ModelService:
    """Service for managing available LLM models across all providers (excluding agents)."""
    
    def __init__(self):
        self.container = DependencyContainer()
        self._cache: Optional[List[Model]] = None
        self._cache_time: Optional[float] = None
        self._cache_duration = 300  # Cache for 5 minutes
    
    def _should_exclude_model(self, model_id: str) -> bool:
        """Check if a model should be excluded based on filtering criteria.
        
        Args:
            model_id: The model ID to check
            
        Returns:
            True if the model should be excluded, False otherwise
        """
        model_lower = model_id.lower()
        
        # Exclude preview models
        if "preview" in model_lower:
            return True
        
        # Exclude instruct models
        if "instruct" in model_lower:
            return True
        
        # Exclude models with "mirantis" in them
        if "mirantis" in model_lower:
            return True
        
        # Exclude models with checkpoint steps
        if "ckpt-step" in model_lower:
            return True
        
        # Exclude fine-tuned models (contain "ft:")
        if "ft:" in model_lower:
            return True
        
        # Exclude TTS models
        if "tts" in model_lower:
            return True
        
        # Exclude transcribe models
        if "transcribe" in model_lower:
            return True
        
        # Exclude image models
        if "image" in model_lower:
            return True
        
        # Exclude models with date strings at the end (YYYY-MM-DD format)
        # Pattern matches dates like 2024-05-13, 2024-08-06, etc.
        date_pattern = r'-\d{4}-\d{2}-\d{2}$'
        if re.search(date_pattern, model_id):
            return True
        
        # Exclude models with version numbers/codes at the end
        # This will filter out models like:
        # - gpt-4-0613 (version code)
        # - gpt-3.5-turbo-1106 (version code)
        # - gpt-3.5-turbo-0125 (version code)
        # - gpt-3.5-turbo-16k (variant)
        # - gpt-4-turbo (variant, but we'll keep this as it's a main model)
        
        # Pattern for version codes (4 digits at the end)
        version_code_pattern = r'-\d{4}$'
        if re.search(version_code_pattern, model_id):
            return True
        
        # Pattern for specific variants we want to exclude
        variant_patterns = [
            r'-16k$',           # 16k variants
            r'-latest$',        # latest variants (except chatgpt-4o-latest which is canonical)
            r'-audio-preview',  # audio preview variants
            r'-realtime-preview', # realtime preview variants
            r'-search-preview', # search preview variants
        ]
        
        for pattern in variant_patterns:
            if re.search(pattern, model_id):
                # Exception: keep chatgpt-4o-latest as it's the canonical latest model
                if "chatgpt-4o-latest" in model_id:
                    continue
                return True
        
        return False
    
    async def get_all_models(self) -> List[Model]:
        """Get all available LLM models from all providers (excluding agents).
        
        Returns:
            List of Model objects from all available LLM providers
        """
        # Check cache
        if (self._cache is not None and 
            self._cache_time is not None and 
            time.time() - self._cache_time < self._cache_duration):
            return self._cache
        
        models = []
        timestamp = int(datetime.now().timestamp())
        
        # Get service registry
        try:
            service_registry = self.container.get_service_registry()
        except Exception as e:
            logger.error(f"Failed to get service registry: {e}")
            service_registry = None
        
        # Try to get models from each provider
        tasks = []
        provider_info = []
        
        # OpenAI models
        try:
            if service_registry:
                openai_provider = service_registry.get_chat_provider("openai")
            else:
                # Fallback: create provider directly
                openai_provider = OpenAIChatProvider()
            
            if hasattr(openai_provider, 'get_available_models'):
                tasks.append(openai_provider.get_available_models())
                provider_info.append(("openai", "OpenAI"))
        except Exception as e:
            logger.debug(f"OpenAI provider not available: {e}")
        
        # Anthropic models
        try:
            if service_registry:
                anthropic_provider = service_registry.get_chat_provider("anthropic")
            else:
                # Fallback: create provider directly
                anthropic_provider = AnthropicChatProvider()
            
            if hasattr(anthropic_provider, 'get_available_models'):
                tasks.append(anthropic_provider.get_available_models())
                provider_info.append(("anthropic", "Anthropic"))
        except Exception as e:
            logger.debug(f"Anthropic provider not available: {e}")
        
        # Ollama models
        try:
            if service_registry:
                ollama_provider = service_registry.get_chat_provider("ollama")
            else:
                # Fallback: create provider directly
                ollama_provider = OllamaChatProvider()
            
            if hasattr(ollama_provider, 'get_available_models'):
                tasks.append(ollama_provider.get_available_models())
                provider_info.append(("ollama", "Ollama"))
        except Exception as e:
            logger.debug(f"Ollama provider not available: {e}")
        
        # Gather results from all providers
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, result in enumerate(results):
                provider_id, provider_name = provider_info[i]
                
                if isinstance(result, Exception):
                    logger.debug(f"Failed to get models from {provider_name}: {result}")
                    continue
                
                if isinstance(result, list):
                    for model_id in result:
                        # Apply filtering logic
                        if not self._should_exclude_model(model_id):
                            models.append(Model(
                                id=f"{provider_id}:{model_id}",
                                object="model",
                                created=timestamp,
                                owned_by=provider_name
                            ))
                        else:
                            logger.debug(f"Filtered out model: {provider_id}:{model_id}")
        
        # NOTE: Agents are no longer included in the models list
        # They are available via the dedicated /v1/agents endpoint
        # and the new /v1/chat/models endpoint for chat completion discovery
        
        # Sort models by provider and then by ID
        models.sort(key=lambda m: (m.owned_by, m.id))
        
        # Update cache
        self._cache = models
        self._cache_time = time.time()
        
        logger.info(f"Found {len(models)} LLM models across all providers (after filtering)")
        return models
    
    async def get_model_by_id(self, model_id: str) -> Optional[Model]:
        """Get a specific LLM model by ID.
        
        Args:
            model_id: The model ID to look up
            
        Returns:
            Model object if found, None otherwise
        """
        models = await self.get_all_models()
        return next((model for model in models if model.id == model_id), None)
    
    async def get_models_by_provider(self, provider: str) -> List[Model]:
        """Get all LLM models from a specific provider.
        
        Args:
            provider: Provider name (openai, anthropic, ollama)
            
        Returns:
            List of models from the specified provider
        """
        models = await self.get_all_models()
        return [model for model in models if model.id.startswith(f"{provider}:")]
    
    def clear_cache(self):
        """Clear the model cache to force a refresh on next request."""
        self._cache = None
        self._cache_time = None 