"""OpenAI service provider implementations."""

import os
from typing import Dict, List, Optional
from openai import AsyncOpenAI

from .base import ChatProvider, EmbeddingService


class OpenAIChatProvider(ChatProvider):
    """OpenAI's chat completion provider."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.client = AsyncOpenAI(
            api_key=config.get("api_key") or os.getenv("OPENAI_API_KEY"),
            base_url=config.get("base_url"),
        )
        self._models = config.get("models", [])

    async def chat(self, messages: List[Dict], **params) -> Dict:
        """Chat completion using OpenAI's API.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.
            
        Returns:
            Dict containing the chat completion response
            
        Raises:
            ValueError: If required parameters are missing
        """
        model = params.pop("model", self.config.get("default_model", "gpt-4"))
        
        try:
            response = await self.client.chat.completions.create(
                model=model,
                messages=messages,
                **params
            )
            return {
                "content": response.choices[0].message.content,
                "role": response.choices[0].message.role,
                "model": response.model,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            }
        except Exception as e:
            # Re-raise with more context
            raise ValueError(f"OpenAI chat completion failed: {str(e)}") from e

    @property
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        if self._models:
            return [m["id"] for m in self._models if "chat" in m.get("capabilities", [])]
        return ["gpt-4", "gpt-3.5-turbo"]


class OpenAIEmbeddingService(EmbeddingService):
    """OpenAI's text embedding service."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.client = AsyncOpenAI(
            api_key=config.get("api_key") or os.getenv("OPENAI_API_KEY"),
            base_url=config.get("base_url"),
        )
        self._model = config.get("embedding_model", "text-embedding-3-small")

    async def embed(self, text: str, **params) -> List[float]:
        """Generate embeddings using OpenAI's API.
        
        Args:
            text: Input text to embed
            **params: Additional parameters
            
        Returns:
            List of embedding values
            
        Raises:
            ValueError: If the embedding request fails
        """
        try:
            response = await self.client.embeddings.create(
                model=self._model,
                input=text,
                **params
            )
            return response.data[0].embedding
        except Exception as e:
            raise ValueError(f"OpenAI embedding failed: {str(e)}") from e

    @property
    def dimensions(self) -> int:
        """Dimensionality of the embeddings."""
        # Map of model to dimensions
        dims = {
            "text-embedding-3-small": 1536,
            "text-embedding-3-large": 3072,
            "text-embedding-ada-002": 1536
        }
        return dims.get(self._model, 1536)  # Default to 1536 if model unknown
