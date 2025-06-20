# TASK-20250120-04 - Replace Singleton Anti-patterns with Dependency Injection
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-20
Updated: 2025-01-20

## User Story
As a developer writing tests for Praxis
I want type registries to be injected dependencies rather than global singletons
So that tests can run in isolation and parallel test execution is reliable

## Current Problem Understanding

The codebase uses module-level singleton patterns that cause:
1. **Test interference**: Parallel tests mutate shared global state
2. **Hidden dependencies**: Code implicitly depends on global initialization
3. **Difficult testing**: Can't mock or isolate registry for unit tests
4. **State pollution**: Previous runs affect subsequent operations

### Key Affected Files
- `src/core/type_registry.py:248-249` - Module-level singleton `_registry`
- `src/core/logging.py` - Global `logging.basicConfig()` call
- Other potential singleton usage in the codebase

## Acceptance Criteria
- [ ] TypeRegistry uses dependency injection instead of module singleton
- [ ] Each test can have its own isolated registry instance
- [ ] FastAPI app creates single registry instance for production
- [ ] No global mutable state in modules
- [ ] Existing functionality preserved
- [ ] Clear migration path for dependent code
- [ ] Thread-safe implementation maintained

## Gherkin Scenarios

```gherkin
Feature: Isolated Type Registry

Scenario: Parallel test execution
  Given I have multiple test files using TypeRegistry
  When they run in parallel with pytest-xdist
  Then each test should have isolated registry state
  And no test should affect another's registry
  And all tests should pass consistently

Scenario: Dependency injection in FastAPI
  Given I have a FastAPI application
  When I configure the dependency injection
  Then a single TypeRegistry instance should be created
  And all routes should share the same instance
  And the registry should be properly initialized

Scenario: Registry customization for tests
  Given I have a unit test for a component using TypeRegistry
  When I want to test with specific type mappings
  Then I can inject a custom registry instance
  And the test remains isolated from global state
  And cleanup is automatic
```

## Testing & Validation Steps

### Unit Tests Required
- Test registry isolation between instances
- Test concurrent access to different registries
- Test dependency injection patterns
- Verify no global state pollution
- Test thread safety of instances

### Integration Tests Required
- Test FastAPI app with injected registry
- Test CLI commands with registry injection
- Verify backward compatibility
- Test registry persistence across requests

### Manual Testing Checklist
- [ ] Run test suite with pytest-xdist (parallel)
- [ ] Verify no flaky tests due to shared state
- [ ] Test FastAPI endpoints work correctly
- [ ] Check memory usage (no leaks)
- [ ] Verify thread safety under load

### Performance Criteria
- Registry creation < 1ms
- No performance regression vs singleton
- Memory per instance < 10MB
- Thread-safe operations maintained

## Behavioral Contract

### TypeRegistry Interface
```python
class TypeRegistry:
    def __init__(self):
        """Create new isolated registry instance."""
        self._mappings: Dict[str, Type] = {}
        self._lock = threading.RLock()
    
    def register(self, name: str, type_class: Type) -> None:
        """Register a type mapping (thread-safe)."""
    
    def get(self, name: str) -> Optional[Type]:
        """Retrieve a type by name (thread-safe)."""
```

### Dependency Injection Pattern
```python
# FastAPI example
def get_type_registry() -> TypeRegistry:
    """Dependency provider for type registry."""
    return app.state.type_registry

@app.get("/types/{name}")
async def get_type(
    name: str,
    registry: TypeRegistry = Depends(get_type_registry)
):
    return registry.get(name)
```

### State Management
- No module-level mutable state
- Instances fully encapsulated
- Thread-safe for concurrent access
- No implicit initialization

## Implementation Plan

### Step 1: Refactor TypeRegistry class
1. Remove module-level `_registry` variable
2. Move all state into instance variables
3. Add proper `__init__` method
4. Ensure thread safety with instance locks

### Step 2: Create registry factory
```python
def create_type_registry() -> TypeRegistry:
    """Factory for creating configured registry."""
    registry = TypeRegistry()
    # Add default mappings
    registry.register("text", TextArtifact)
    registry.register("json", JsonArtifact)
    # etc...
    return registry
```

### Step 3: Update FastAPI integration
```python
# In app initialization
app = FastAPI()
app.state.type_registry = create_type_registry()

# Dependency provider
def get_type_registry() -> TypeRegistry:
    return app.state.type_registry
```

### Step 4: Update CLI integration
```python
# In CLI context
@app.callback()
def main(ctx: typer.Context):
    ctx.obj = ctx.obj or {}
    ctx.obj['type_registry'] = create_type_registry()

@app.command()
def some_command(ctx: typer.Context):
    registry = ctx.obj['type_registry']
```

### Step 5: Migrate existing usage
1. Find all imports of global registry
2. Update to use dependency injection
3. Add registry parameter where needed
4. Update tests to inject test doubles

### Step 6: Remove global logging config
1. Move `logging.basicConfig()` to app startup
2. Create `configure_logging()` function
3. Call explicitly in main entry points

## Parent/Sub Tasks
- Parent Task: Code smell remediation initiative
- Related: Testing infrastructure improvements

## Cross-Task Validation
- Interfaces: TypeRegistry becomes injectable dependency
- Integration: FastAPI and CLI need updates
- Breaking changes: Direct registry access removed
- Migration: Provide compatibility shim temporarily

## Migration Guide
```python
# Old way (problematic)
from core.type_registry import registry
registry.register("custom", CustomType)

# New way (dependency injection)
def setup_types(registry: TypeRegistry):
    registry.register("custom", CustomType)

# In FastAPI
@app.post("/process")
async def process(
    registry: TypeRegistry = Depends(get_type_registry)
):
    artifact_type = registry.get("text")
```

## Code References
- `src/core/type_registry.py:248-249` - Singleton to remove
- `src/core/logging.py` - Global config to move
- FastAPI app initialization - Add registry setup
- CLI commands - Add context injection
- All tests using TypeRegistry - Update to inject

## Testing Example
```python
def test_isolated_registry():
    # Each test gets its own registry
    registry1 = TypeRegistry()
    registry2 = TypeRegistry()
    
    registry1.register("test", TestType1)
    registry2.register("test", TestType2)
    
    # Registries are isolated
    assert registry1.get("test") == TestType1
    assert registry2.get("test") == TestType2
```