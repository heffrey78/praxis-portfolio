# TASK-20250126-05 - Consolidate Suspension Handling Patterns
Status: BACKLOG
Priority: MEDIUM
Assignee: Unassigned
Created: 2025-01-26
Updated: 2025-01-26

## User Story
As a pipeline architect
I want a single, consistent pattern for handling pipeline suspension
So that the codebase is maintainable and new developers can easily understand the flow

## Acceptance Criteria
- Single suspension handling strategy (remove multiple paths)
- Clear separation of concerns between layers
- Consistent data flow for suspend/resume
- Simplified suspension detection logic
- Comprehensive documentation of the pattern
- No breaking changes to existing pipelines
- Performance not degraded

## Current Problems
1. Multiple suspension flags: `use_unified_executor`, `use_pipeline_runner`, generic `executor`
2. Suspension info stored inconsistently
3. Detection logic scattered across files
4. Unclear which pattern to use when
5. Complex branching in `_handle_agent_suspension`

## Gherkin Scenarios
```gherkin
Feature: Unified Suspension Handling

Scenario: All agent suspensions use same pattern
  Given any type of agent suspension
  When the suspension is detected
  Then the same handler processes it
  And suspension info follows standard schema
  And resume uses consistent data structure

Scenario: Suspension info is self-describing
  Given a suspended pipeline
  When loading the checkpoint
  Then the suspension type is clear from the data
  And the resume handler is deterministic
  And no flag checking is needed

Scenario: Legacy suspension patterns still work
  Given an old checkpoint with legacy format
  When resuming the pipeline
  Then it's automatically migrated to new format
  And execution continues normally
```

## Testing & Validation Steps

### Unit Tests
```python
# test_unified_suspension.py
class TestUnifiedSuspension:
    def test_suspension_info_schema(self):
        """Test all suspensions follow the schema."""
        suspension = SuspensionInfo(
            type=SuspensionType.INTERACTIVE_AGENT,
            handler="agent_executor",
            data={
                "executor_id": "exec-123",
                "session_id": "session-456",
                "agent_name": "Assistant"
            }
        )
        
        # Validate schema
        assert suspension.is_valid()
        assert suspension.get_handler() == "agent_executor"
    
    def test_legacy_migration(self):
        """Test old formats are migrated."""
        old_suspend_info = {
            "use_pipeline_runner": True,
            "session_id": "old-123"
        }
        
        new_info = migrate_suspension_info(old_suspend_info)
        assert new_info.type == SuspensionType.INTERACTIVE_AGENT
        assert new_info.handler == "agent_executor"
    
    async def test_single_handler_path(self):
        """Test all suspensions go through one handler."""
        with patch('handle_suspension') as mock_handler:
            # Various suspension types
            for suspension_type in SuspensionType:
                exception = PipelineSuspendedException(
                    suspend_info=create_suspend_info(suspension_type)
                )
                
                await handle_pipeline_suspension(exception)
                mock_handler.assert_called()
```

### Integration Tests
```python
async def test_suspension_consolidation():
    """Test that different agent modes use same suspension path."""
    pipelines = [
        "interactive-agent-test",
        "agent-single-turn",
        "agent-with-tools"
    ]
    
    for pipeline_id in pipelines:
        with pytest.raises(PipelineSuspendedException) as exc:
            await orchestrator.run_pipeline(pipeline_id, context)
        
        # All should have consistent structure
        assert exc.value.suspend_info.type == SuspensionType.INTERACTIVE_AGENT
        assert exc.value.suspend_info.handler == "agent_executor"
```

## Behavioral Contract

### SuspensionInfo Schema
```python
from enum import Enum
from typing import TypedDict, Literal, Union

class SuspensionType(Enum):
    """Types of pipeline suspension."""
    INTERACTIVE_AGENT = "interactive_agent"
    USER_INPUT = "user_input"
    EXTERNAL_CALLBACK = "external_callback"
    
class SuspensionInfo(TypedDict):
    """Standard suspension information."""
    type: SuspensionType
    handler: Literal["agent_executor", "user_input", "callback"]
    version: str  # Schema version for migration
    data: Dict[str, Any]  # Handler-specific data
    
class AgentSuspensionData(TypedDict):
    """Data specific to agent suspension."""
    executor_id: str
    session_id: str
    agent_name: str
    agent_config: Optional[Dict[str, Any]]
    tools_config: Optional[List[Dict[str, Any]]]
```

