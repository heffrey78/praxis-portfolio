# TASK-20250121-19 - MCP Resume Tool and Pipeline Status
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As an AI agent in a suspended pipeline
I want to call a resume tool when I've collected required information
So that the pipeline can continue execution with my collected data

## Acceptance Criteria
- [ ] Add resume_pipeline MCP tool that accepts task_id and collected data
- [ ] Add get_suspended_pipelines tool to list suspended tasks
- [ ] Add get_checkpoint_info tool to inspect checkpoint details
- [ ] Enhance get_pipeline_status to show suspension state
- [ ] Validate resume data before resuming pipeline
- [ ] Handle invalid task_id or checkpoint errors gracefully
- [ ] Support concurrent resume protection
- [ ] Update task status from suspended to running on resume
- [ ] Emit events for real-time status updates
- [ ] Create comprehensive test suite

## Gherkin Scenarios
```gherkin
Feature: MCP Pipeline Resume Tools

Scenario: Resume suspended pipeline
  Given a pipeline suspended with checkpoint_id
  When resume_pipeline is called with valid task_id and data
  Then the checkpoint is loaded
  And resume data is injected into context
  And pipeline execution resumes
  And task status changes to running

Scenario: List suspended pipelines
  Given multiple suspended pipelines exist
  When get_suspended_pipelines is called
  Then all suspended tasks are returned
  And each includes checkpoint_id and suspended steps
  And suspension reasons are included

Scenario: Get checkpoint information
  Given a checkpoint exists
  When get_checkpoint_info is called with checkpoint_id
  Then checkpoint details are returned
  And suspended steps are listed
  And required resume data schema is included

Scenario: Prevent concurrent resume
  Given a pipeline is already resuming
  When another resume attempt is made
  Then the second attempt fails
  And appropriate error message is returned

Scenario: Invalid resume data
  Given a suspended pipeline
  When resume is called with invalid data
  Then the resume fails with validation error
  And the pipeline remains suspended
```

## Testing & Validation Steps

### Unit Tests
- [ ] Resume tool with valid/invalid data
- [ ] Checkpoint info retrieval
- [ ] Suspended pipeline listing
- [ ] Concurrent resume prevention
- [ ] Status update verification
- [ ] Event emission

### Integration Tests
- [ ] Full suspend/resume cycle via MCP
- [ ] Multiple suspended pipelines
- [ ] Resume with complex data structures
- [ ] Integration with task manager
- [ ] Real-time status updates

### Manual Testing Checklist
- [ ] Call resume_pipeline from agent
- [ ] List suspended pipelines
- [ ] Inspect checkpoint details
- [ ] Test concurrent resume attempts
- [ ] Verify status updates in API/GraphQL
- [ ] Monitor event emissions

## Behavioral Contract

### MCP Tool Definitions
```python
@server.tool()
async def resume_pipeline(
    ctx: Context,
    task_id: str,
    collected_data: Dict[str, Any],
    checkpoint_id: Optional[str] = None
) -> Dict[str, Any]:
    """Resume a suspended pipeline with collected data.
    
    Args:
        task_id: ID of the suspended task
        collected_data: Data collected during suspension
        checkpoint_id: Optional specific checkpoint (uses latest if not provided)
        
    Returns:
        Dict with status and execution details
    """

@server.tool()
async def get_suspended_pipelines(
    ctx: Context,
    limit: int = 50
) -> List[Dict[str, Any]]:
    """Get list of currently suspended pipelines.
    
    Returns list of suspended tasks with:
    - task_id
    - pipeline_id
    - checkpoint_id
    - suspended_at
    - suspended_steps
    - suspension_reasons
    """

@server.tool()
async def get_checkpoint_info(
    ctx: Context,
    checkpoint_id: str
) -> Dict[str, Any]:
    """Get detailed information about a checkpoint.
    
    Returns:
    - checkpoint_id
    - task_id
    - pipeline_id
    - suspended_steps with required data schemas
    - checkpoint_time
    - expires_at
    """

# Enhanced existing tool
@server.tool()
async def get_pipeline_status(
    ctx: Context,
    task_id: str
) -> Dict[str, Any]:
    """Get pipeline execution status.
    
    Enhanced to include:
    - is_suspended: bool
    - checkpoint_id: Optional[str]
    - suspended_steps: List[str]
    - can_resume: bool
    """
```

### Resume Data Flow
1. Agent calls resume_pipeline with task_id and data
2. Tool loads checkpoint for task
3. Validates resume data structure
4. Checks for concurrent resume
5. Updates task status to "resuming"
6. Triggers pipeline executor with checkpoint
7. Returns execution status

### Event Emission
```python
# Events to emit for real-time updates
PipelineSuspendedEvent:
  - task_id
  - checkpoint_id
  - suspended_steps
  - timestamp

PipelineResumedEvent:
  - task_id
  - checkpoint_id
  - resumed_by
  - timestamp

PipelineResumeFailedEvent:
  - task_id
  - checkpoint_id
  - error_message
  - timestamp
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-18-agent-plugin
- Sub Tasks: None
- Dependencies:
  - TASK-20250121-16-checkpoint-manager-infrastructure
  - TASK-20250121-17-dag-executor-suspend-resume

## Cross-Task Validation
- Must coordinate with CheckpointManager for state access
- Must trigger DAGExecutor.resume_from_checkpoint
- Must update TaskManager status atomically
- Must work with agent plugin's resume needs
- Should emit events for UI consumption

## Implementation Details

### File Modifications
```
src/mcp/tools/
├── pipeline.py (MODIFY)
│   ├── Add resume_pipeline tool
│   ├── Add get_suspended_pipelines tool
│   ├── Enhance get_pipeline_status
│   └── Add checkpoint validation
└── checkpoint.py (NEW)
    └── Add get_checkpoint_info tool

src/core/
└── events.py (NEW)
    └── Define pipeline event types
```

### Resume Implementation
```python
async def resume_pipeline(ctx: Context, task_id: str, collected_data: Dict[str, Any]) -> Dict[str, Any]:
    praxis_ctx = ctx.request_context.lifespan_context
    container = praxis_ctx["container"]
    
    # Get services
    task_manager = container.get_task_manager()
    checkpoint_manager = container.get_checkpoint_manager()
    orchestrator = container.get_orchestrator()
    
    # Load checkpoint
    checkpoint = checkpoint_manager.load_checkpoint(task_id)
    if not checkpoint:
        raise ValueError(f"No valid checkpoint found for task {task_id}")
    
    # Check if already resuming
    if not checkpoint_manager.start_resume(checkpoint.checkpoint_id):
        raise RuntimeError("Pipeline is already being resumed")
    
    try:
        # Update task status
        task_manager.update_task_status(task_id, "resuming")
        
        # Prepare resume context
        context = PipelineContext(task_id, container.get_artifact_manager())
        
        # Inject resume data for each suspended step
        for step_name in checkpoint.suspended_at_steps:
            context[f"{step_name}_resume_data"] = collected_data
        
        # Resume execution
        await orchestrator.resume_from_checkpoint(
            context,
            checkpoint.checkpoint_id
        )
        
        return {
            "status": "resumed",
            "task_id": task_id,
            "checkpoint_id": checkpoint.checkpoint_id
        }
    finally:
        checkpoint_manager.complete_resume(checkpoint.checkpoint_id)
```

## Notes
- Consider adding resume data validation schemas
- Add metrics for resume success/failure rates
- Consider webhook notifications for status changes
- Future: Support partial resume (specific steps only)
- Consider adding checkpoint garbage collection tool