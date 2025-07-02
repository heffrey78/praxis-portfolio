# TASK-20250623-08 - Create User Documentation for Suspend/Resume
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-06-23
Updated: 2025-06-23

## User Story
As a pipeline user
I want comprehensive documentation on suspend/resume functionality
So that I can effectively use interactive pipelines in my workflows

## Problem Statement
**Current Situation**: No user documentation exists for suspend/resume:
- Users don't know the feature exists
- No examples of how to use it
- No troubleshooting guide
- No best practices documented
- API reference incomplete
- No migration guide from old patterns

**Desired Outcome**: Complete, user-friendly documentation that enables users to successfully implement and use suspend/resume functionality.

**Impact of Not Solving**:
- Feature adoption fails
- Support burden increases dramatically
- Users implement incorrectly
- Feature appears broken
- Wasted development effort
- Negative user perception

## User Context
**Primary User Persona**:
- Role: Data Engineer/Pipeline Developer
- Technical Level: Intermediate Python
- Use Frequency: Building new pipelines
- Key Pain Points: Unclear how to implement interactive workflows

**Secondary Users**:
- DevOps teams deploying pipelines
- Support engineers helping users
- New developers learning the system
- Architects designing workflows

## Business Requirements
**Strategic Alignment**: Documentation drives feature adoption

**Success Metrics**:
- Quantitative: 80% of users successfully implement on first try
- Quantitative: 60% reduction in support tickets
- Quantitative: 90% find documentation helpful
- Qualitative: Users feel confident using the feature

**ROI Justification**:
- Reduces support costs by 70%
- Accelerates adoption by 10x
- Prevents incorrect implementations
- Builds user trust

## Functional Requirements
**Core Documentation**:
1. Conceptual overview
2. Quick start guide
3. Detailed how-to guides
4. API reference
5. Troubleshooting section
6. Best practices
7. Example pipelines

**Documentation Journey**:
- Entry Point: User needs interactive pipeline
- Key Actions: Find docs, understand concept, implement
- Exit Point: Successfully running pipeline

## Technical Context
**Documentation Needs**:
- Plugin implementation guide
- CLI command reference
- Configuration examples
- Error message explanations
- Architecture diagrams

**Format Requirements**:
- Markdown for easy maintenance
- Code examples that work
- Diagrams for complex concepts
- Searchable content
- Version-specific information

**Publishing Requirements**:
- Integrated with main docs
- Available offline
- Mobile-friendly
- Printable format

**Quality Requirements**:
- Technically accurate
- Grammar and spell-checked
- Peer reviewed
- Tested examples

## Constraints & Dependencies
**Technical Constraints**:
- Must follow project doc standards
- Compatible with doc generator
- Markdown formatting limits

**Timeline**: Required before feature announcement

**Dependencies**:
- All implementation complete
- CLI commands finalized
- API stable

**Resource Constraints**: 8-10 hours writing time

## Documentation Structure

### 1. Conceptual Overview
```markdown
# docs/guides/suspend-resume-overview.md

# Suspend/Resume in Praxis Pipelines

## What is Suspend/Resume?

Suspend/Resume enables pipelines to pause execution, wait for external input 
or events, and then continue from where they left off. This is essential for:

- Interactive workflows requiring user input
- Waiting for external system responses  
- Human-in-the-loop decision points
- Long-running processes with checkpoints

## How It Works

1. **Suspension**: A plugin raises `PluginSuspendedException` when it needs input
2. **Checkpoint**: The system saves the complete pipeline state
3. **Wait**: The pipeline pauses, freeing up resources
4. **Resume**: User provides required data via CLI, API, or MCP
5. **Continue**: Pipeline resumes from the exact suspension point

## Key Concepts

### Checkpoints
- Automatic state preservation
- Includes all context and completed work
- Unique checkpoint ID for each suspension
- Configurable expiration (default 7 days)

### Resume Data
- Structured input matching plugin requirements
- JSON schema validation
- Per-step data isolation
- Multiple input methods supported

### Pipeline State
- Completed steps are not re-executed
- In-progress work is preserved
- Connections maintained across suspend/resume
- Loop iterations tracked correctly

## When to Use Suspend/Resume

✅ **Good Use Cases:**
- Collecting user feedback or approval
- Waiting for manual data entry
- Human verification steps
- External system callbacks
- Progressive data collection

❌ **Poor Use Cases:**
- Simple parameter collection (use pipeline params)
- Automated retries (use retry logic)
- Scheduled execution (use cron/scheduler)
- Synchronous API calls (use timeouts)

## Architecture

```mermaid
graph LR
    A[Pipeline Execution] --> B{Plugin Suspends?}
    B -->|No| C[Continue]
    B -->|Yes| D[Create Checkpoint]
    D --> E[Save State]
    E --> F[Pipeline Suspended]
    F --> G[User Provides Data]
    G --> H[Load Checkpoint]
    H --> I[Resume Execution]
    I --> C
