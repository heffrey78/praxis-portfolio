# TASK-20250623-05 - Implement CLI Resume Command
Status: BACKLOG
Priority: CRITICAL
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a pipeline user
I want to resume suspended pipelines from the command line
So that I can provide required input and continue execution

## Problem Statement
**Current Situation**: The suspend/resume infrastructure exists but there's NO CLI command to resume pipelines:
- Pipelines can suspend and create checkpoints
- But users have no way to resume them
- The feature is completely unusable without this command
- Users resort to workarounds or abandon suspended pipelines
- All the suspend/resume work is wasted without this interface

**Desired Outcome**: A simple, intuitive CLI command that allows users to resume suspended pipelines with required data.

**Impact of Not Solving**:
- **CRITICAL**: Entire suspend/resume feature is unusable
- Wasted development effort on infrastructure
- Users cannot complete interactive workflows
- Feature appears broken to users
- Blocks all interactive pipeline use cases

## User Context
**Primary User Persona**:
- Role: Data Engineer/Analyst
- Technical Level: Comfortable with CLI
- Use Frequency: Multiple times daily
- Key Pain Points: Cannot continue suspended work, loses progress

**Secondary Users**:
- DevOps teams automating workflows
- Support engineers helping users resume work
- CI/CD systems that need to handle suspensions

## Business Requirements
**Strategic Alignment**: Interactive pipelines are a key differentiator

**Success Metrics**:
- Quantitative: 100% of suspended pipelines can be resumed
- Quantitative: <5 seconds to resume a pipeline
- Quantitative: 95% success rate for resume operations
- Qualitative: Users find command intuitive

**ROI Justification**: 
- Enables entire class of interactive workflows
- Reduces manual intervention needs
- Unlocks value from suspend/resume investment

## Functional Requirements
**Core Functionality**:
1. List suspended pipelines
2. Show suspension details and required input
3. Accept resume data via multiple methods
4. Resume pipeline execution
5. Show clear progress and results

**User Journey**:
- Entry Point: Pipeline suspends, user notified
- Key Actions: List suspensions, provide data, resume
- Exit Point: Pipeline completes or suspends again

## Technical Context
**Integration Points**:
- CheckpointManager for loading state
- TaskManager for updating status
- DAGExecutor for resuming execution
- PipelineExecutor orchestration

**Data Requirements**:
- Checkpoint ID or task ID
- Resume data matching schema
- Authentication/authorization info

**Performance Expectations**: 
- Resume within 5 seconds
- Handle large resume data (>1MB)
- Support concurrent resumes

**Security Requirements**:
- Validate user has permission to resume
- Sanitize input data
- Prevent checkpoint tampering

## Constraints & Dependencies
**Technical Constraints**:
- Must work with existing CLI framework (Typer)
- Must handle async execution properly
- Must support multiple input methods

**Timeline**: URGENT - Feature is unusable without this

**Dependencies**:
- CheckpointManager must be working
- DAGExecutor resume functionality complete
- Task status tracking operational

**Resource Constraints**: 6-8 hours including testing

## Required Implementation

### Step 1: Add Resume Commands to CLI

Create new command group in `src/cli/commands/pipeline.py`:

