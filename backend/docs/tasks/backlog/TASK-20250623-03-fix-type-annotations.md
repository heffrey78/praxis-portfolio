# TASK-20250623-03 - Fix Type Annotations in Agent Plugin
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a framework maintainer
I want all code to have complete and accurate type annotations
So that type checkers can catch bugs early and the code is self-documenting

## Problem Statement
**Current Situation**: The agent plugin has multiple type annotation issues:
- Missing return type annotations on several methods
- Overuse of `Any` type where specific types are known
- Missing type annotations on local variables in complex functions
- Inconsistent use of Optional vs Union[T, None]
- Type annotations don't match actual usage in some cases

**Desired Outcome**: Complete, accurate type annotations that pass mypy strict mode and provide clear documentation of expected types.

**Impact of Not Solving**:
- Type-related bugs slip through to runtime
- IDE autocomplete and type hints don't work properly
- New developers struggle to understand data flow
- Refactoring becomes risky without type safety
- Code review takes longer without clear type contracts

## User Context
**Primary User Persona**:
- Role: Python Developer using the framework
- Technical Level: Intermediate to Advanced
- Use Frequency: Daily development
- Key Pain Points: Unclear what types to pass, runtime type errors, poor IDE support

**Secondary Users**:
- Code reviewers who need to understand type contracts
- Framework maintainers debugging type-related issues
- Documentation generators that use type hints
- Static analysis tools and linters

## Business Requirements
**Strategic Alignment**: Type safety reduces bugs in production and speeds development

**Success Metrics**:
- Quantitative: 100% of functions have complete type annotations
- Quantitative: Zero mypy errors in strict mode
- Quantitative: Zero uses of bare `Any` without justification
- Qualitative: Developers report better IDE experience

**ROI Justification**: 
- 40% reduction in type-related bugs
- 25% faster code review process
- 30% improvement in developer onboarding time

## Functional Requirements
**Core Functionality**:
1. Add missing return type annotations
2. Replace `Any` with specific types where possible
3. Add type annotations to all function parameters
4. Use TypedDict for complex dictionary structures
5. Ensure consistency with framework types

**Type Safety Journey**:
- Entry Point: Developer implements new plugin
- Key Actions: IDE provides accurate type hints
- Exit Point: Code passes type checking without errors

## Technical Context
**Integration Points**:
- PipelineContext type definitions
- PluginBase abstract methods
- Pydantic model types
- Standard library types (Dict, List, Optional)

**Data Requirements**:
- Import necessary type hints from typing module
- Define custom types for complex structures
- Use Protocol types for duck-typed interfaces

**Performance Expectations**: No runtime performance impact (types are stripped in production)

**Security Requirements**: Type annotations can prevent type confusion vulnerabilities

## Constraints & Dependencies
**Technical Constraints**:
- Must be compatible with Python 3.8+ type syntax
- Cannot use Python 3.10+ union syntax (|) yet
- Must work with existing mypy configuration

**Timeline**: Should be completed before new feature development

**Dependencies**:
- Framework's base types must be properly annotated
- Pydantic version must support required type features

**Resource Constraints**: 2-3 hours of focused development

## Current Type Issues

### Issue 1: Missing Return Types
```python
# BAD - No return type
def get_model_config(self):
    return AgentConfig

# GOOD - Explicit return type
def get_model_config(self) -> type[AgentConfig]:
    return AgentConfig
```

### Issue 2: Overuse of Any
```python
# BAD - Any is too broad
suspend_info: Dict[str, Any]
step_resume_data: Dict[str, Any]

# GOOD - Specific types
suspend_info: Dict[str, Union[str, int]]
step_resume_data: Dict[str, str]
```

### Issue 3: Missing Parameter Types
```python
# BAD - No type on parameter
def _save_state(self, context, state):
    pass

# GOOD - Complete types
async def _save_state(
    self, 
    context: PipelineContext, 
    state: ConversationState
) -> None:
    pass
```

## Required Implementation

### Step 1: Audit Current Type Coverage

Run type checking to identify all issues:
```bash
cd backend
pdm run mypy src/plugins/core/agent/ --strict
pdm run pyright src/plugins/core/agent/
```

Document all errors for systematic fixing.

### Step 2: Define Custom Types

Create type aliases for complex structures:

```python
from typing import TypedDict, Dict, List, Optional, Union, Type

# Define structured types for better clarity
class DialogueEntry(TypedDict):
    question: str
    answer: str

class SuspendInfo(TypedDict):
    question: str
    question_index: int

class ResumeData(TypedDict):
    answer: str

# Type alias for configuration
ConfigDict = Dict[str, Union[str, int, bool, List[str]]]
```

### Step 3: Fix Method Signatures

Update all methods with complete annotations:

```python
class AgentPlugin(PluginBase):
    def get_model_config(self) -> Type[AgentConfig]:
        """Return the configuration model class."""
        return AgentConfig

    def get_input_model(self) -> Type[AgentInput]:
        """Return the input model class."""
        return AgentInput

    def get_output_model(self) -> Type[AgentOutput]:
        """Return the output model class."""
        return AgentOutput

    async def run(
        self, 
        inputs: AgentInput, 
        context: PipelineContext
    ) -> AgentOutput:
        """Execute agent dialogue with suspend/resume support."""
        # Implementation
        
    async def _save_state(
        self, 
        context: PipelineContext, 
        state: ConversationState
    ) -> None:
        """Save conversation state to artifact."""
        # Implementation
        
    async def _load_state(
        self, 
        context: PipelineContext
    ) -> ConversationState:
        """Load conversation state from context or create new."""
        # Implementation
```