```
```

### 2. Quick Start Guide
```markdown
# docs/guides/suspend-resume-quickstart.md

# Quick Start: Suspend/Resume

This guide gets you running with suspend/resume in 5 minutes.

## 1. Create an Interactive Pipeline

```yaml
# pipelines/survey.yaml
name: customer_survey
version: 1.0.0
description: Collect customer feedback interactively

steps:
  - name: collect_info
    type: agent
    config:
      questions:
        - "What is your name?"
        - "What is your email?"
        - "How satisfied are you with our service? (1-10)"
    
  - name: process_feedback
    type: simple_transform
    config:
      operation: "analyze_sentiment"
    depends_on: ["collect_info"]
```

## 2. Run the Pipeline

```bash
$ praxis pipeline run customer_survey

Starting pipeline: customer_survey
Executing step: collect_info

Pipeline suspended at step 'collect_info'
Question: What is your name?

Checkpoint ID: abc-123-def-456
Task ID: task-789-xyz

To resume, run:
  praxis pipeline resume task-789-xyz --interactive
```

## 3. Check Suspended Status

```bash
$ praxis pipeline list-suspended

┏━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━┓
┃ Task ID  ┃ Pipeline       ┃ Suspended At   ┃ Step        ┃ Reason          ┃
┡━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━┩
│ task-789 │ customer_survey│ 2025-01-23 10:30│ collect_info│ What is your... │
└──────────┴────────────────┴────────────────┴─────────────┴─────────────────┘
```

## 4. Resume with Data

### Option A: Interactive Mode
```bash
$ praxis pipeline resume task-789-xyz --interactive

Enter resume data for each suspended step:

Step: collect_info
Question: What is your name?

answer (Your response) [required]: John Smith

Resuming pipeline...
Question: What is your email?

Pipeline suspended again at step 'collect_info'
```

### Option B: JSON Data
```bash
$ praxis pipeline resume task-789-xyz \
  --data '{"collect_info": {"answer": "John Smith"}}'
```

### Option C: File Input
```bash
$ cat resume_data.json
{
  "collect_info": {
    "answer": "John Smith"
  }
}

$ praxis pipeline resume task-789-xyz --file resume_data.json
```

## 5. Complete the Flow

Continue resuming until all questions are answered:

```bash
# Second resume
$ praxis pipeline resume task-789-xyz \
  --data '{"collect_info": {"answer": "john@example.com"}}'

# Third resume  
$ praxis pipeline resume task-789-xyz \
  --data '{"collect_info": {"answer": "8"}}'

Pipeline completed successfully!
Results saved to: artifacts/task-789-xyz/
```

## What's Next?

- [Create custom suspendable plugins](../how-to/create-suspend-plugin.md)
- [Handle errors and retries](../how-to/error-handling.md)
- [Use the API for resume](../api/suspend-resume-api.md)
- [Best practices guide](../best-practices/suspend-resume.md)
```

### 3. How-To Guides
```markdown
# docs/how-to/create-suspend-plugin.md

# How to Create a Suspendable Plugin

This guide shows how to create plugins that can suspend and resume.

## Basic Structure

```python
from typing import Type
from pydantic import BaseModel, Field
from src.plugins.plugin_base import PluginBase
from src.plugins.plugin_exceptions import PluginSuspendedException
from src.core.context import PipelineContext

class ApprovalInput(BaseModel):
    document: str = Field(..., description="Document to approve")
    
class ApprovalOutput(BaseModel):
    approved: bool = Field(..., description="Approval status")
    comments: str = Field("", description="Approval comments")