```python
import typer
import json
from typing import Optional, Dict, Any
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm

# Add to pipeline command group
@pipeline_app.command()
def list_suspended(
    task_id: Optional[str] = typer.Option(None, "--task-id", "-t", help="Filter by task ID"),
    limit: int = typer.Option(10, "--limit", "-l", help="Maximum results to show"),
) -> None:
    """List suspended pipelines awaiting resume."""
    console = Console()
    
    try:
        # Get suspended tasks from TaskManager
        suspended_tasks = task_manager.get_suspended_tasks(
            task_id=task_id,
            limit=limit
        )
        
        if not suspended_tasks:
            console.print("[yellow]No suspended pipelines found.[/yellow]")
            return
        
        # Create table for display
        table = Table(title="Suspended Pipelines")
        table.add_column("Task ID", style="cyan")
        table.add_column("Pipeline", style="green")
        table.add_column("Suspended At", style="yellow")
        table.add_column("Step", style="blue")
        table.add_column("Reason", style="white")
        
        for task in suspended_tasks:
            checkpoint = checkpoint_manager.get_latest_checkpoint(task.id)
            if checkpoint:
                table.add_row(
                    task.id[:8],
                    task.pipeline_name,
                    task.suspended_at.strftime("%Y-%m-%d %H:%M"),
                    ", ".join(checkpoint.suspended_steps),
                    checkpoint.suspend_reasons.get(
                        checkpoint.suspended_steps[0], "Unknown"
                    )[:50]
                )
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Error listing suspended pipelines: {e}[/red]")
        raise typer.Exit(1)

@pipeline_app.command()
def show_suspension(
    task_id: str = typer.Argument(..., help="Task ID to show details for"),
) -> None:
    """Show details of a suspended pipeline."""
    console = Console()
    
    try:
        # Load checkpoint
        checkpoint = checkpoint_manager.get_latest_checkpoint(task_id)
        if not checkpoint:
            console.print(f"[red]No suspension found for task {task_id}[/red]")
            raise typer.Exit(1)
        
        # Display suspension details
        console.print(f"\n[bold]Suspension Details for Task {task_id[:8]}[/bold]")
        console.print(f"Pipeline: [green]{checkpoint.pipeline_name}[/green]")
        console.print(f"Suspended at: [yellow]{checkpoint.created_at}[/yellow]")
        console.print(f"Checkpoint ID: [cyan]{checkpoint.id[:8]}[/cyan]")
        
        # Show suspended steps and their requirements
        console.print("\n[bold]Suspended Steps:[/bold]")
        for step in checkpoint.suspended_steps:
            reason = checkpoint.suspend_reasons.get(step, "No reason provided")
            console.print(f"  • {step}: {reason}")
            
            # Show required input schema if available
            if step in checkpoint.resume_schemas:
                schema = checkpoint.resume_schemas[step]
                console.print(f"    Required input: {json.dumps(schema, indent=2)}")
        
        # Show example resume command
        console.print("\n[bold]To resume, run:[/bold]")
        console.print(f"  praxis pipeline resume {task_id} --data '<json_data>'")
        console.print(f"  praxis pipeline resume {task_id} --interactive")
        console.print(f"  praxis pipeline resume {task_id} --file resume_data.json")
        
    except Exception as e:
        console.print(f"[red]Error showing suspension details: {e}[/red]")
        raise typer.Exit(1)

@pipeline_app.command()
def resume(
    task_id: str = typer.Argument(..., help="Task ID to resume"),
    checkpoint_id: Optional[str] = typer.Option(
        None, "--checkpoint", "-c", help="Specific checkpoint ID"
    ),
    data: Optional[str] = typer.Option(
        None, "--data", "-d", help="Resume data as JSON string"
    ),
    file: Optional[Path] = typer.Option(
        None, "--file", "-f", help="Read resume data from JSON file"
    ),
    interactive: bool = typer.Option(
        False, "--interactive", "-i", help="Enter data interactively"
    ),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip confirmation prompts"
    ),
) -> None:
    """Resume a suspended pipeline with required data."""
    console = Console()
    
    try:
        # Load checkpoint
        checkpoint = checkpoint_manager.load_checkpoint(task_id, checkpoint_id)
        if not checkpoint:
            console.print(f"[red]No checkpoint found for task {task_id}[/red]")
            raise typer.Exit(1)
        
        # Check if already resumed
        if checkpoint.status == "resumed":
            console.print("[yellow]This checkpoint has already been resumed.[/yellow]")
            raise typer.Exit(1)
        
        # Get resume data from various sources
        resume_data = {}
        
        if data:
            # Parse JSON from command line
            try:
                resume_data = json.loads(data)
            except json.JSONDecodeError as e:
                console.print(f"[red]Invalid JSON data: {e}[/red]")
                raise typer.Exit(1)
                
        elif file:
            # Read from file
            try:
                with open(file, 'r') as f:
                    resume_data = json.load(f)
            except Exception as e:
                console.print(f"[red]Error reading file: {e}[/red]")
                raise typer.Exit(1)
                
        elif interactive:
            # Interactive mode
            console.print("\n[bold]Enter resume data for each suspended step:[/bold]")
            
            for step in checkpoint.suspended_steps:
                console.print(f"\n[cyan]Step: {step}[/cyan]")
                reason = checkpoint.suspend_reasons.get(step, "")
                if reason:
                    console.print(f"Reason: {reason}")
                
                schema = checkpoint.resume_schemas.get(step, {})
                if schema:
                    console.print(f"Schema: {json.dumps(schema, indent=2)}")
                
                # Collect input based on schema
                step_data = collect_interactive_input(console, step, schema)
                resume_data[step] = step_data
        else:
            console.print("[red]No resume data provided. Use --data, --file, or --interactive[/red]")
            raise typer.Exit(1)
        
        # Validate resume data
        validation_errors = validate_resume_data(checkpoint, resume_data)
        if validation_errors:
            console.print("[red]Validation errors:[/red]")
            for error in validation_errors:
                console.print(f"  • {error}")
            raise typer.Exit(1)
        
        # Show summary and confirm
        if not yes:
            console.print("\n[bold]Resume Summary:[/bold]")
            console.print(f"Task ID: [cyan]{task_id[:8]}[/cyan]")
            console.print(f"Pipeline: [green]{checkpoint.pipeline_name}[/green]")
            console.print(f"Checkpoint: [yellow]{checkpoint.id[:8]}[/yellow]")
            console.print("Resume data:")
            console.print(json.dumps(resume_data, indent=2))
            
            if not Confirm.ask("\nProceed with resume?"):
                console.print("[yellow]Resume cancelled.[/yellow]")
                raise typer.Exit(0)
        
        # Execute resume
        console.print("\n[bold]Resuming pipeline...[/bold]")
        
        # Create progress tracking
        with console.status("[bold green]Resuming execution...") as status:
            # Start resume
            try:
                # Mark checkpoint as resuming (prevents concurrent resume)
                if not checkpoint_manager.start_resume(checkpoint.id):
                    console.print("[red]Another resume is already in progress.[/red]")
                    raise typer.Exit(1)
                
                # Create new context with resume data
                context = PipelineContext(
                    task_id=task_id,
                    pipeline_id=checkpoint.pipeline_id,
                    __resume_data__=resume_data,
                    __checkpoint_id__=checkpoint.id
                )
                
                # Load pipeline definition
                pipeline_config = load_pipeline_config(checkpoint.pipeline_name)
                
                # Create executor and resume
                executor = PipelineExecutor(
                    dag_executor=dag_executor,
                    checkpoint_manager=checkpoint_manager
                )
                
                # Resume execution
                result = await executor.resume_pipeline(
                    pipeline_config=pipeline_config,
                    context=context,
                    checkpoint=checkpoint,
                    progress_callback=lambda msg: status.update(msg)
                )
                
                # Mark checkpoint as completed
                checkpoint_manager.complete_resume(checkpoint.id)
                
                # Show results
                if result.status == "completed":
                    console.print("\n[green]✓ Pipeline completed successfully![/green]")
                    display_pipeline_results(console, result)
                elif result.status == "suspended":
                    console.print("\n[yellow]Pipeline suspended again.[/yellow]")
                    console.print(f"New checkpoint: {result.checkpoint_id}")
                    console.print("Run 'praxis pipeline show-suspension' for details.")
                else:
                    console.print(f"\n[red]Pipeline ended with status: {result.status}[/red]")
                    
            except Exception as e:
                console.print(f"\n[red]Resume failed: {e}[/red]")
                logger.exception("Pipeline resume failed")
                raise typer.Exit(1)
                
    except typer.Exit:
        raise
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        logger.exception("Unexpected error in resume command")
        raise typer.Exit(1)
```