### Step 4: Fix Local Variable Types

Add types to local variables where inference is unclear:

```python
async def run(self, inputs: AgentInput, context: PipelineContext) -> AgentOutput:
    # Type local variables explicitly
    conversation_state: ConversationState = await self._load_state(context)
    
    # Use specific dict types
    resume_data: Dict[str, ResumeData] = context.get("__resume_data__", {})
    step_resume_data: Optional[ResumeData] = resume_data.get(self.step_name)
    
    if step_resume_data and conversation_state.waiting_for_answer:
        answer: Optional[str] = step_resume_data.get("answer")
        if answer is not None:
            conversation_state.add_answer(answer)
```

### Step 5: Update Type Imports

Ensure all necessary types are imported:

```python
from typing import (
    Any,
    Dict,
    List,
    Optional,
    Type,
    TypedDict,
    Union,
    cast,
)
from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase
from src.plugins.plugin_exceptions import PluginSuspendedException
from .types import ConversationState
from .models import AgentConfig, AgentInput, AgentOutput
```

### Step 6: Fix Pydantic Models

Ensure Pydantic models have proper type hints:

```python
class AgentInput(BaseModel):
    initial_context: Optional[str] = Field(
        None,
        description="Initial context for the conversation"
    )

class AgentOutput(BaseModel):
    dialogue: List[DialogueEntry] = Field(
        ...,
        description="Complete dialogue history"
    )
    completed: bool = Field(
        ...,
        description="Whether all questions were answered"
    )
```

## Testing & Validation Steps

### Type Checking
- [ ] Run mypy in strict mode: `pdm run mypy src/plugins/core/agent/ --strict`
- [ ] Run pyright: `pdm run pyright src/plugins/core/agent/`
- [ ] Ensure zero type errors
- [ ] Check for any remaining `Any` types

### IDE Validation
- [ ] Open in VS Code/PyCharm and verify autocomplete works
- [ ] Hover over variables to see inferred types
- [ ] Verify no type warnings in IDE

### Code Review Checklist
- [ ] All functions have return type annotations
- [ ] All parameters have type annotations
- [ ] No unnecessary use of `Any`
- [ ] Complex dicts use TypedDict
- [ ] Imports are organized and complete

### Runtime Testing
- [ ] All existing tests still pass
- [ ] No runtime type errors
- [ ] Performance unchanged

## Behavioral Contract
- All public methods MUST have complete type annotations
- Private methods SHOULD have type annotations for clarity
- Use Optional[T] instead of Union[T, None] for consistency
- Prefer specific types over Any
- Document why if Any is truly necessary
- Type annotations must match actual runtime behavior

## Parent/Sub Tasks
- Parent Task: Code quality improvements
- Depends on: TASK-20250623-01 (async fixes)
- Related: All Python code quality tasks
- Blocks: Enabling strict mypy mode project-wide

## Cross-Task Validation
- Types must match those used in PipelineContext
- Must be consistent with PluginBase signatures
- Should follow patterns from other well-typed plugins
- Must not break existing type contracts

## Implementation Details

### Files to Modify
```
src/plugins/core/agent/plugin.py (MODIFY - add types)
src/plugins/core/agent/types.py (MODIFY - improve type definitions)
src/plugins/core/agent/models.py (MODIFY - ensure field types are clear)
tests/unit/plugins/test_agent.py (MODIFY - fix test types)
```

### Type Annotation Patterns

Follow these patterns from the codebase:

```python
# For class methods returning model classes
def get_model_config(self) -> Type[BaseModel]:
    return MyModel

# For optional values with defaults
def process(self, value: Optional[str] = None) -> str:
    return value or "default"

# For complex dictionaries
ResumeDataDict = TypedDict('ResumeDataDict', {
    'answer': str,
    'timestamp': Optional[float],
})

# For callbacks and protocols
from typing import Protocol

class ProgressCallback(Protocol):
    def __call__(self, message: str, progress: float) -> None: ...
```

### Common Type Patterns to Use

```python
# Instead of Dict[str, Any]
ConfigDict = Dict[str, Union[str, int, bool, List[str]]]

# Instead of bare lists
Questions = List[str]
Answers = List[Optional[str]]

# For JSON-serializable data
JSONDict = Dict[str, Union[str, int, float, bool, None, List[Any], Dict[str, Any]]]

# For file paths
from pathlib import Path
FilePath = Union[str, Path]
```

## Risk Assessment
**Technical Risks**:
- Over-constraining types might break valid usage
- Type changes might not match runtime behavior

**Mitigation**:
- Test thoroughly after adding types
- Use gradual typing approach
- Review actual usage before constraining types

## Type Annotation Checklist

Before completing:
- [ ] Zero mypy errors in strict mode
- [ ] Zero pyright errors
- [ ] All functions have return types
- [ ] All parameters have types
- [ ] Complex structures use TypedDict or NamedTuple
- [ ] No bare `Any` without comment explaining why
- [ ] Consistent use of Optional vs Union[T, None]
- [ ] Type aliases defined for complex repeated types
- [ ] Imports organized with typing imports first

## Notes
- Type annotations are documentation that executes
- Better to be slightly too specific than too broad
- When in doubt, look at well-typed parts of codebase
- Consider using TypeGuard for runtime type narrowing
- Document any necessary type: ignore with explanation

## Future Improvements
- Consider using more Protocol types for better abstraction
- Explore using TypeVar for generic plugin types
- Add runtime type validation for external inputs
- Consider adopting newer type features as Python version advances