class ApprovalPlugin(PluginBase):
    """Plugin that suspends for approval."""
    
    def get_model_config(self) -> Type[BaseModel]:
        return BaseModel  # No config needed
    
    def get_input_model(self) -> Type[BaseModel]:
        return ApprovalInput
    
    def get_output_model(self) -> Type[BaseModel]:
        return ApprovalOutput
    
    async def run(
        self, 
        inputs: ApprovalInput, 
        context: PipelineContext
    ) -> ApprovalOutput:
        # Check if we're resuming
        resume_data = context.get("__resume_data__", {})
        step_data = resume_data.get(self.step_name, {})
        
        if step_data:
            # Process resume data
            return ApprovalOutput(
                approved=step_data["approved"],
                comments=step_data.get("comments", "")
            )
        
        # First run - suspend for approval
        raise PluginSuspendedException(
            message=f"Document requires approval: {inputs.document[:100]}...",
            suspend_info={
                "document_preview": inputs.document[:500],
                "document_length": len(inputs.document)
            },
            resume_schema={
                "type": "object",
                "properties": {
                    "approved": {
                        "type": "boolean",
                        "description": "Approve the document?"
                    },
                    "comments": {
                        "type": "string", 
                        "description": "Optional comments"
                    }
                },
                "required": ["approved"]
            }
        )
```

## Advanced Pattern: Multi-Step Suspension

```python
class InterviewPlugin(PluginBase):
    """Plugin that suspends multiple times."""
    
    async def run(self, inputs: InterviewInput, context: PipelineContext) -> InterviewOutput:
        # Load or create state
        state = await self._load_state(context)
        
        # Check for resume data
        resume_data = context.get("__resume_data__", {})
        if resume_data.get(self.step_name):
            answer = resume_data[self.step_name]["answer"]
            state.add_answer(answer)
            await self._save_state(context, state)
        
        # Check if more questions
        if state.has_more_questions():
            question = state.get_next_question()
            
            raise PluginSuspendedException(
                message=f"Question {state.current_index + 1}: {question}",
                suspend_info={
                    "question": question,
                    "progress": f"{state.current_index + 1}/{len(state.questions)}"
                },
                resume_schema={
                    "type": "object",
                    "properties": {
                        "answer": {"type": "string"}
                    },
                    "required": ["answer"]
                }
            )
        
        # All questions answered
        return InterviewOutput(responses=state.get_all_answers())
    
    async def _load_state(self, context: PipelineContext) -> InterviewState:
        try:
            content = await context.get_artifact(f"{self.step_name}/state.json")
            if content:
                return InterviewState.from_json(content)
        except Exception:
            pass
        return InterviewState(questions=self.config.questions)
    
    async def _save_state(self, context: PipelineContext, state: InterviewState) -> None:
        await context.save_artifact(
            f"{self.step_name}/state.json",
            state.to_json()
        )
```

## Best Practices

### 1. Clear Suspension Messages
```python
# ❌ Bad
raise PluginSuspendedException("Need input")

# ✅ Good  
raise PluginSuspendedException(
    message="Please review and approve the quarterly report (125 pages)",
    suspend_info={
        "report_title": "Q4 2024 Financial Report",
        "total_pages": 125,
        "key_metrics": {...}
    }
)
```

### 2. Schema Validation
```python
# Always provide clear schemas
resume_schema = {
    "type": "object",
    "properties": {
        "rating": {
            "type": "integer",
            "minimum": 1,
            "maximum": 5,
            "description": "Rate from 1 (poor) to 5 (excellent)"
        },
        "feedback": {
            "type": "string",
            "maxLength": 1000,
            "description": "Additional comments (optional)"
        }
    },
    "required": ["rating"]
}
```

### 3. State Management
```python
# Use artifacts for complex state
async def save_progress(context: PipelineContext, data: Dict[str, Any]):
    await context.save_artifact(
        f"{STEP_NAME}/progress.json",
        json.dumps(data, indent=2)
    )

# Clean up on completion
async def cleanup_state(context: PipelineContext):
    # State artifacts are automatically preserved
    # Only clean up temporary data
    pass
```

### 4. Error Handling
```python
try:
    # Validate resume data
    self._validate_resume_data(step_data)
except ValueError as e:
    # Provide helpful error messages
    raise ValueError(
        f"Invalid resume data: {e}. "
        f"Expected format: {json.dumps(self.get_resume_example(), indent=2)}"
    )
```

## Testing Suspendable Plugins

```python
import pytest
from src.plugins.plugin_exceptions import PluginSuspendedException