### Step 2: Implement Helper Functions

Add supporting functions:

```python
def collect_interactive_input(
    console: Console, 
    step: str, 
    schema: Dict[str, Any]
) -> Dict[str, Any]:
    """Collect input interactively based on schema."""
    result = {}
    
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    
    for field, field_schema in properties.items():
        field_type = field_schema.get("type", "string")
        description = field_schema.get("description", "")
        
        # Build prompt
        prompt = f"{field}"
        if description:
            prompt += f" ({description})"
        if field in required:
            prompt += " [required]"
        
        # Get input based on type
        if field_type == "boolean":
            value = Confirm.ask(prompt, default=False)
        elif field_type == "integer":
            while True:
                raw = Prompt.ask(prompt)
                try:
                    value = int(raw)
                    break
                except ValueError:
                    console.print("[red]Please enter a valid integer.[/red]")
        elif field_type == "number":
            while True:
                raw = Prompt.ask(prompt)
                try:
                    value = float(raw)
                    break
                except ValueError:
                    console.print("[red]Please enter a valid number.[/red]")
        else:  # string or unknown
            value = Prompt.ask(prompt)
            
        result[field] = value
    
    return result

def validate_resume_data(
    checkpoint: PipelineCheckpoint,
    resume_data: Dict[str, Any]
) -> List[str]:
    """Validate resume data against checkpoint requirements."""
    errors = []
    
    # Check all suspended steps have data
    for step in checkpoint.suspended_steps:
        if step not in resume_data:
            errors.append(f"Missing resume data for step '{step}'")
            continue
            
        # Validate against schema if available
        if step in checkpoint.resume_schemas:
            schema = checkpoint.resume_schemas[step]
            step_errors = validate_against_schema(
                resume_data[step], 
                schema, 
                f"step '{step}'"
            )
            errors.extend(step_errors)
    
    # Check for extra data
    extra_steps = set(resume_data.keys()) - set(checkpoint.suspended_steps)
    if extra_steps:
        errors.append(
            f"Resume data provided for non-suspended steps: {', '.join(extra_steps)}"
        )
    
    return errors

def validate_against_schema(
    data: Any, 
    schema: Dict[str, Any], 
    context: str
) -> List[str]:
    """Basic JSON schema validation."""
    errors = []
    
    # Check type
    expected_type = schema.get("type")
    if expected_type == "object" and not isinstance(data, dict):
        errors.append(f"{context}: expected object, got {type(data).__name__}")
        return errors
    
    # Check required fields
    if expected_type == "object":
        required = schema.get("required", [])
        properties = schema.get("properties", {})
        
        for field in required:
            if field not in data:
                errors.append(f"{context}: missing required field '{field}'")
        
        # Validate field types
        for field, value in data.items():
            if field in properties:
                field_schema = properties[field]
                field_type = field_schema.get("type")
                
                if field_type == "string" and not isinstance(value, str):
                    errors.append(
                        f"{context}.{field}: expected string, got {type(value).__name__}"
                    )
                elif field_type == "integer" and not isinstance(value, int):
                    errors.append(
                        f"{context}.{field}: expected integer, got {type(value).__name__}"
                    )
                # Add more type checks as needed
    
    return errors
```

