# TASK-20250126-05 - Resolve TODO/FIXME Comments in Core Code

Status: BACKLOG
Priority: LOW
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story

As a code maintainer
I want all TODO and FIXME comments resolved or tracked properly
So that technical debt is visible and doesn't accumulate silently

## Background

A code scan revealed 12 files containing TODO or FIXME comments. These represent deferred work that should be either:
1. Implemented now
2. Converted to proper tracked tasks
3. Removed if no longer relevant
4. Documented as intentional design decisions

Of particular concern is the TODO in interactive_pipeline_executor.py about collecting artifacts, which affects the completeness of pipeline execution data.

## Acceptance Criteria

- All TODO/FIXME comments reviewed and categorized
- Critical TODOs implemented (especially artifact collection)
- Non-critical TODOs converted to backlog tasks
- Obsolete TODOs removed
- Design decision TODOs converted to proper documentation
- No new TODOs introduced without task references

## Identified TODOs

Based on the scan, TODO/FIXME comments exist in:

1. **interactive_pipeline_executor.py** - Line 104: `# TODO: collect artifacts`
   - Critical: Affects pipeline execution completeness
   
2. **agent_factory.py** - Agent creation related
3. **connections.py** - Connection handling
4. **agent_executor.py** - Agent execution flow
5. **tool_registry.py** - Tool registration
6. **guardrail_registry.py** - Guardrail system
7. **auto_populate.py** - Registry population
8. **openai.py** - Provider implementation
9. **auth.py** - Authentication system
10. **github.py** - GitHub webhook handling
11. **email.py** - Email webhook handling  
12. **plugin_dev.py** - Plugin development tools

## Testing & Validation Steps

### Code Review Process
1. Scan each file for TODO/FIXME
2. Understand the context and intent
3. Determine if still relevant
4. Categorize by priority and effort

### Implementation Testing
- For implemented TODOs, add appropriate tests
- Verify no functionality regression
- Ensure proper error handling added

### Documentation
- Update relevant documentation
- Add comments explaining decisions
- Reference new task tickets where created

## Behavioral Contract

### For Each TODO
- **Input**: Code context and TODO comment
- **Decision**: Implement, defer, or remove
- **Output**: Clean code or tracked task

### Critical TODO: Artifact Collection

```python
# Current code in interactive_pipeline_executor.py
data={"artifacts": []},  # TODO: collect artifacts

# Should become:
data={"artifacts": self._collect_step_artifacts(completed_step)},
```

## Implementation Guide

### Priority 1: Interactive Pipeline Artifact Collection

```python
# In InteractivePipelineExecutor class

def _collect_step_artifacts(self, step_name: str) -> List[Dict[str, Any]]:
    """Collect artifacts produced by a step.
    
    Args:
        step_name: Name of the step
        
    Returns:
        List of artifact metadata dictionaries
    """
    artifacts = []
    
    # Get from context if ExecutionContext
    if hasattr(self.context, 'get_saved_artifacts'):
        saved = self.context.get_saved_artifacts()
        artifacts.extend([
            {
                "name": art.name,
                "path": art.path,
                "type": art.type,
                "size": art.size
            }
            for art in saved
        ])
    
    # Get from pipeline context if available
    elif hasattr(self.context, '_saved_artifacts'):
        artifacts.extend([
            art.__dict__ if hasattr(art, '__dict__') else art
            for art in self.context._saved_artifacts
        ])
    
    # Get from step state if tracked
    if hasattr(self, 'executor') and hasattr(self.executor, '_state'):
        step_state = self.executor._state.step_states.get(step_name)
        if step_state and step_state.artifacts:
            artifacts.extend(step_state.artifacts)
    
    return artifacts

# Update the event sending code:
await self._send_pipeline_event(
    WebsocketEventType.STEP_COMPLETE,
    data={
        "step": completed_step,
        "artifacts": self._collect_step_artifacts(completed_step)
    },
)
```

### Priority 2: Review Process for Other TODOs

For each remaining TODO:

1. **Understand Intent**
   ```python
   # Example: In agent_factory.py
   # TODO: Add support for custom agent configurations
   # Decision: Create TASK-20250127-XX for enhanced agent config
   ```

2. **Quick Fixes** (< 10 lines)
   - Implement immediately
   - Add tests
   - Remove TODO

3. **Complex Features**
   - Create detailed task ticket
   - Add task reference to TODO
   - Example: `# TODO(TASK-20250127-XX): Implement custom configurations`

4. **Obsolete TODOs**
   - Verify truly obsolete
   - Remove with explanation commit
   - Document why it's no longer needed

### TODO Categories and Actions

| Category | Action | Example |
|----------|--------|---------|
| Quick Fix | Implement now | Missing null check |
| Feature | Create task | New functionality |
| Optimization | Create task if important | Performance improvement |
| Question | Research and resolve | Design uncertainty |
| Obsolete | Remove | Old requirement |

## Cross-Task Validation

### Dependencies
- Artifact management system understanding
- Task tracking system

### Dependents
- Code quality metrics
- Technical debt tracking

### Shared Conventions
- TODO format: `# TODO(TASK-ID): Description`
- No TODOs without task references in core code
- FIXME for bugs, TODO for enhancements

## Parent/Sub Tasks

- Parent Task: Technical Debt Reduction
- Sub Tasks: 
  - Implement artifact collection
  - Review each file's TODOs
  - Create follow-up tasks
  - Update documentation
- Dependencies: None

## Risk Mitigation

1. **Risk**: Breaking working code while fixing TODOs
   - **Mitigation**: Comprehensive test coverage before changes
   
2. **Risk**: TODOs represent important missing features
   - **Mitigation**: Careful review and proper task creation
   
3. **Risk**: Removing TODOs that are still needed
   - **Mitigation**: Team review for any removals

## Success Metrics

- Zero uncommented TODOs in core code
- All TODOs have task references
- Artifact collection implemented and tested
- No functionality regression
- Technical debt properly tracked

## Notes

TODOs in code represent deferred decisions and hidden technical debt. While they're useful during development, they should be resolved or properly tracked before code is considered production-ready. The most critical TODO is the artifact collection in interactive_pipeline_executor.py as it affects the completeness of pipeline execution data.

The goal is not to eliminate all TODOs immediately, but to ensure each one is either:
1. Resolved if quick and important
2. Tracked as a proper task if complex
3. Removed if obsolete
4. Documented if it's an intentional limitation