### Unified Handler Pattern
```python
class SuspensionHandler:
    """Unified handler for all suspension types."""
    
    async def handle_suspension(
        self,
        suspension: PipelineSuspendedException,
        context: ExecutionContext,
        pipeline_id: str
    ) -> Optional[Dict[str, Any]]:
        """Single entry point for all suspensions."""
        # Migrate old format if needed
        suspend_info = self._ensure_current_format(suspension.suspend_info)
        
        # Route to appropriate handler
        handler_map = {
            SuspensionType.INTERACTIVE_AGENT: self._handle_agent_suspension,
            SuspensionType.USER_INPUT: self._handle_user_input,
            SuspensionType.EXTERNAL_CALLBACK: self._handle_callback,
        }
        
        handler = handler_map.get(suspend_info.type)
        if not handler:
            raise ValueError(f"Unknown suspension type: {suspend_info.type}")
            
        return await handler(suspend_info, context, pipeline_id)
    
    def _ensure_current_format(self, suspend_info: Dict) -> SuspensionInfo:
        """Migrate old formats to current schema."""
        # Handle legacy flags
        if suspend_info.get("use_pipeline_runner"):
            return SuspensionInfo(
                type=SuspensionType.INTERACTIVE_AGENT,
                handler="agent_executor",
                version="2.0",
                data={
                    "executor_id": suspend_info.get("executor_id", ""),
                    "session_id": suspend_info.get("session_id", ""),
                    "agent_name": suspend_info.get("agent_name", "assistant")
                }
            )
        
        # Already in new format
        if "type" in suspend_info and "handler" in suspend_info:
            return SuspensionInfo(**suspend_info)
            
        # Unknown format
        raise ValueError(f"Cannot migrate suspension info: {suspend_info}")
```

### Plugin Integration
```python
# In agent plugin
async def run(self, context: ExecutionContext) -> AgentOutput:
    if config.mode == "interactive":
        # Create suspension with new format
        raise PluginSuspendedException(
            message=f"Interactive session: {config.agent_name}",
            suspend_info=SuspensionInfo(
                type=SuspensionType.INTERACTIVE_AGENT,
                handler="agent_executor",
                version="2.0",
                data={
                    "executor_id": executor_id,
                    "session_id": session_id,
                    "agent_name": config.agent_name,
                    "agent_config": config.dict(),
                }
            )
        )
```

## Implementation Steps

### Phase 1: Define New Schema
1. Create `src/core/suspension_types.py` with type definitions
2. Add `SuspensionInfo` and related types
3. Create migration utilities

### Phase 2: Update Core Components
1. Update `PipelineSuspendedException` to validate schema
2. Modify `InteractivePipelineExecutor` to use unified handler
3. Update agent plugin to use new suspension format

### Phase 3: Add Migration Layer
1. Create `migrate_suspension_info()` function
2. Add version detection
3. Handle all legacy formats

### Phase 4: Consolidate Handlers
1. Replace multiple handler methods with single entry point
2. Remove branching logic from `_handle_agent_suspension`
3. Simplify suspension detection

### Phase 5: Update Tests
1. Update all tests to use new format
2. Add migration tests
3. Verify backward compatibility

## Migration Guide

### For Existing Code
```python
# Old way (multiple flags)
if suspend_info.get('use_unified_executor'):
    return await self._handle_unified_executor_suspension(...)
elif suspend_info.get('use_pipeline_runner'):
    return await self._handle_pipeline_runner_suspension(...)

# New way (type-based)
handler = SuspensionHandler()
return await handler.handle_suspension(suspension, context, pipeline_id)
```

### For New Plugins
```python
# Always use the standardized format
suspend_info = SuspensionInfo(
    type=SuspensionType.INTERACTIVE_AGENT,
    handler="agent_executor",
    version="2.0",
    data={...}
)
```

## Parent/Sub Tasks
- Parent Task: None
- Sub Tasks:
  - Define suspension type schema
  - Implement migration utilities
  - Update all suspension points
  - Consolidate handler logic
- Dependencies: 
  - TASK-20250126-01 through TASK-20250126-04 (should be done first)

## Cross-Task Validation
- Must work with new ExecutionContext delegation
- Must integrate with AgentArtifactManager
- Type checking must pass
- Tests must cover all paths

## Deprecation Plan
1. Phase 1: Add new format support (backward compatible)
2. Phase 2: Migrate all internal usage
3. Phase 3: Add deprecation warnings for old format
4. Phase 4: Remove old format support (major version)

## Definition of Done
- [ ] Suspension type schema defined
- [ ] All suspensions use unified format
- [ ] Migration layer handles legacy formats
- [ ] Single handler processes all types
- [ ] No branching on suspension flags
- [ ] Tests cover all scenarios
- [ ] Documentation explains pattern
- [ ] Performance benchmarks show no regression
- [ ] Type checking passes
- [ ] Backward compatibility maintained