@pytest.mark.asyncio
async def test_plugin_suspension():
    plugin = ApprovalPlugin(step_name="approve")
    context = MockPipelineContext()
    
    # Test initial suspension
    with pytest.raises(PluginSuspendedException) as exc:
        await plugin.run(
            ApprovalInput(document="Test document"),
            context
        )
    
    assert "requires approval" in str(exc.value)
    assert exc.value.suspend_info["document_preview"] == "Test document"
    
    # Test resume
    context.set("__resume_data__", {
        "approve": {"approved": True, "comments": "Looks good"}
    })
    
    result = await plugin.run(
        ApprovalInput(document="Test document"),
        context
    )
    
    assert result.approved is True
    assert result.comments == "Looks good"
```

## Common Patterns

### 1. Conditional Suspension
```python
if requires_approval and not auto_approved:
    raise PluginSuspendedException(...)
```

### 2. Timeout with Suspension
```python
try:
    result = await wait_for_external_system(timeout=30)
except TimeoutError:
    raise PluginSuspendedException(
        message="External system did not respond. Please provide data manually.",
        resume_schema={...}
    )
```

### 3. Batch Processing with Checkpoints
```python
for i, batch in enumerate(batches):
    process_batch(batch)
    
    if i % 10 == 0 and should_checkpoint:
        raise PluginSuspendedException(
            message=f"Checkpoint after {i+1} batches. Continue?",
            suspend_info={"batches_completed": i+1},
            resume_schema={
                "type": "object",
                "properties": {
                    "continue": {"type": "boolean"}
                },
                "required": ["continue"]
            }
        )
```
```