### Step 3: Integration with Existing CLI

Update main CLI entry point:

```python
# In src/cli/main.py

# Import resume commands
from src.cli.commands.pipeline import resume, list_suspended, show_suspension

# Ensure commands are registered
# (They should auto-register if using Typer app groups)
```

### Step 4: Add Progress Tracking

Implement progress display during resume:

```python
def create_progress_callback(console: Console):
    """Create a progress callback for pipeline execution."""
    progress_bar = None
    
    def callback(message: str, progress: float = None):
        nonlocal progress_bar
        
        if progress is not None:
            if progress_bar is None:
                progress_bar = console.progress()
                progress_bar.start()
            
            task = progress_bar.tasks[0] if progress_bar.tasks else None
            if task:
                progress_bar.update(task, completed=int(progress * 100))
        
        console.print(f"[dim]{message}[/dim]")
    
    return callback
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test resume command parsing
- [ ] Test data validation logic
- [ ] Test interactive input collection
- [ ] Test error handling paths
- [ ] Test progress tracking

### Integration Tests
- [ ] Full suspend/resume cycle via CLI
- [ ] Test with various input methods
- [ ] Test concurrent resume prevention
- [ ] Test invalid checkpoint handling
- [ ] Test permission checking

### CLI Testing Script
```bash
# Test listing suspended pipelines
praxis pipeline list-suspended
praxis pipeline list-suspended --task-id abc123

