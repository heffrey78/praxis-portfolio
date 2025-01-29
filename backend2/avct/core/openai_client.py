from typing import Dict, List, Any
from openai import OpenAI, AsyncOpenAI
import logging

logger = logging.getLogger(__name__)

class OpenAIClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = OpenAI(api_key=api_key)
        self.async_client = AsyncOpenAI(api_key=api_key)
        
    async def chat(self, messages: List[Dict[str, str]], model: str = "gpt-4o", temperature: float = 0.7, response_format: Dict[str, str] = None) -> Dict[str, Any]:
        """Send a chat request to OpenAI API."""
        if not self.api_key:
            raise ValueError("OpenAI API key not provided")
            
        try:
            # If JSON response is requested, use a model that supports it and ensure correct format
            params = {
                "model": model,
                "messages": messages,
                "temperature": temperature
            }
            
            if response_format and response_format.get("type") == "json_object":
                params["model"] = "gpt-4o-mini"  # Use model that supports JSON mode
                params["response_format"] = {"type": "json_object"}  # Correct format specification
                
            response = await self.async_client.chat.completions.create(**params)
            return {"role": "assistant", "content": response.choices[0].message.content}
            
        except Exception as e:
            logger.error(f"OpenAI API error: {str(e)}")
            raise

    def transcribe(self, audio_file_path: str) -> Dict[str, Any]:
        """Transcribe audio using OpenAI's Whisper model."""
        if not self.api_key:
            raise ValueError("OpenAI API key not provided")
            
        try:
            with open(audio_file_path, "rb") as audio_file:
                response = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file
                )
            return {"text": response.text}
            
        except Exception as e:
            logger.error(f"OpenAI API error: {str(e)}")
            raise
