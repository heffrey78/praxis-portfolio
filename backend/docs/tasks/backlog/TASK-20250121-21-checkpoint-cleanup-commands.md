# TASK-20250121-21 - Checkpoint and Cleanup Commands
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a pipeline administrator
I want commands to manage suspended pipelines and checkpoints
So that I can clean up orphaned executions and inspect system state

## Acceptance Criteria
- [ ] Add `praxis checkpoint list` command to show all checkpoints
- [ ] Add `praxis checkpoint inspect <id>` to view checkpoint details
- [ ] Add `praxis checkpoint delete <id>` to remove specific checkpoint
- [ ] Add `praxis checkpoint cleanup` to remove expired checkpoints
- [ ] Add `praxis pipeline abort <task_id>` to abort suspended pipeline
- [ ] Add `praxis pipeline resume <task_id>` for manual resume
- [ ] Support filtering and sorting in list commands
- [ ] Add --force flag for destructive operations
- [ ] Provide JSON output format option
- [ ] Add dry-run mode for cleanup commands

## Gherkin Scenarios
```gherkin
Feature: Checkpoint Management Commands

Scenario: List all checkpoints
  Given multiple checkpoints exist
  When I run "praxis checkpoint list"
  Then I see a table of checkpoints
  And each shows task_id, pipeline, status, created time
  And expired checkpoints are marked

Scenario: Inspect checkpoint details
  Given a checkpoint exists
  When I run "praxis checkpoint inspect <checkpoint_id>"
  Then I see detailed checkpoint information
  And suspended steps are listed
  And checkpoint size is shown
  And expiration time is displayed

Scenario: Clean up expired checkpoints
  Given expired and active checkpoints exist
  When I run "praxis checkpoint cleanup"
  Then only expired checkpoints are removed
  And a summary of cleaned checkpoints is shown
  And active checkpoints remain

Scenario: Abort suspended pipeline
  Given a suspended pipeline
  When I run "praxis pipeline abort <task_id>"
  Then the pipeline is marked as failed
  And the checkpoint is preserved
  And appropriate message is shown
```

## Testing & Validation Steps

### Unit Tests
- [ ] Command parsing and validation
- [ ] Checkpoint filtering logic
- [ ] Cleanup selection criteria
- [ ] Abort operation safety
- [ ] JSON output formatting
- [ ] Dry-run mode

### Integration Tests
- [ ] List with various checkpoint states
- [ ] Cleanup with mixed checkpoints
- [ ] Abort with active pipelines
- [ ] Concurrent command execution
- [ ] Large checkpoint handling

### Manual Testing Checklist
- [ ] List checkpoints with filters
- [ ] Inspect valid/invalid checkpoint IDs
- [ ] Cleanup with --dry-run first
- [ ] Abort suspended pipeline
- [ ] Test JSON output format
- [ ] Verify force flags work
- [ ] Test with no checkpoints

## Behavioral Contract

### CLI Commands
```python
# List checkpoints
@app.command()
def list(
    state: Optional[str] = typer.Option(None, help="Filter by state: active, suspended, expired"),
    pipeline: Optional[str] = typer.Option(None, help="Filter by pipeline ID"),
    limit: int = typer.Option(50, help="Maximum results"),
    sort: str = typer.Option("created", help="Sort by: created, size, expires"),
    format: str = typer.Option("table", help="Output format: table, json")
):
    """List all checkpoints."""

# Inspect checkpoint
@app.command()
def inspect(
    checkpoint_id: str = typer.Argument(..., help="Checkpoint ID to inspect"),
    format: str = typer.Option("table", help="Output format: table, json")
):
    """Show detailed checkpoint information."""

# Delete checkpoint
@app.command()
def delete(
    checkpoint_id: str = typer.Argument(..., help="Checkpoint ID to delete"),
    force: bool = typer.Option(False, "--force", help="Skip confirmation")
):
    """Delete a specific checkpoint."""

# Cleanup expired
@app.command()
def cleanup(
    older_than_days: int = typer.Option(7, help="Remove checkpoints older than N days"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be deleted"),
    force: bool = typer.Option(False, "--force", help="Skip confirmation")
):
    """Remove expired checkpoints."""

# Abort pipeline
@app.command()
def abort(
    task_id: str = typer.Argument(..., help="Task ID to abort"),
    reason: str = typer.Option("User requested abort", help="Abort reason"),
    force: bool = typer.Option(False, "--force", help="Skip confirmation")
):
    """Abort a suspended pipeline."""

# Resume pipeline (manual)
@app.command()
def resume(
    task_id: str = typer.Argument(..., help="Task ID to resume"),
    data_file: Optional[str] = typer.Option(None, help="JSON file with resume data"),
    interactive: bool = typer.Option(False, "--interactive", help="Enter data interactively")
):
    """Manually resume a suspended pipeline."""
```

