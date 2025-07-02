# TASK-20250623-02 - Remove Direct Artifact Manager Access
Status: BACKLOG
Priority: CRITICAL
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a pipeline architect
I want plugins to use only the official PipelineContext API
So that we maintain clean architectural boundaries and avoid coupling

## Problem Statement
**Current Situation**: The agent plugin directly accesses `context.artifact_manager` and `context._artifact_manager`, violating architectural principles:
- Creates tight coupling between plugins and internal implementation
- Bypasses the abstraction layer that PipelineContext provides
- Makes the codebase brittle to changes in internal structure
- Sets a dangerous precedent for other plugin developers

**Desired Outcome**: All artifact operations go through the official PipelineContext API, maintaining proper abstraction boundaries.

**Impact of Not Solving**: 
- Future refactoring becomes impossible without breaking plugins
- Other developers copy this anti-pattern
- Security boundaries can be violated
- Testing becomes more complex due to tight coupling

## User Context
**Primary User Persona**:
- Role: Plugin Developer
- Technical Level: Intermediate Python developer
- Use Frequency: Daily plugin development
- Key Pain Points: Confusion about which APIs to use, uncertainty about best practices

**Secondary Users**: 
- Framework maintainers who need to evolve the internal architecture
- Security auditors who need clear API boundaries
- Test engineers who need mockable interfaces

## Business Requirements
**Strategic Alignment**: Clean architecture enables faster feature development and reduces maintenance costs

**Success Metrics**:
- Quantitative: Zero direct internal attribute access in all plugins
- Quantitative: 100% of artifact operations use official API
- Qualitative: Clear separation of concerns maintained

**ROI Justification**: Prevents technical debt accumulation and future breaking changes

## Functional Requirements
**Core Functionality**:
1. Remove all direct artifact_manager access
2. Use only PipelineContext's public methods
3. Handle all error cases gracefully
4. Maintain existing functionality

**User Journey**:
- Entry Point: Plugin needs to save/load artifacts
- Key Actions: Use context.save_artifact() and context.get_artifact()
- Exit Point: Artifacts successfully managed through proper API

## Technical Context
**Integration Points**: 
- PipelineContext API (primary interface)
- Plugin base class (inherits behavior)
- DAGExecutor (provides context to plugins)

**Data Requirements**: 
- Artifact data (JSON serializable)
- Artifact paths (following naming conventions)
- Task context for proper scoping

**Performance Expectations**: No performance degradation from using official API

**Security Requirements**: Plugins must not bypass security checks in PipelineContext

## Constraints & Dependencies
**Technical Constraints**: 
- Must maintain backward compatibility
- Cannot modify PipelineContext API in this task
- Must work with async operations

**Timeline**: Must be fixed before any production deployment

**Dependencies**: 
- TASK-20250623-01 (async/sync fixes) should be completed first
- PipelineContext API must support all needed operations

**Resource Constraints**: Single developer can complete in 2-4 hours

## Current Problematic Code

The plugin currently has this anti-pattern:

```python
# In _save_state method
if hasattr(context, 'artifact_manager') and context.artifact_manager:
    # PROBLEM: Direct access to internal attribute
    context.artifact_manager.save_artifact(
        context.task_id,
        f"{self.step_name}/conversation_state.json",
        json.dumps(state_data, indent=2)
    )
else:
    # Fallback that shouldn't exist
    context.set(f"{self.step_name}_conversation_state", state_data)

# In _load_state method  
if hasattr(context, '_artifact_manager'):
    # PROBLEM: Accessing private attribute
    saved_artifacts = context._artifact_manager.get_saved_artifacts(context.task_id)
```

## Required Implementation

### Step 1: Understand the Official API

First, verify the PipelineContext's public API by examining:

```bash
# Check the context.py file for public methods
grep -n "def.*artifact" src/core/context.py
```

The official API should provide:
- `async save_artifact(path: str, content: Union[str, bytes]) -> None`
- `async get_artifact(path: str) -> Optional[Union[str, bytes]]`
- `async list_artifacts(prefix: str = "") -> List[str]`

### Step 2: Remove Direct Access in _save_state

Replace the problematic code with:

```python
async def _save_state(self, context: PipelineContext, state: ConversationState) -> None:
    """Save conversation state to artifact using official API."""
    state_data = state.to_dict()
    
    # Use the official PipelineContext API
    await context.save_artifact(
        f"{self.step_name}/conversation_state.json",
        json.dumps(state_data, indent=2)
    )
    
    # No fallback needed - if save_artifact is not available,
    # that's a framework issue, not something plugins should handle
```

### Step 3: Update _load_state Method

Replace the artifact loading with official API:

