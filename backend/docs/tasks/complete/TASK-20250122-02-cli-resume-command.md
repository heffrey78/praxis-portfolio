# TASK-20250122-02 - CLI Resume Command Implementation
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-22
Updated: 2025-01-22

## User Story
As a CLI user
I want to resume a suspended pipeline with data
So that I can continue interactive workflows from the command line

## Acceptance Criteria
- [ ] Add `praxis pipeline resume` command to CLI
- [ ] Accept task-id and optional checkpoint-id parameters
- [ ] Support resume data via JSON file or stdin
- [ ] Validate resume data against schema if provided
- [ ] Show clear error messages for invalid inputs
- [ ] Display suspension info before prompting for data
- [ ] Update progress display to show SUSPENDED status
- [ ] Exit with code 0 on successful suspension
- [ ] Create comprehensive test coverage

## Gherkin Scenarios
```gherkin
Feature: Pipeline Resume Command

Scenario: Resume with JSON file
  Given a suspended pipeline with checkpoint "abc123"
  And a resume data file "resume.json" with {"answer": "John Doe"}
  When I run "praxis pipeline resume --task-id X --data resume.json"
  Then the pipeline resumes from checkpoint
  And the resume data is injected into context
  And execution continues from suspension point

Scenario: Resume with stdin input
  Given a suspended pipeline asking for user's name
  When I run "praxis pipeline resume --task-id X"
  Then I see the suspension message "Agent question: What is your name?"
  And I am prompted to enter data
  When I enter "John Doe"
  Then the pipeline resumes with that answer

Scenario: Resume with invalid data
  Given a suspended pipeline expecting {"answer": "string"}
  When I provide resume data {"answer": 123}
  Then I see validation error "answer must be string"
  And the resume command fails
  And the pipeline remains suspended

Scenario: Show suspension info
  Given a suspended pipeline
  When I run "praxis pipeline resume --task-id X --info"
  Then I see the suspension details
  And the expected resume schema
  And the checkpoint ID
```

## Testing & Validation Steps

### Unit Tests
- [ ] Command parsing and validation
- [ ] Resume data loading from file
- [ ] Resume data parsing from stdin
- [ ] Schema validation logic
- [ ] Error message formatting
- [ ] Task/checkpoint lookup

### Integration Tests
- [ ] Full resume flow with real pipeline
- [ ] Multiple suspension points
- [ ] Invalid checkpoint handling
- [ ] Concurrent resume prevention
- [ ] Progress display updates

### Manual Testing Checklist
- [ ] Resume with file input
- [ ] Resume with interactive input
- [ ] Resume with piped input
- [ ] Try invalid task ID
- [ ] Try expired checkpoint
- [ ] Verify error messages clear

## Behavioral Contract

### CLI Command Interface
```python
@app.command()
def resume(
    task_id: str = typer.Argument(..., help="Task ID to resume"),
    checkpoint_id: Optional[str] = typer.Option(None, "--checkpoint", "-c", help="Specific checkpoint ID"),
    data_file: Optional[Path] = typer.Option(None, "--data", "-d", help="JSON file with resume data"),
    info_only: bool = typer.Option(False, "--info", "-i", help="Show suspension info without resuming"),
    interactive: bool = typer.Option(True, "--interactive/--no-interactive", help="Interactive mode for data input")
):
    """Resume a suspended pipeline execution."""
    try:
        # Load checkpoint
        checkpoint = checkpoint_manager.load_checkpoint(task_id, checkpoint_id)
        if not checkpoint:
            print(f"Error: No checkpoint found for task {task_id}")
            raise typer.Exit(1)
        
        # Show info if requested
        if info_only:
            display_checkpoint_info(checkpoint)
            return
        
        # Get resume data
        resume_data = get_resume_data(checkpoint, data_file, interactive)
        
        # Resume execution
        asyncio.run(resume_pipeline(checkpoint, resume_data))
        
    except PipelineStillRunningError:
        print("Error: Pipeline is already being resumed")
        raise typer.Exit(1)
```

### Resume Data Collection
```python
def get_resume_data(
    checkpoint: PipelineCheckpoint,
    data_file: Optional[Path],
    interactive: bool
) -> Dict[str, Dict[str, Any]]:
    """Collect resume data for all suspended steps."""
    resume_data = {}
    
    # Load from file if provided
    if data_file:
        with open(data_file) as f:
            file_data = json.load(f)
            # Validate against schemas
            validate_resume_data(file_data, checkpoint.suspend_schemas)
            return file_data
    
    # Interactive collection
    if interactive and sys.stdin.isatty():
        for step_name, suspend_info in checkpoint.suspended_steps.items():
            print(f"\n{suspend_info.get('message', f'Step {step_name} needs input:')}")
            
            schema = checkpoint.suspend_schemas.get(step_name, {})
            if schema:
                print(f"Expected format: {json.dumps(schema, indent=2)}")
            
            # Collect input based on schema
            step_data = collect_step_input(step_name, schema)
            resume_data[step_name] = step_data
    
    else:
        # Read from stdin
        resume_data = json.load(sys.stdin)
        validate_resume_data(resume_data, checkpoint.suspend_schemas)
    
    return resume_data
```

### Progress Display Updates
```python
def print_step_progress(progress: StepProgress):
    """Enhanced progress display with SUSPENDED state."""
    for step_name, status in progress.steps.items():
        icon = {
            "pending": "⏳",
            "running": "🔄",
            "completed": "✅",
            "failed": "❌",
            "skipped": "⏭️",
            "suspended": "⏸️"  # New status
        }.get(status.status, "❓")
        
        print(f"{icon} {step_name}: {status.status}")
```

### Pipeline Executor Updates
```python
async def execute(self, pipeline_id: str, params: Dict[str, Any]) -> str:
    """Execute pipeline with suspension handling."""
    try:
        result = await self._execute_async(pipeline_id, params)
        return result
    except PipelineSuspendedException as e:
        # Print suspension info
        print(f"\n⏸️ Pipeline suspended: {e.message}")
        print(f"Checkpoint ID: {e.checkpoint_id}")
        print(f"\nTo resume, run:")
        print(f"  praxis pipeline resume {task_id}")
        
        # Exit cleanly with code 0
        raise typer.Exit(0)
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-17-dag-executor-suspend-resume
- Depends on: TASK-20250121-16-checkpoint-manager-infrastructure
- Sub Tasks: None

## Cross-Task Validation
- Must work with CheckpointManager load/start_resume/complete_resume
- Must handle PipelineSuspendedException from executor
- Must validate against suspend_schemas from checkpoint
- Must inject resume data in format expected by DAGExecutor
- Progress display must show new SUSPENDED status

## Implementation Details

### File Changes
```
src/cli/
├── pipeline.py (MODIFY - add resume command)
├── utils.py (ADD - resume data collection helpers)
└── progress.py (MODIFY - add SUSPENDED status display)

src/core/
├── errors.py (MODIFY - ensure PipelineSuspendedException handled)
└── task_manager.py (MODIFY - add SUSPENDED to StepStatus enum)
```

### Error Handling
- Invalid task ID: Clear error message
- Missing checkpoint: Suggest checking task status
- Invalid resume data: Show schema and validation errors
- Already resuming: Prevent concurrent resume
- Expired checkpoint: Inform user and suggest re-run

### User Experience
- Show suspension reason clearly
- Display expected data format
- Provide examples for complex schemas
- Allow editing JSON in interactive mode
- Support both single and multi-step suspension

## Notes
- Consider adding --json flag for structured output
- Future: Web UI will need similar resume functionality
- Consider resume data templates for common patterns
- May want to save resume attempts for audit 