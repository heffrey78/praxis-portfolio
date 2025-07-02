# TASK-20250126-03 - Fix Type Checking Errors in Pipeline Execution
Status: BACKLOG
Priority: HIGH
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story
As a pipeline developer
I want all type checking errors resolved in the pipeline execution code
So that the codebase maintains type safety and prevents runtime errors

## Acceptance Criteria
- Zero mypy errors in pipeline execution modules
- Zero pyright errors in pipeline execution modules
- No use of `# type: ignore` comments
- Proper type annotations for all functions and methods
- Union types properly handled with type guards
- Protocol types defined for complex interfaces
- Generic types used appropriately

## Current Errors to Fix
Based on the mypy output:
1. `ExecutionContext` missing `extras` attribute access
2. Union type `PipelineContext | ExecutionContext` not handled properly
3. Missing type annotations causing `var-annotated` errors
4. Method signature incompatibilities with inheritance
5. Incorrect argument types in various calls
6. Undefined attributes on optional types

## Testing & Validation Steps

### Type Checking Tests
```python
# run_type_checks.py
import subprocess
import sys

def run_type_checks():
    """Run all type checkers and verify zero errors."""
    
    # Run mypy
    mypy_result = subprocess.run(
        ["pdm", "run", "mypy", "src/"],
        capture_output=True,
        text=True
    )
    
    # Run pyright
    pyright_result = subprocess.run(
        ["pdm", "run", "pyright"],
        capture_output=True,
        text=True
    )
    
    # Check results
    if mypy_result.returncode != 0:
        print("MYPY ERRORS:")
        print(mypy_result.stdout)
        print(mypy_result.stderr)
        return False
        
    if pyright_result.returncode != 0:
        print("PYRIGHT ERRORS:")
        print(pyright_result.stdout)
        return False
    
    print("✅ All type checks passed!")
    return True
```

### Unit Tests for Type Safety
```python
# test_type_safety.py
from typing import get_type_hints, get_args, get_origin

def test_execution_context_type_completeness():
    """Verify ExecutionContext has all required type annotations."""
    hints = get_type_hints(ExecutionContext)
    
    # Verify all attributes are typed
    required_attrs = [
        'task_id', 'resume_data', 'is_resumed',
        '_pipeline_context', '_provider', '_model'
    ]
    for attr in required_attrs:
        assert attr in hints, f"Missing type for {attr}"

def test_union_type_handling():
    """Test that union types are properly handled."""
    # This should not raise type errors
    context: Union[PipelineContext, ExecutionContext]
    
    # Type guard function
    def process_context(ctx: Union[PipelineContext, ExecutionContext]):
        if isinstance(ctx, ExecutionContext):
            # ExecutionContext specific
            data = ctx.resume_data
        else:
            # PipelineContext specific
            data = ctx.step_outputs
```

### Integration Type Tests
```python
def test_dag_executor_context_handling():
    """Verify DAGExecutor handles both context types."""
    executor = DAGExecutor(container)
    
    # Should work with PipelineContext
    pipeline_ctx = PipelineContext(...)
    await executor.executeDAG(pipeline_ctx, steps)
    
    # Should work with ExecutionContext
    exec_ctx = create_execution_context(...)
    await executor.executeDAG(exec_ctx, steps)
```

## Behavioral Contract

### Type System Rules
1. **No Any Types** (except where truly dynamic)
   ```python
   # Bad
   def process(data: Any) -> Any:
   
   # Good
   def process(data: Dict[str, Union[str, int, float]]) -> ProcessResult:
   ```

2. **Union Types Need Type Guards**
   ```python
   def handle_context(ctx: Union[PipelineContext, ExecutionContext]) -> None:
       if isinstance(ctx, ExecutionContext):
           # Type checker knows ctx is ExecutionContext here
           resume_data = ctx.resume_data
       else:
           # Type checker knows ctx is PipelineContext here
           artifacts = ctx.artifacts_dir
   ```

3. **Optional Types Must Be Checked**
   ```python
   # Bad
   checkpoint.suspend_data['key']  # checkpoint might be None!
   
   # Good
   if checkpoint and checkpoint.suspend_data:
       value = checkpoint.suspend_data.get('key')
   ```

