#!/usr/bin/env python3
"""Debug script for Ollama test hanging issue."""

import asyncio
import time
from src.core.providers.ollama import OllamaChatProvider

async def debug_ollama():
    """Debug the Ollama provider."""
    print("Creating OllamaChatProvider...")
    provider = OllamaChatProvider()
    
    print("Checking availability...")
    start_time = time.time()
    try:
        is_available = await asyncio.wait_for(provider.is_available(), timeout=5.0)
        print(f"Available: {is_available} (took {time.time() - start_time:.2f}s)")
    except asyncio.TimeoutError:
        print(f"Availability check timed out after {time.time() - start_time:.2f}s")
        return
    
    if not is_available:
        print("Ollama not available, exiting")
        return
    
    print("Getting available models...")
    start_time = time.time()
    try:
        models = await asyncio.wait_for(provider.get_available_models(), timeout=5.0)
        print(f"Models: {models} (took {time.time() - start_time:.2f}s)")
    except asyncio.TimeoutError:
        print(f"Get models timed out after {time.time() - start_time:.2f}s")
        return
    
    if not models:
        print("No models available, exiting")
        return
    
    print(f"Testing chat with model: {models[0]}")
    messages = [{"role": "user", "content": "Say hello!"}]
    
    start_time = time.time()
    try:
        response = await asyncio.wait_for(
            provider.chat(messages, model=models[0]), 
            timeout=30.0
        )
        elapsed = time.time() - start_time
        print(f"Chat response (took {elapsed:.2f}s): {response}")
    except asyncio.TimeoutError:
        print(f"Chat timed out after {time.time() - start_time:.2f}s")
    except Exception as e:
        print(f"Chat failed: {e}")

if __name__ == "__main__":
    asyncio.run(debug_ollama())