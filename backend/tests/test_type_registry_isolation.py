"""Test to prove TypeRegistry isolation - no singleton pattern."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Set

import pytest
from pydantic import BaseModel, Field

from src.core.type_registry import create_type_registry


class ModelForTest1(BaseModel):
    value: str = Field(..., description="Test value")

    model_config = {
        "json_schema_extra": {
            "semantic_type": "test_type_1",
            "compatible_with": ["field_1"],
        }
    }


class ModelForTest2(BaseModel):
    value: str = Field(..., description="Test value")

    model_config = {
        "json_schema_extra": {
            "semantic_type": "test_type_2",
            "compatible_with": ["field_2"],
        }
    }


def test_registry_instances_are_isolated():
    """Test that each registry instance is truly isolated."""
    # Create two separate registries
    registry1 = create_type_registry()
    registry2 = create_type_registry()

    # They should be different instances
    assert registry1 is not registry2

    # Register different models in each
    registry1.register_model_class(ModelForTest1)
    registry2.register_model_class(ModelForTest2)

    # Check that registrations are isolated
    assert ModelForTest1 in registry1._model_to_semantic
    assert ModelForTest1 not in registry2._model_to_semantic

    assert ModelForTest2 in registry2._model_to_semantic
    assert ModelForTest2 not in registry1._model_to_semantic

    # Check semantic types
    assert registry1._model_to_semantic[ModelForTest1] == "test_type_1"
    assert registry2._model_to_semantic[ModelForTest2] == "test_type_2"


def test_no_global_singleton_exists():
    """Test that there's no global singleton function or variable."""
    import src.core.type_registry as module

    # Check that get_type_registry doesn't exist
    assert not hasattr(module, "get_type_registry")

    # Check that _registry doesn't exist
    assert not hasattr(module, "_registry")

    # Only create_type_registry should exist
    assert hasattr(module, "create_type_registry")


def test_concurrent_registry_creation_is_safe():
    """Test that concurrent registry creation produces independent instances."""
    registries: Set[int] = set()

    def create_and_store():
        registry = create_type_registry()
        registries.add(id(registry))
        return registry

    # Create registries concurrently
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(create_and_store) for _ in range(100)]
        results = [f.result() for f in futures]

    # All registries should be different instances
    assert len(registries) == 100, "All registries should be unique instances"

    # Verify they're all different objects
    for i in range(len(results)):
        for j in range(i + 1, len(results)):
            assert results[i] is not results[j]


def test_parallel_pytest_safety():
    """Test that registries are safe for parallel pytest execution."""
    # This test simulates what happens when pytest-xdist runs tests in parallel

    def worker_task(worker_id: int):
        # Each worker creates its own registry
        registry = create_type_registry()

        # Create a unique model for this worker using proper Pydantic approach
        class WorkerModel(BaseModel):
            value: str = Field(..., description=f"Worker {worker_id} value")

            model_config = {
                "json_schema_extra": {
                    "semantic_type": f"worker_type_{worker_id}",
                    "compatible_with": [f"field_{worker_id}"],
                }
            }

        # Register it
        registry.register_model_class(WorkerModel)

        # Verify only this worker's model is registered
        assert WorkerModel in registry._model_to_semantic
        assert registry._model_to_semantic[WorkerModel] == f"worker_type_{worker_id}"

        return registry

    # Run workers concurrently
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(worker_task, i) for i in range(10)]
        registries = [f.result() for f in futures]

    # Verify all registries are independent
    # Each registry should have its own instance, even if they share some common built-in models
    for i in range(len(registries)):
        for j in range(len(registries)):
            if i != j:
                assert (
                    registries[i] is not registries[j]
                ), f"Registry {i} and {j} should be different instances"

    # Also verify that each registry has the expected number of models
    # (4 built-ins + 1 worker-specific)
    for registry in registries:
        assert (
            len(registry._model_to_semantic) >= 5
        ), "Each registry should have built-ins + worker model"


@pytest.mark.asyncio()
async def test_async_registry_isolation():
    """Test registry isolation in async context."""

    async def async_worker(worker_id: int):
        registry = create_type_registry()

        # Simulate some async work
        await asyncio.sleep(0.01)

        # Register a worker-specific model
        class AsyncModel(BaseModel):
            data: str = Field(..., description=f"Async {worker_id}")

            model_config = {
                "json_schema_extra": {
                    "semantic_type": f"async_type_{worker_id}",
                }
            }

        registry.register_model_class(AsyncModel)

        # Verify isolation
        assert AsyncModel in registry._model_to_semantic
        assert registry._model_to_semantic[AsyncModel] == f"async_type_{worker_id}"
        return registry

    # Run multiple async workers
    tasks = [async_worker(i) for i in range(10)]
    registries = await asyncio.gather(*tasks)

    # Verify each registry is isolated (different instances)
    for i in range(len(registries)):
        for j in range(len(registries)):
            if i != j:
                assert (
                    registries[i] is not registries[j]
                ), f"Async registry {i} and {j} should be different instances"


if __name__ == "__main__":
    # Run the tests
    test_registry_instances_are_isolated()
    test_no_global_singleton_exists()
    test_concurrent_registry_creation_is_safe()
    test_parallel_pytest_safety()
    asyncio.run(test_async_registry_isolation())
    print("All isolation tests passed!")
