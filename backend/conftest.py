"""
Global pytest configuration file for handling async tests properly and addressing warnings.
"""
import pytest
import asyncio
import sys
import types
import warnings
import unittest.mock
from unittest.mock import patch

# Register pytest-asyncio plugin
pytest_plugins = ["pytest_asyncio"]

def patch_swig_types():
    """
    Properly fix SWIG builtin types lacking __module__ attribute.
    
    This addresses deprecation warnings by patching the types directly
    rather than filtering the warnings.
    """
    for name in ["SwigPyObject", "SwigPyPacked", "swigvarlink"]:
        try:
            cls = getattr(sys.modules["builtins"], name, None)
            if cls and isinstance(cls, type) and not hasattr(cls, "__module__"):
                # Set proper module attribute to fix deprecation warning
                cls.__module__ = "builtins"
        except (AttributeError, TypeError):
            pass
            
def pytest_configure(config):
    """Set up pytest configuration and apply patches."""
    # Apply SWIG patch to fix missing __module__ attributes
    patch_swig_types()
    
    # Add any other global test configuration here

# Create a proper subclass of AsyncMock that ensures coroutines are properly awaited
class AwaitableAsyncMock(unittest.mock.AsyncMock):
    """AsyncMock subclass that ensures all coroutines are properly awaited."""
    
    async def __call__(self, *args, **kwargs):
        result = await super().__call__(*args, **kwargs)
        # If the result is a coroutine, await it automatically
        if asyncio.iscoroutine(result):
            try:
                return await result
            except Exception as e:
                # If there's an exception during awaiting, log it
                print(f"Exception awaiting coroutine: {e}")
                raise
        return result

# Apply the patched AsyncMock globally during tests
@pytest.fixture(scope="session", autouse=True)
def patch_asyncmock():
    """Patch AsyncMock to track awaiting coroutines."""
    with patch("unittest.mock.AsyncMock", AwaitableAsyncMock):
        yield

# Create a fixture for task cleanup that all async tests can use
@pytest.fixture
async def cleanup_tasks():
    """Fixture that ensures all asyncio tasks are cleaned up after a test."""
    # Nothing to do in setup
    yield
    
    # Cleanup in teardown
    tasks = [t for t in asyncio.all_tasks() 
             if t is not asyncio.current_task() 
             and not t.done()]
    
    if tasks:
        # Cancel all pending tasks
        for task in tasks:
            task.cancel()
        
        # Wait for tasks to be cancelled with a timeout
        await asyncio.gather(*tasks, return_exceptions=True)
        
        # Give the loop a moment to process cancellations
        await asyncio.sleep(0.01) # Small sleep

        # Ensure all tasks are truly done
        for task in tasks:
            try:
                if not task.done():
                    # Force the task to process the cancellation
                    await asyncio.wait_for(asyncio.shield(task), timeout=0.1)
            except (asyncio.CancelledError, asyncio.TimeoutError):
                pass 