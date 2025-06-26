# TASK-20250623-01 - Fix Agent Plugin Async/Sync Issues
Status: BACKLOG
Priority: CRITICAL
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a pipeline developer
I want the agent plugin to properly handle async operations
So that data is reliably saved and no coroutines are left unawaited

## Problem Statement
**Current Situation**: The agent plugin is calling async methods synchronously, causing:
- RuntimeWarning: coroutine 'PipelineContext.save_artifact' was never awaited
- Potential data loss when artifacts aren't properly saved
- Race conditions in concurrent execution scenarios

**Root Cause**: The plugin was implemented without proper understanding of the async nature of PipelineContext methods.

**Impact of Not Solving**: 
- Data loss in production
- Unpredictable behavior in async pipelines
- Memory leaks from unawaited coroutines

## Acceptance Criteria
- [ ] All async operations are properly awaited
- [ ] No runtime warnings about unawaited coroutines
- [ ] Artifacts are reliably saved in all execution paths
- [ ] Tests pass without async-related warnings
- [ ] Code follows established async patterns in the codebase

## Current Problematic Code

```python
# In src/plugins/core/agent/plugin.py

def _save_state(self, context: PipelineContext, state: ConversationState) -> None:
    """Save conversation state to artifact."""
    state_data = state.to_dict()
    # PROBLEM: This is calling an async method without await
    context.save_artifact("conversation_state.json", json.dumps(state_data, indent=2))
```

## Required Implementation

### Step 1: Understand PipelineContext API

First, examine the PipelineContext to understand its async nature:

```python
# Check src/core/context.py for the actual API
# The save_artifact method is likely async and needs await
```

### Step 2: Make Helper Methods Async

Update the plugin helper methods to be async:

```python
async def _save_state(self, context: PipelineContext, state: ConversationState) -> None:
    """Save conversation state to artifact."""
    state_data = state.to_dict()
    # Use the proper async API
    await context.save_artifact(
        f"{self.step_name}/conversation_state.json", 
        json.dumps(state_data, indent=2)
    )

async def _load_state(self, context: PipelineContext) -> ConversationState:
    """Load conversation state from context or create new."""
    config = self.config if isinstance(self.config, AgentConfig) else AgentConfig(**self.config)
    
    try:
        # Use async artifact loading
        state_artifact = await context.get_artifact(
            f"{self.step_name}/conversation_state.json"
        )
        if state_artifact:
            state_data = json.loads(state_artifact)
            return ConversationState.from_dict(state_data)
    except Exception:
        # If loading fails, start fresh
        pass
    
    return ConversationState(questions=config.questions)
```

### Step 3: Update Main Run Method

Update the run method to properly await async operations:

```python
async def run(self, inputs: AgentInput, context: PipelineContext) -> AgentOutput:
    """Execute agent dialogue with suspend/resume support."""
    # Load conversation state if resuming
    conversation_state = await self._load_state(context)
    
    # Check if we're resuming with user input
    resume_data = context.get("__resume_data__", {})
    step_resume_data = resume_data.get(self.step_name, {})
    
    if step_resume_data and conversation_state.waiting_for_answer:
        # Add answer to dialogue
        answer = step_resume_data.get("answer")
        if answer is not None:  # Allow empty string, but not None
            conversation_state.add_answer(answer)
    
    # Check if more questions to ask
    if conversation_state.has_more_questions():
        # Ask next question
        question = conversation_state.get_next_question()
        
        # Save state before suspending
        await self._save_state(context, conversation_state)
        
        # Suspend for user input
        raise PluginSuspendedException(
            message=f"Agent question: {question}",
            suspend_info={
                "question": question,
                "question_index": conversation_state.current_index - 1
            },
            resume_schema={
                "type": "object",
                "properties": {
                    "answer": {
                        "type": "string",
                        "description": "User's answer to the question"
                    }
                },
                "required": ["answer"]
            }
        )
    
    # All questions answered, save dialogue
    dialogue_artifact = conversation_state.to_dialogue()
    await context.save_artifact(
        f"{self.step_name}/dialogue.json",
        json.dumps(dialogue_artifact, indent=2)
    )
    
    return AgentOutput(
        dialogue=dialogue_artifact,
        completed=True
    )
```

### Step 4: Remove Workaround Code

Remove the hacky workaround that directly accesses artifact_manager:

```python
# DELETE THIS ENTIRE BLOCK:
if hasattr(context, 'artifact_manager') and context.artifact_manager:
    context.artifact_manager.save_artifact(
        context.task_id,
        f"{self.step_name}/conversation_state.json",
        json.dumps(state_data, indent=2)
    )
else:
    # Fallback for contexts without direct artifact manager access
    context.set(f"{self.step_name}_conversation_state", state_data)
```

## Testing & Validation Steps

### Unit Tests
- [ ] Update all agent plugin tests to be async
- [ ] Verify no unawaited coroutine warnings
- [ ] Test artifact saving in both suspend and complete paths
- [ ] Test error handling in async operations

### Integration Tests
- [ ] Run full suspend/resume cycle
- [ ] Verify artifacts are properly saved
- [ ] Check no warnings in test output
- [ ] Validate concurrent execution scenarios

### Manual Testing Checklist
- [ ] Run agent plugin in a test pipeline
- [ ] Suspend and check artifacts exist
- [ ] Resume and verify state is loaded
- [ ] Complete and check final dialogue artifact

## Behavioral Contract
- The plugin MUST properly await all async operations
- All artifacts MUST be saved through the official PipelineContext API
- No direct access to internal attributes is allowed
- Error handling must not swallow exceptions

## Parent/Sub Tasks
- Parent Task: None
- Blocks: TASK-20250122-02 (CLI Resume Command)
- Related: TASK-20250623-02 (Remove Direct Artifact Manager Access)

## Cross-Task Validation
- Must work with PipelineContext's async API
- Must follow patterns established in other plugins
- Must not break existing suspend/resume functionality

## Implementation Details

### Files to Modify
```
src/plugins/core/agent/plugin.py (MODIFY - make methods async)
tests/unit/plugins/test_agent.py (MODIFY - update tests to async)
tests/integration/test_agent_plugin.py (MODIFY - update tests)
```

### Code Patterns to Follow

Look at other plugins for async patterns:
```bash
# Find examples of async plugin implementations
grep -r "async def run" src/plugins/
```

### Common Pitfalls to Avoid
- Don't forget to await in ALL paths (including error paths)
- Don't mix sync and async operations
- Don't use blocking I/O in async methods
- Always use try/finally for cleanup in async code

## Risk Assessment
**Technical Risks**: 
- Breaking existing functionality if async conversion is incomplete
- Performance impact if not properly implemented

**Mitigation**: 
- Comprehensive testing
- Review other async plugins for patterns
- Use asyncio debugging tools during development

## Notes
- This is a CRITICAL fix that blocks production usage
- Must be completed before CLI resume command can work properly
- Pay special attention to error paths and edge cases