4. **Protocol Types for Duck Typing**
   ```python
   from typing import Protocol
   
   class ContextProtocol(Protocol):
       """Common interface for all contexts."""
       task_id: str
       def get(self, key: str, default: Any = None) -> Any: ...
       def save_artifact(self, ...) -> Awaitable[str]: ...
   ```

## Implementation Guide

### Phase 1: Create Common Protocol
```python
# src/core/protocols.py
from typing import Protocol, Optional, Any, Dict, Awaitable

class ContextProtocol(Protocol):
    """Common protocol for pipeline contexts."""
    task_id: str
    
    def get(self, key: str, default: Any = None) -> Any: ...
    def __getitem__(self, key: str) -> Any: ...
    def __setitem__(self, key: str, value: Any) -> None: ...
    def __contains__(self, key: str) -> bool: ...
    
    def get_provider(self) -> Optional["ChatProvider"]: ...
    def set_provider(self, provider: "ChatProvider", model: Optional[str] = None) -> None: ...
    
    async def save_artifact(
        self,
        filename: str,
        content: Union[str, bytes],
        subdir: Optional[str] = None
    ) -> str: ...
```

### Phase 2: Update Context Classes
```python
# src/core/context.py
class PipelineContext:
    # Add all missing attributes with types
    extras: Dict[str, Any]
    step_outputs: Dict[str, Any]
    
# src/core/execution_context.py  
class ExecutionContext:
    # Implement ContextProtocol
    # Ensure all attributes are typed
```

### Phase 3: Fix Union Type Usage
```python
# src/core/dag_executor.py
async def executeDAG(
    self,
    context: ContextProtocol,  # Use protocol instead of union
    steps: List[StepConfig],
    ...
) -> None:
```

### Phase 4: Add Type Guards
```python
# src/core/type_guards.py
def is_execution_context(ctx: ContextProtocol) -> TypeGuard[ExecutionContext]:
    """Type guard for ExecutionContext."""
    return hasattr(ctx, 'is_resumed') and hasattr(ctx, 'resume_data')

def is_pipeline_context(ctx: ContextProtocol) -> TypeGuard[PipelineContext]:
    """Type guard for PipelineContext."""
    return hasattr(ctx, 'artifacts_dir') and not hasattr(ctx, 'is_resumed')
```

### Phase 5: Fix Specific Errors

1. **Fix checkpoint_manager.py:553**
   ```python
   # Current (error)
   context.step_name  # PipelineContext has no step_name
   
   # Fixed
   step_name = getattr(context, 'step_name', 'unknown')
   ```

2. **Fix plugin method signatures**
   ```python
   # Current (error)
   async def run(self, context: ExecutionContext) -> AgentOutput:
   
   # Fixed (match parent signature)
   async def run(self, context: PipelineContext) -> AgentOutput:
       # Use type guard internally if needed
       if is_execution_context(context):
           ...
   ```

## Parent/Sub Tasks
- Parent Task: None
- Sub Tasks:
  - Create type protocol definitions
  - Fix each module's type errors
  - Update type stubs if needed
- Dependencies: TASK-20250126-01 (proper context delegation)

## Cross-Task Validation
- All modules must use consistent type definitions
- Protocol changes affect all consuming code
- Type guards must be used consistently
- No breaking changes to public APIs

## Files to Update
1. `src/core/protocols.py` (new file)
2. `src/core/context.py`
3. `src/core/execution_context.py`
4. `src/core/dag_executor.py`
5. `src/core/checkpoint_manager.py`
6. `src/core/loop_execution_strategy.py`
7. `src/plugins/core/agent/plugin.py`
8. `src/cli/interactive_pipeline_executor.py`

## Validation Checklist
- [ ] `pdm run mypy src` returns 0
- [ ] `pdm run pyright` returns 0
- [ ] No `# type: ignore` comments added
- [ ] All functions have return type annotations
- [ ] All parameters have type annotations
- [ ] Union types use proper type guards
- [ ] Optional types properly handled
- [ ] Protocols defined for complex interfaces

## Definition of Done
- [ ] Zero type checking errors from mypy
- [ ] Zero type checking errors from pyright
- [ ] All type annotations added
- [ ] Type guards implemented where needed
- [ ] CI/CD runs type checks on every commit
- [ ] Documentation updated with type information
- [ ] Code review confirms type safety