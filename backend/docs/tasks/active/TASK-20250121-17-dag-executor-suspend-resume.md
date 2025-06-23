# TASK-20250121-17 - DAG Executor Suspend/Resume Support
Status: ACTIVE
Priority: HIGH
Assignee: Claude
Created: 2025-01-21
Updated: 2025-01-23

## User Story
As a pipeline developer
I want pipelines to suspend execution when plugins request it
So that I can handle interactive workflows and wait for external events

## Acceptance Criteria
- [ ] Add PluginSuspendedException for plugins to request suspension
- [ ] Modify DAGExecutor to handle suspension requests
- [ ] Support multiple simultaneous suspended steps
- [ ] Create checkpoints when all parallel steps complete/suspend
- [ ] Implement resume_from_checkpoint method
- [ ] Skip already-completed steps during resume
- [ ] Handle loop state preservation across suspend/resume
- [ ] Maintain progress callback functionality
- [ ] Support both synchronous and async plugin execution
- [ ] Add PipelineSuspendedException for pipeline-level suspension

## Gherkin Scenarios
```gherkin
Feature: Pipeline Suspend and Resume

Scenario: Single step suspension
  Given a pipeline with a suspendable plugin
  When the plugin raises PluginSuspendedException
  Then the step is marked as suspended
  And a checkpoint is created
  And the pipeline execution pauses
  And the checkpoint ID is available

Scenario: Multiple parallel step suspension
  Given a pipeline with parallel suspendable steps
  When multiple steps request suspension
  Then all suspended steps are tracked
  And checkpoint is created when all parallel steps complete
  And resume requires data for all suspended steps

Scenario: Resume from checkpoint
  Given a suspended pipeline with checkpoint
  When resume is called with required data
  Then completed steps are skipped
  And suspended steps receive resume data
  And execution continues normally
  And checkpoint is marked as resumed

Scenario: Loop suspension and resume
  Given a pipeline with a loop containing suspendable step
  When suspension occurs mid-loop
  Then loop iteration state is preserved
  And resume continues from correct iteration
  And loop variables are restored
```

## Testing & Validation Steps

### Unit Tests
- [ ] PluginSuspendedException creation and handling
- [ ] Checkpoint creation during suspension
- [ ] Resume with various checkpoint states
- [ ] Skip completed steps logic
- [ ] Multiple suspended steps handling
- [ ] Loop state preservation

### Integration Tests
- [ ] Full suspend/resume cycle with real plugins
- [ ] Parallel step suspension scenarios
- [ ] Nested pipeline suspension
- [ ] Error handling during resume
- [ ] Progress callback during suspend/resume

### Manual Testing Checklist
- [ ] Suspend pipeline with interactive plugin
- [ ] Resume with valid/invalid data
- [ ] Test with complex DAG structures
- [ ] Verify loop state restoration
- [ ] Test concurrent execution scenarios
- [ ] Monitor resource usage during suspend

## Behavioral Contract

### Exception Classes
```python
class PluginSuspendedException(Exception):
    """Raised by plugins to request suspension."""
    def __init__(
        self, 
        message: str,
        suspend_info: Dict[str, Any],
        resume_schema: Optional[Dict[str, Any]] = None
    ):
        self.suspend_info = suspend_info
        self.resume_schema = resume_schema

class PipelineSuspendedException(Exception):
    """Raised when entire pipeline suspends."""
    def __init__(
        self,
        message: str,
        checkpoint_id: str,
        suspended_steps: List[str]
    ):
        self.checkpoint_id = checkpoint_id
        self.suspended_steps = suspended_steps
```

### DAGExecutor Modifications
```python
class DAGExecutor:
    async def resume_from_checkpoint(
        self,
        context: PipelineContext,
        steps: List[StepConfig],
        checkpoint_id: Optional[str] = None
    ) -> None:
        """Resume execution from checkpoint."""
        
    async def _execute_step(self, step: StepConfig, context: PipelineContext) -> None:
        """Modified to handle PluginSuspendedException."""
        
    async def _should_create_suspension_checkpoint(self) -> bool:
        """Determine if checkpoint should be created."""
        
    async def _all_parallel_steps_complete(self) -> bool:
        """Check if all parallel steps are done."""
```

### Resume Data Flow
1. Plugin raises PluginSuspendedException with suspend_info
2. DAGExecutor catches exception, marks step as suspended
3. When all parallel steps complete/suspend, create checkpoint
4. Raise PipelineSuspendedException with checkpoint_id
5. On resume, inject resume data as `{step_name}_resume_data` in context
6. Skip completed steps, execute suspended steps with resume data

## Parent/Sub Tasks
- Parent Task: TASK-20250121-16-checkpoint-manager-infrastructure
- Sub Tasks:
  - TASK-20250121-18-agent-plugin
  - TASK-20250121-19-mcp-resume-tool

## Cross-Task Validation
- Must integrate with CheckpointManager for state persistence
- Must maintain compatibility with existing plugins
- Progress callbacks must work during suspend/resume
- Must handle EnhancedContext for connections
- Loop execution strategy must preserve state

## Implementation Details

### Modified Files
```
src/core/
├── dag_executor.py (MODIFY)
│   ├── Add checkpoint_manager instance
│   ├── Add resume_from_checkpoint method
│   ├── Modify _execute_step for suspension
│   └── Add suspension checkpoint logic
├── dag_state.py (MODIFY)
│   ├── Add SUSPENDED status
│   ├── Add mark_suspended/mark_resumed methods
│   └── Add serialization methods
├── errors.py (MODIFY)
│   ├── Add PluginSuspendedException
│   └── Add PipelineSuspendedException
└── loop_execution_strategy.py (MODIFY)
    └── Ensure loop state is preserved
```

### Suspension Flow
```
1. Plugin execution
   ↓
2. PluginSuspendedException raised
   ↓
3. DAGExecutor catches, marks step suspended
   ↓
4. Check if checkpoint needed (all parallel done)
   ↓
5. Create checkpoint with all suspended steps
   ↓
6. Raise PipelineSuspendedException
   ↓
7. Caller handles suspension (CLI, API, etc.)
```

### Resume Flow
```
1. Load checkpoint
   ↓
2. Restore DAG state and context
   ↓
3. Mark suspended steps as resumed
   ↓
4. Inject resume data into context
   ↓
5. Skip completed steps
   ↓
6. Execute from suspension point
   ↓
7. Complete checkpoint on success
```

## Notes
- Backward compatibility is critical - existing plugins must work unchanged
- Consider adding progress callback for suspension events
- Resume data validation should happen at plugin level
- Multiple resume attempts must be prevented
- Consider telemetry for suspend/resume operations