# Test showing suspension details
praxis pipeline show-suspension abc123

# Test resume with different input methods
praxis pipeline resume abc123 --data '{"agent": {"answer": "Yes"}}'
praxis pipeline resume abc123 --file resume_data.json
praxis pipeline resume abc123 --interactive

# Test error cases
praxis pipeline resume invalid_id
praxis pipeline resume abc123 --data 'invalid json'
```

### Manual Testing Checklist
- [ ] Suspend a pipeline and list it
- [ ] View suspension details
- [ ] Resume with valid data
- [ ] Try to resume twice (should fail)
- [ ] Resume with invalid data (should show errors)
- [ ] Test interactive mode with various schemas
- [ ] Verify pipeline completes after resume

## Behavioral Contract
- CLI MUST provide clear feedback at every step
- Resume MUST be atomic (succeed or fail completely)
- Concurrent resumes MUST be prevented
- Invalid input MUST show helpful error messages
- Progress MUST be shown during execution
- Command MUST handle large resume data

## Parent/Sub Tasks
- Parent Task: Suspend/Resume Feature
- Depends on: All infrastructure tasks
- Blocks: User adoption of suspend/resume
- Related: API resume endpoints, MCP tools

## Cross-Task Validation
- Must work with CheckpointManager
- Must integrate with DAGExecutor resume
- Must update TaskManager status correctly
- Must handle all suspension scenarios
- Should provide consistent UX with other commands

## Implementation Details

### Files to Create/Modify
```
src/cli/commands/
├── pipeline.py (MODIFY - add resume commands)
└── __init__.py (ENSURE exports)

src/cli/
├── main.py (VERIFY registration)
└── utils.py (ADD - helper functions)

tests/cli/
└── test_resume_commands.py (NEW - CLI tests)
```

### Command Structure
```
praxis pipeline
├── run [existing]
├── list [existing]
├── list-suspended [NEW]
├── show-suspension [NEW] 
└── resume [NEW]
```

### Example Usage Scenarios

**Scenario 1: Simple Resume**
```bash
$ praxis pipeline list-suspended
┏━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Task ID  ┃ Pipeline   ┃ Suspended At   ┃ Step  ┃ Reason           ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ abc12345 │ survey_bot │ 2025-01-23 14:30 │ agent │ Agent question:  │
└──────────┴────────────┴────────────────┴───────┴──────────────────┘

$ praxis pipeline resume abc12345 --data '{"agent": {"answer": "John Doe"}}'
Resuming pipeline...
✓ Pipeline completed successfully!
```

**Scenario 2: Interactive Resume**
```bash
$ praxis pipeline resume abc12345 --interactive

Enter resume data for each suspended step:

Step: agent
Reason: Agent question: What is your name?
Schema: {
  "type": "object",
  "properties": {
    "answer": {"type": "string", "description": "Your response"}
  },
  "required": ["answer"]
}

answer (Your response) [required]: John Doe

Resume Summary:
Task ID: abc12345
Pipeline: survey_bot
Checkpoint: def67890
Resume data:
{
  "agent": {
    "answer": "John Doe"
  }
}

Proceed with resume? [y/N]: y

Resuming pipeline...
✓ Pipeline completed successfully!
```

## Risk Assessment
**Technical Risks**:
- Complex async handling in CLI
- Large resume data handling
- Concurrent resume attempts

**Mitigation**:
- Use proper async patterns
- Stream large data
- Implement locking mechanism

## Notes
- This is THE most critical missing piece
- Without this, suspend/resume is unusable
- Keep the UX simple and intuitive
- Provide helpful error messages
- Consider adding shell completion

## Future Enhancements
- Add resume history tracking
- Support resume templates
- Add batch resume for multiple tasks
- Integrate with notification system
- Add resume scheduling