### Display Formats

**Table Format:**
```
Checkpoints (3 total, 1 expired)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 ID          Pipeline            Status      Created         Expires      Size
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 abc123...   interview-flow      suspended   2 hours ago     in 6 days    2.4 MB
 def456...   data-processor      active      1 day ago       in 5 days    156 KB
 ghi789...   old-pipeline        expired     8 days ago      1 day ago    512 KB
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

**JSON Format:**
```json
{
  "checkpoints": [
    {
      "checkpoint_id": "abc123...",
      "task_id": "task_xyz",
      "pipeline_id": "interview-flow",
      "status": "suspended",
      "created_at": "2024-01-21T10:00:00Z",
      "expires_at": "2024-01-28T10:00:00Z",
      "size_bytes": 2516582,
      "suspended_steps": ["agent_interview"]
    }
  ],
  "total": 3,
  "expired": 1
}
```

### Cleanup Logic
```python
def cleanup_checkpoints(older_than_days: int, dry_run: bool) -> CleanupResult:
    """Clean up expired checkpoints."""
    
    # Find checkpoints to remove
    to_remove = []
    cutoff_date = datetime.now() - timedelta(days=older_than_days)
    
    for checkpoint in checkpoint_manager.list_checkpoints():
        if checkpoint.expires_at < datetime.now() or checkpoint.created_at < cutoff_date:
            to_remove.append(checkpoint)
    
    if dry_run:
        return CleanupResult(
            would_remove=to_remove,
            removed=[],
            space_freed=sum(c.size_bytes for c in to_remove)
        )
    
    # Actually remove
    for checkpoint in to_remove:
        checkpoint_manager.delete_checkpoint(checkpoint.checkpoint_id)
    
    return CleanupResult(
        would_remove=[],
        removed=to_remove,
        space_freed=sum(c.size_bytes for c in to_remove)
    )
```

## Parent/Sub Tasks
- Parent Task: None (administrative tooling)
- Dependencies:
  - TASK-20250121-16-checkpoint-manager-infrastructure
  - TASK-20250121-19-mcp-resume-tool

## Cross-Task Validation
- Must use CheckpointManager for all operations
- Must update TaskManager when aborting
- Must respect checkpoint locks
- Should emit events for monitoring
- Must handle concurrent operations safely

## Implementation Details

### File Structure
```
src/cli/
├── checkpoint.py (NEW)
│   ├── Checkpoint command group
│   ├── List, inspect, delete, cleanup
│   └── Display utilities
└── main.py (MODIFY)
    └── Add checkpoint command group

src/core/
└── checkpoint_manager.py (MODIFY)
    ├── Add list_checkpoints method
    ├── Add delete_checkpoint method
    └── Add cleanup methods
```

### Safety Measures
1. Always require confirmation for destructive operations
2. Show preview of what will be affected
3. Support --force flag to skip confirmation
4. Never delete checkpoints for running pipelines
5. Preserve checkpoints for failed pipelines

## Notes
- Consider adding export/import for checkpoint backup
- Add metrics for checkpoint usage
- Consider S3/cloud storage in future
- Add checkpoint compression option
- Consider audit log for deletions