```python
async def _load_state(self, context: PipelineContext) -> ConversationState:
    """Load conversation state from artifact using official API."""
    config = self.config if isinstance(self.config, AgentConfig) else AgentConfig(**self.config)
    
    try:
        # Use the official API to load artifact
        state_content = await context.get_artifact(
            f"{self.step_name}/conversation_state.json"
        )
        
        if state_content:
            state_data = json.loads(state_content)
            return ConversationState.from_dict(state_data)
    except Exception as e:
        # Log but don't fail - just start fresh
        logger.debug(f"Could not load conversation state: {e}")
    
    # Return fresh state if loading fails
    return ConversationState(questions=config.questions)
```

### Step 4: Remove All Fallback Logic

Delete any code that:
- Checks for `hasattr(context, 'artifact_manager')`
- Accesses `context._artifact_manager` (private attribute)
- Uses `context.set()` as a fallback for artifact storage
- Implements workarounds for missing artifact support

### Step 5: Update Error Messages

Ensure error messages guide developers correctly:

```python
if not hasattr(context, 'save_artifact'):
    raise AttributeError(
        "PipelineContext does not support save_artifact. "
        "Please ensure you're using a compatible version of the framework."
    )
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test save_state uses only public API
- [ ] Test load_state uses only public API  
- [ ] Verify no direct attribute access via code inspection
- [ ] Test error handling when API methods fail
- [ ] Mock PipelineContext properly in tests

### Integration Tests
- [ ] Full pipeline execution with artifact save/load
- [ ] Verify artifacts are in correct locations
- [ ] Test suspend/resume cycle works correctly
- [ ] No warnings about deprecated access patterns

### Code Quality Checks
```bash
# Ensure no direct access remains
grep -r "artifact_manager" src/plugins/core/agent/
grep -r "_artifact_manager" src/plugins/core/agent/
grep -r "\.set(" src/plugins/core/agent/  # Check for context.set usage

# Run linting to catch other issues
pdm run ruff check src/plugins/core/agent/
```

### Manual Testing Checklist
- [ ] Run agent plugin in test pipeline
- [ ] Verify artifacts are saved correctly
- [ ] Test suspend/resume functionality
- [ ] Check no warnings in logs
- [ ] Validate artifact paths are correct

## Behavioral Contract
- Plugins MUST use only the public PipelineContext API
- Direct access to internal attributes is FORBIDDEN
- Error handling must not create fallback paths
- All artifact operations must go through official methods
- Plugins must handle API failures gracefully

## Parent/Sub Tasks
- Parent Task: Code quality improvements
- Depends on: TASK-20250623-01 (async/sync fixes)
- Blocks: Production deployment
- Related: All plugin development tasks

## Cross-Task Validation
- Must work with async context methods (TASK-20250623-01)
- Must not break existing suspend/resume functionality
- Must maintain compatibility with CheckpointManager
- Sets pattern for all future plugins

## Implementation Details

### Files to Modify
```
src/plugins/core/agent/plugin.py (MODIFY - remove direct access)
tests/unit/plugins/test_agent.py (MODIFY - update mocks)
tests/integration/test_agent_plugin.py (MODIFY - verify proper API usage)
```

### Code Patterns to Follow

Look for examples in other plugins:
```bash
# Find correct patterns in other plugins
grep -r "save_artifact" src/plugins/ | grep -v agent
grep -r "get_artifact" src/plugins/ | grep -v agent
```

### Common Pitfalls to Avoid
- Don't create "clever" workarounds for missing API features
- Don't access private attributes (those starting with _)
- Don't check for internal implementation details
- Don't create fallback paths that hide API issues
- Always use the async versions of methods

## Risk Assessment
**Technical Risks**: 
- Breaking existing functionality if API usage is incorrect
- Hidden dependencies on internal behavior

**Mitigation**: 
- Comprehensive testing before and after changes
- Review PipelineContext source to understand API contract
- Test in isolation before integration

## Migration Guide for Other Plugins

If other plugins have similar issues:

```python
# BAD - Direct access
if hasattr(context, 'artifact_manager'):
    context.artifact_manager.save_artifact(...)

# GOOD - Official API  
await context.save_artifact(...)

# BAD - Private attribute access
saved = context._artifact_manager.get_saved_artifacts(...)

# GOOD - Official API
artifacts = await context.list_artifacts()

# BAD - Fallback paths
try:
    context.artifact_manager.save(...)
except:
    context.set(...)  # Fallback

# GOOD - Fail cleanly
await context.save_artifact(...)  # Let it fail if API is missing
```

## Notes
- This is a CRITICAL architectural fix
- Sets the standard for all plugin development
- Must be completed before any code reviews of new plugins
- Document the pattern in plugin development guide after fixing

## Definition of Done
- [ ] All direct artifact_manager access removed
- [ ] Only PipelineContext public API used
- [ ] All tests pass without warnings
- [ ] Code review confirms no architectural violations
- [ ] Pattern documented for other developers