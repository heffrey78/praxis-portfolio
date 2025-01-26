"""Ollama service provider implementation."""

from typing import Dict, List, Optional
import aiohttp

from .base import ChatProvider


class OllamaChatProvider(ChatProvider):
    """Ollama's local chat completion provider."""
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__(config)
        self.base_url = config.get("base_url", "http://localhost:11434")
        self._models = config.get("models", [])
        
    async def chat(self, messages: List[Dict], **params) -> Dict:
        """Chat completion using Ollama's API.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            **params: Additional parameters like model, temperature, etc.
            
        Returns:
            Dict containing the chat completion response
            
        Raises:
            ValueError: If required parameters are missing or API call fails
        """
        model = params.pop("model", self.config.get("default_model", "llama2"))
        
        # Convert messages to Ollama format
        prompt = self._format_messages(messages)
        
        # Prepare request payload
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            **params
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/generate",
                    json=payload
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise ValueError(
                            f"Ollama API error ({response.status}): {error_text}"
                        )
                    
                    result = await response.json()
                    
                    return {
                        "content": result["response"],
                        "role": "assistant",
                        "model": model,
                        "usage": {
                            "total_tokens": result.get("eval_count", 0)
                        }
                    }
                    
        except aiohttp.ClientError as e:
            raise ValueError(f"Ollama API request failed: {str(e)}") from e
        except Exception as e:
            raise ValueError(f"Ollama chat completion failed: {str(e)}") from e

    def _format_messages(self, messages: List[Dict]) -> str:
        """Format chat messages for Ollama API.
        
        Args:
            messages: List of message dictionaries
            
        Returns:
            Formatted prompt string
        """
        formatted = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            
            if role == "system":
                formatted.append(f"[INST]<<SYS>>{content}<</SYS>>[/INST]")
            elif role == "user":
                formatted.append(f"[INST]{content}[/INST]")
            elif role == "assistant":
                formatted.append(content)
                
        return "\n".join(formatted)

    @property
    def supported_models(self) -> List[str]:
        """List of supported model identifiers."""
        if self._models:
            return [m["id"] for m in self._models if "chat" in m.get("capabilities", [])]
        return ["llama2", "mistral", "codellama", "mixtral"]