### 4. API Reference
```markdown
# docs/api/suspend-resume-api.md

# Suspend/Resume API Reference

## Exceptions

### PluginSuspendedException

Raised by plugins to request pipeline suspension.

```python
class PluginSuspendedException(Exception):
    def __init__(
        self,
        message: str,
        suspend_info: Dict[str, Any],
        resume_schema: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            message: Human-readable suspension reason
            suspend_info: Additional context data
            resume_schema: JSON schema for resume data validation
        """
```

**Example:**
```python
raise PluginSuspendedException(
    message="Approval required for purchase order #1234",
    suspend_info={
        "po_number": "1234",
        "amount": 15000.00,
        "vendor": "Acme Corp"
    },
    resume_schema={
        "type": "object",
        "properties": {
            "approved": {"type": "boolean"},
            "approver_id": {"type": "string"},
            "notes": {"type": "string"}
        },
        "required": ["approved", "approver_id"]
    }
)
```

### PipelineSuspendedException

Raised by the executor when pipeline suspends.

```python
class PipelineSuspendedException(Exception):
    def __init__(
        self,
        message: str,
        checkpoint_id: str,
        suspended_steps: List[str]
    ):
        """
        Args:
            message: Summary of suspension
            checkpoint_id: Unique checkpoint identifier
            suspended_steps: List of steps awaiting input
        """
```

## Context Methods

### Accessing Resume Data

```python
# In your plugin's run method
resume_data = context.get("__resume_data__", {})
step_data = resume_data.get(self.step_name, {})

if step_data:
    # Process resume data
    user_input = step_data.get("user_input")
```

### Saving State

```python
# Save state for resume
await context.save_artifact(
    f"{self.step_name}/state.json",
    json.dumps(state_data)
)

# Load state on resume
state_json = await context.get_artifact(
    f"{self.step_name}/state.json"
)
if state_json:
    state = json.loads(state_json)
```

## CLI Commands

### List Suspended Pipelines
```bash
praxis pipeline list-suspended [OPTIONS]

Options:
  --task-id TEXT       Filter by task ID
  --limit INTEGER      Maximum results (default: 10)
  --format [table|json] Output format
```

### Show Suspension Details
```bash
praxis pipeline show-suspension TASK_ID

Shows:
  - Suspension reason
  - Required input schema
  - Checkpoint information
  - Resume instructions
```

### Resume Pipeline
```bash
praxis pipeline resume TASK_ID [OPTIONS]

Options:
  --checkpoint TEXT    Specific checkpoint ID
  --data TEXT         Resume data as JSON string
  --file PATH         Read resume data from file
  --interactive       Enter data interactively
  --yes              Skip confirmation
```

## REST API Endpoints

### GET /api/pipelines/suspended
List suspended pipelines.

**Response:**
```json
{
  "suspended_pipelines": [
    {
      "task_id": "abc-123",
      "pipeline_name": "customer_survey",
      "suspended_at": "2025-01-23T10:30:00Z",
      "checkpoint_id": "def-456",
      "suspended_steps": ["collect_info"],
      "reasons": {
        "collect_info": "What is your name?"
      }
    }
  ]
}
```

### GET /api/pipelines/{task_id}/suspension
Get suspension details.

**Response:**
```json
{
  "task_id": "abc-123",
  "checkpoint_id": "def-456",
  "suspended_steps": ["collect_info"],
  "resume_schemas": {
    "collect_info": {
      "type": "object",
      "properties": {
        "answer": {"type": "string"}
      },
      "required": ["answer"]
    }
  }
}
```

### POST /api/pipelines/{task_id}/resume
Resume a suspended pipeline.

**Request:**
```json
{
  "checkpoint_id": "def-456",
  "resume_data": {
    "collect_info": {
      "answer": "John Smith"
    }
  }
}
```

**Response:**
```json
{
  "status": "resumed",
  "message": "Pipeline resumed successfully",
  "task_id": "abc-123"
}
```

## GraphQL API

### Query Suspended Pipelines
```graphql
query ListSuspended {
  suspendedPipelines(limit: 10) {
    taskId
    pipelineName
    suspendedAt
    checkpointId
    suspendedSteps {
      name
      reason
      resumeSchema
    }
  }
}
```

### Resume Mutation
```graphql
mutation ResumePipeline($taskId: ID!, $resumeData: JSON!) {
  resumePipeline(taskId: $taskId, resumeData: $resumeData) {
    success
    message
    newStatus
    checkpointId
  }
}
```

## MCP Tools

### pipeline_list_suspended
List suspended pipelines via MCP.

```python
result = await mcp_client.call_tool(
    "pipeline_list_suspended",
    {
        "limit": 5,
        "format": "json"
    }
)
```

### pipeline_resume
Resume a pipeline via MCP.

```python
result = await mcp_client.call_tool(
    "pipeline_resume",
    {
        "task_id": "abc-123",
        "resume_data": {
            "step_name": {
                "field": "value"
            }
        }
    }
)
```

## Error Handling

### Common Errors

#### InvalidResumeData
```json
{
  "error": "InvalidResumeData",
  "message": "Missing required field 'approved'",
  "details": {
    "step": "approval_step",
    "schema": {...},
    "provided": {...}
  }
}
```

#### CheckpointNotFound
```json
{
  "error": "CheckpointNotFound",
  "message": "No checkpoint found for task abc-123",
  "details": {
    "task_id": "abc-123",
    "suggestion": "Use 'pipeline list-suspended' to find valid tasks"
  }
}
```

#### AlreadyResumed
```json
{
  "error": "AlreadyResumed", 
  "message": "This checkpoint has already been resumed",
  "details": {
    "checkpoint_id": "def-456",
    "resumed_at": "2025-01-23T11:00:00Z"
  }
}
```
```

### 5. Troubleshooting Guide
```markdown
# docs/troubleshooting/suspend-resume.md

# Troubleshooting Suspend/Resume

## Common Issues

### Pipeline Not Suspending

**Symptom:** Pipeline completes without suspending when expected.

**Possible Causes:**
1. Plugin not raising PluginSuspendedException
2. Exception being caught and suppressed
3. Conditional logic preventing suspension

**Solutions:**
```python
# Check your plugin code
async def run(self, inputs, context):
    # ❌ Wrong - exception caught
    try:
        if should_suspend:
            raise PluginSuspendedException(...)
    except Exception:
        pass  # This catches your suspension!
    
    # ✅ Correct - let suspension propagate
    if should_suspend:
        raise PluginSuspendedException(...)
```

### Resume Data Not Accepted

**Symptom:** "Invalid resume data" error when resuming.

**Possible Causes:**
1. Data doesn't match schema
2. Wrong step name in resume data
3. Missing required fields

**Debug Steps:**
```bash
# 1. Check required schema
$ praxis pipeline show-suspension task-123

# 2. Validate your JSON
$ python -m json.tool resume_data.json

# 3. Test with minimal data
$ praxis pipeline resume task-123 \
  --data '{"step_name": {"required_field": "value"}}'
```

### "Checkpoint Not Found" Error

**Symptom:** Cannot resume, checkpoint missing.

**Possible Causes:**
1. Checkpoint expired (>7 days)
2. Wrong task ID
3. Already resumed

**Solutions:**
```bash
# List all suspended pipelines
$ praxis pipeline list-suspended

# Check task history
$ praxis task-history show task-123

# Look for checkpoint files
$ ls artifacts/task-123/checkpoints/
```

### Pipeline Hangs on Resume

**Symptom:** Resume command hangs indefinitely.

**Possible Causes:**
1. Plugin in infinite loop
2. Waiting for unavailable resource
3. Deadlock in async code

**Debug Steps:**
```python
# Add logging to your plugin
import logging
logger = logging.getLogger(__name__)

async def run(self, inputs, context):
    logger.info(f"Plugin {self.step_name} starting")
    
    # Add timeout to operations
    try:
        result = await asyncio.wait_for(
            long_operation(),
            timeout=30.0
        )
    except asyncio.TimeoutError:
        logger.error("Operation timed out")
        raise
```

### Concurrent Resume Attempts

**Symptom:** "Resume already in progress" error.

**Explanation:** Only one resume per checkpoint is allowed.

**Solutions:**
1. Wait for current resume to complete
2. Check if someone else is resuming
3. Use task monitoring to track progress

```bash
# Monitor task progress
$ praxis task-history show task-123 --follow
```

## Advanced Debugging

### Enable Debug Logging

```bash
# Set log level
export PRAXIS_LOG_LEVEL=DEBUG

# Run with debug output
$ praxis pipeline resume task-123 --data '{...}' --debug
```

### Inspect Checkpoint Data

```python
# Debug script to examine checkpoint
import json
from pathlib import Path

checkpoint_file = Path("artifacts/task-123/checkpoints/checkpoint-id.json")
with open(checkpoint_file) as f:
    checkpoint = json.load(f)

print("Suspended steps:", checkpoint["suspended_steps"])
print("DAG state:", checkpoint["dag_state"])
print("Context data keys:", list(checkpoint["context_data"].keys()))
```

### Test Resume Data

```python
# Script to validate resume data
import json
from jsonschema import validate

# Load schema from checkpoint
schema = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"}
    },
    "required": ["answer"]
}

# Test your data
resume_data = {"answer": "test"}
try:
    validate(resume_data, schema)
    print("✓ Resume data is valid")
except Exception as e:
    print(f"✗ Invalid: {e}")
```

### Check Plugin State

```bash
# View saved plugin state
$ cat artifacts/task-123/step_name/state.json | jq .

# List all artifacts
$ find artifacts/task-123 -name "*.json" -type f
```

## Performance Issues

### Slow Checkpoint Creation

**Possible Causes:**
1. Large context data
2. Many artifacts to save
3. Slow storage backend

**Solutions:**
```python
# Optimize context data
# ❌ Bad - storing large data in context
context.set("huge_data", massive_dataframe.to_dict())

# ✅ Good - store reference or summary
context.set("data_path", "artifacts/processed_data.parquet")
context.set("data_summary", {"rows": 1000000, "checksum": "..."})
```

### Memory Usage During Resume

**Monitor memory:**
```bash
# Profile memory usage
$ mprof run praxis pipeline resume task-123
$ mprof plot
```

## Getting Help

### Collect Diagnostics

When reporting issues, include:

1. **Command output:**
```bash
$ praxis pipeline show-suspension task-123 > suspension_details.txt
$ praxis pipeline resume task-123 --debug 2> error_log.txt
```

2. **Checkpoint data:**
```bash
$ tar -czf checkpoint_data.tar.gz artifacts/task-123/checkpoints/
```

3. **Plugin code:**
- Minimal reproduction example
- Plugin configuration
- Input data sample

### Support Channels

- GitHub Issues: https://github.com/praxis/praxis/issues
- Documentation: https://praxis.readthedocs.io
- Community Forum: https://discuss.praxis.io

### Debug Checklist

- [ ] Verified task ID is correct
- [ ] Checked suspension details
- [ ] Validated resume data format
- [ ] Confirmed checkpoint exists
- [ ] Reviewed plugin logs
- [ ] Tested with minimal example
- [ ] Checked for concurrent resume
- [ ] Verified permissions
```

### 6. Best Practices
```markdown
# docs/best-practices/suspend-resume.md

# Best Practices for Suspend/Resume

## Design Principles

### 1. Make Suspension Points Clear
```python
# ✅ Good - Clear suspension points
class ReviewPlugin(PluginBase):
    """Plugin that ALWAYS suspends for review."""
    
# ✅ Good - Conditional suspension
class SmartReviewPlugin(PluginBase):
    """Suspends only when confidence < threshold."""
```

### 2. Minimize State Size
```python
# ❌ Bad - Storing entire dataset
state = {
    "full_dataset": dataframe.to_dict(),  # Could be GB
    "current_row": 1000
}

# ✅ Good - Store only what's needed
state = {
    "dataset_path": "data/processed.parquet",
    "current_row": 1000,
    "checksum": calculate_checksum(dataframe)
}
```

### 3. Use Meaningful Messages
```python
# ❌ Bad - Vague message
raise PluginSuspendedException("Need input")

# ✅ Good - Informative message
raise PluginSuspendedException(
    message=(
        "Please review the customer segmentation results:\n"
        f"- Total customers: {total_customers:,}\n"
        f"- Segments identified: {num_segments}\n"
        f"- Accuracy score: {accuracy:.2%}\n"
        "Approve these segments for marketing campaigns?"
    )
)
```

### 4. Validate Resume Data Early
```python
async def run(self, inputs, context):
    resume_data = context.get("__resume_data__", {})
    if resume_data:
        # Validate immediately
        try:
            validated = self.validate_resume_data(resume_data)
        except ValueError as e:
            # Fail fast with helpful error
            raise ValueError(
                f"Invalid resume data: {e}\n"
                f"Expected format: {self.get_example_resume_data()}"
            )
```

## Architecture Patterns

### 1. Stateless Plugins
```python
# Preferred - State in artifacts
class StatelessPlugin(PluginBase):
    async def run(self, inputs, context):
        state = await self.load_state(context)
        # Process...
        await self.save_state(context, state)
```

### 2. Idempotent Operations
```python
# Ensure resume doesn't duplicate work
async def run(self, inputs, context):
    processed_ids = await self.get_processed_ids(context)
    
    for item in inputs.items:
        if item.id in processed_ids:
            continue  # Skip already processed
        
        result = await self.process_item(item)
        processed_ids.add(item.id)
        await self.save_processed_ids(context, processed_ids)
```

### 3. Progressive Enhancement
```python
# Start simple, add features gradually
class SurveyPlugin(PluginBase):
    # V1: Basic questions
    # V2: Add conditional questions
    # V3: Add validation
    # V4: Add progress saving
```

## Security Considerations

### 1. Never Store Sensitive Data
```python
# ❌ Bad - Storing credentials
suspend_info = {
    "api_key": user_api_key,
    "password": user_password
}

# ✅ Good - Store references
suspend_info = {
    "user_id": user_id,
    "session_token": temporary_token
}
```

### 2. Validate All Input
```python
# Always validate resume data
def validate_resume_data(self, data):
    # Check types
    if not isinstance(data.get("rating"), int):
        raise ValueError("Rating must be integer")
    
    # Check ranges
    if not 1 <= data["rating"] <= 5:
        raise ValueError("Rating must be 1-5")
    
    # Sanitize strings
    comment = data.get("comment", "")
    if len(comment) > 1000:
        raise ValueError("Comment too long")
```

### 3. Use Schemas
```python
# Define clear schemas
resume_schema = {
    "type": "object",
    "properties": {
        "approved": {"type": "boolean"},
        "approver": {
            "type": "string",
            "pattern": "^[a-zA-Z0-9_-]+$"
        }
    },
    "required": ["approved", "approver"],
    "additionalProperties": False
}
```

## Performance Tips

### 1. Checkpoint Strategically
```python
# Don't checkpoint too often
# ❌ Bad - Checkpoint every item
for i, item in enumerate(items):
    process(item)
    if i % 1 == 0:  # Too frequent!
        checkpoint()

# ✅ Good - Reasonable intervals
for i, item in enumerate(items):
    process(item)
    if i % 100 == 0:  # Every 100 items
        checkpoint()
```

### 2. Async Best Practices
```python
# Use async properly
# ✅ Good - Concurrent operations
tasks = [
    self.save_artifact(f"part_{i}.json", data)
    for i, data in enumerate(parts)
]
await asyncio.gather(*tasks)
```

### 3. Clean Up Resources
```python
# Clean up after completion
async def run(self, inputs, context):
    try:
        # Do work...
        return result
    finally:
        # Clean up temp files
        await self.cleanup_temp_files(context)
```

## Testing Strategies

### 1. Test Suspend and Resume Separately
```python
@pytest.mark.asyncio
async def test_suspend():
    # Test just the suspension
    with pytest.raises(PluginSuspendedException) as exc:
        await plugin.run(inputs, context)
    assert "expected message" in str(exc.value)

@pytest.mark.asyncio  
async def test_resume():
    # Test just the resume
    context.set("__resume_data__", {...})
    result = await plugin.run(inputs, context)
    assert result.success
```

### 2. Test Edge Cases
```python
# Test missing data
# Test invalid data  
# Test concurrent resume
# Test expired checkpoint
# Test state corruption
```

### 3. Integration Tests
```python
# Test full cycle
async def test_full_suspend_resume_cycle():
    # Execute until suspend
    # Save checkpoint
    # Load checkpoint
    # Resume with data
    # Verify completion
```

## Common Pitfalls

### 1. Forgetting Async
```python
# ❌ Wrong
context.save_artifact(...)  # Missing await!

# ✅ Correct
await context.save_artifact(...)
```

### 2. State Mutation
```python
# ❌ Bad - Mutating shared state
self.state["count"] += 1

# ✅ Good - Immutable state
new_state = {**old_state, "count": old_state["count"] + 1}
```

### 3. Missing Error Handling
```python
# ✅ Always handle errors
try:
    state = await self.load_state(context)
except Exception as e:
    logger.warning(f"Could not load state: {e}")
    state = self.get_default_state()
```

## Monitoring and Observability

### 1. Add Metrics
```python
# Track suspension metrics
metrics.increment("pipeline.suspended", tags=["step:approval"])
metrics.timing("checkpoint.creation", checkpoint_time)
```

### 2. Structured Logging
```python
logger.info(
    "Pipeline suspended",
    extra={
        "task_id": context.task_id,
        "step": self.step_name,
        "reason": suspension_reason,
        "checkpoint_id": checkpoint_id
    }
)
```

### 3. Health Checks
```python
# Monitor checkpoint age
old_checkpoints = get_checkpoints_older_than(days=7)
if old_checkpoints:
    alert("Old checkpoints need attention", old_checkpoints)
```
```

## Testing & Validation Steps

### Documentation Review
- [ ] Technical accuracy verified
- [ ] Code examples tested
- [ ] Links validated
- [ ] Grammar and spelling checked
- [ ] Formatting consistent

### User Testing
- [ ] New user can implement first pipeline
- [ ] Error messages lead to solutions  
- [ ] Examples work as written
- [ ] Navigation is intuitive

### Completeness Check
- [ ] All features documented
- [ ] All commands explained
- [ ] All errors covered
- [ ] All patterns shown

### Maintenance Plan
- [ ] Version update process defined
- [ ] Review schedule set
- [ ] Feedback channel established
- [ ] Update notifications planned

## Behavioral Contract
- Documentation MUST be accurate
- Examples MUST be runnable
- Errors MUST have solutions
- Content MUST be searchable
- Updates MUST be timely
- Language MUST be clear

## Parent/Sub Tasks
- Parent Task: Suspend/Resume Feature
- Depends on: All implementation complete
- Blocks: Feature announcement
- Related: Training materials

## Cross-Task Validation
- Must reflect actual implementation
- Should reference real code
- Must work with current CLI
- Should link to API docs

## Implementation Details

### Files to Create
```
docs/
├── guides/
│   ├── suspend-resume-overview.md
│   ├── suspend-resume-quickstart.md
│   └── index.md (update)
├── how-to/
│   ├── create-suspend-plugin.md
│   ├── handle-resume-errors.md
│   └── test-suspend-resume.md
├── api/
│   ├── suspend-resume-api.md
│   └── cli-reference.md (update)
├── troubleshooting/
│   ├── suspend-resume.md
│   └── common-errors.md (update)
├── best-practices/
│   ├── suspend-resume.md
│   └── index.md (update)
└── examples/
    ├── approval-workflow.md
    ├── survey-pipeline.md
    └── human-in-loop.md
```

### Documentation Standards

Follow project conventions:
- Use GitHub-flavored Markdown
- Include table of contents for long pages
- Add code syntax highlighting
- Use Mermaid for diagrams
- Include "Last updated" dates

### Publishing Process

1. Write documentation in Markdown
2. Test all code examples
3. Run documentation linter
4. Submit PR for review
5. Deploy to documentation site

## Risk Assessment
**Technical Risks**:
- Documentation becoming outdated
- Examples breaking with updates
- Incomplete coverage

**Mitigation**:
- Automated example testing
- Regular review cycles
- User feedback integration

## Notes
- Focus on user success
- Use progressive disclosure
- Provide complete examples
- Anticipate common issues
- Keep language approachable

## Future Enhancements
- Video tutorials
- Interactive examples
- API playground
- Troubleshooting wizard
- Community examples