# TypeRegistry Migration Guide

## Overview

The TypeRegistry has been refactored from a global singleton pattern to a dependency injection pattern. This change improves test isolation, enables parallel test execution, and eliminates shared mutable state issues.

## What Changed

### Before (Singleton Pattern)
```python
# Old way - global singleton
from src.core.type_registry import get_type_registry

registry = get_type_registry()  # Returns global singleton
registry.register_model_class(MyModel)
```

### After (Dependency Injection)
```python
# New way - dependency injection
from src.core.type_registry import create_type_registry

registry = create_type_registry()  # Creates isolated instance
registry.register_model_class(MyModel)
```

## Migration Steps

### 1. Update Direct Registry Usage

If your code directly accesses the type registry:

**Old:**
```python
from src.core.type_registry import get_type_registry

def my_function():
    registry = get_type_registry()
    # Use registry...
```

**New:**
```python
from src.core.type_registry import TypeRegistry

def my_function(registry: TypeRegistry):
    # Use registry...
```

### 2. Update PipelineContext Creation

PipelineContext now accepts an optional TypeRegistry parameter:

**Old:**
```python
context = PipelineContext(task_id, artifact_manager)
```

**New:**
```python
context = PipelineContext(task_id, artifact_manager, type_registry=registry)
```

### 3. Update Tests

Tests should create isolated registry instances:

**Old:**
```python
def test_something():
    registry = get_type_registry()  # Shared global state!
    # Test code...
```

**New:**
```python
def test_something():
    registry = create_type_registry()  # Isolated instance
    # Test code...
```

### 4. Update Plugin Classes

Plugin classes can now have a type registry injected:

```python
class MyPlugin(PluginBase):
    @classmethod
    def set_type_registry(cls, registry: TypeRegistry):
        cls._type_registry = registry
```

## DependencyContainer Integration

The DependencyContainer automatically creates and manages a TypeRegistry instance:

```python
container = DependencyContainer()
registry = container.get_type_registry()  # Get the container's registry
```

## Breaking Changes

The `get_type_registry()` function has been removed. All code must now use dependency injection:

```python
# This no longer works
registry = get_type_registry()  # ❌ Function removed

# Use this instead
registry = create_type_registry()  # ✅ Create isolated instance
```

## Benefits of the Change

1. **Test Isolation**: Each test can have its own registry without affecting others
2. **Parallel Testing**: Tests can run in parallel without conflicts
3. **Explicit Dependencies**: Code clearly shows its dependencies
4. **No Hidden State**: No more surprises from global state mutations
5. **Better Architecture**: Follows dependency injection best practices

## Common Patterns

### FastAPI Integration
```python
@app.on_event("startup")
async def startup():
    app.state.type_registry = create_type_registry()

def get_type_registry() -> TypeRegistry:
    return app.state.type_registry

@app.get("/endpoint")
async def endpoint(registry: TypeRegistry = Depends(get_type_registry)):
    # Use registry...
```

### CLI Integration
```python
@app.callback()
def main(ctx: typer.Context):
    ctx.obj = ctx.obj or {}
    ctx.obj['type_registry'] = create_type_registry()

@app.command()
def command(ctx: typer.Context):
    registry = ctx.obj['type_registry']
    # Use registry...
```

### Testing
```python
@pytest.fixture
def type_registry():
    """Provide isolated type registry for tests."""
    return create_type_registry()

def test_with_registry(type_registry):
    # Use isolated registry in test
    context = PipelineContext("test", artifact_manager, type_registry=type_registry)
```

## Troubleshooting

### DeprecationWarning
If you see:
```
DeprecationWarning: get_type_registry() is deprecated and will be removed in a future version
```

Update your code to use `create_type_registry()` or accept TypeRegistry via dependency injection.

### Test Failures
If tests fail after migration:
1. Ensure each test creates its own registry
2. Check that registry is passed to PipelineContext
3. Verify plugins receive the registry if needed

### Missing Type Compatibility
If field compatibility stops working:
1. Ensure built-in models are registered (done automatically by `create_type_registry()`)
2. Check that custom models are registered with the correct registry instance
3. Verify PipelineContext has the registry passed in

## Summary

The migration from singleton to dependency injection improves code quality and testability. While the change requires updates to existing code, the benefits in maintainability and reliability make it worthwhile. Use this guide to update your code and take advantage of the improved architecture.