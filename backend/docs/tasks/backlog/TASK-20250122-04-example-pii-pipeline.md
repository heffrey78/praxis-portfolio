# TASK-20250122-04 - Example PII Collection Pipeline
Status: BACKLOG
Priority: LOW
Assignee: TBD
Created: 2025-01-22
Updated: 2025-01-22

## User Story
As a pipeline developer
I want a complete example pipeline that demonstrates suspend/resume with agent interaction
So that I can test the full flow and use it as a template

## Acceptance Criteria
- [ ] Create example pipeline YAML in pipelines/examples/
- [ ] Pipeline uses agent plugin for PII collection
- [ ] Agent asks for name and address sequentially
- [ ] Data extraction plugin processes dialogue
- [ ] Shell command displays final result
- [ ] Include clear documentation and comments
- [ ] Create integration test for full flow
- [ ] Add to example documentation

## Gherkin Scenarios
```gherkin
Feature: PII Collection Pipeline Example

Scenario: Complete PII collection flow
  Given the pii_collection pipeline is configured
  When I run "praxis pipeline run pii_collection"
  Then the agent asks "What is your name?"
  And the pipeline suspends with checkpoint ID
  When I resume with "John Doe"
  Then the agent asks "What is your address?"
  And the pipeline suspends again
  When I resume with "123 Main St"
  Then the data is extracted as JSON
  And the shell command displays the formatted data
  And the pipeline completes successfully

Scenario: Pipeline handles partial completion
  Given a suspended pipeline after first question
  When I check the checkpoint
  Then I see the partial dialogue saved
  And I can resume from where it left off
```

## Testing & Validation Steps

### Integration Tests
- [ ] Full pipeline execution with mocked agent
- [ ] Suspend/resume at each question
- [ ] Verify artifacts created correctly
- [ ] Test with various input formats
- [ ] Verify final output format

### Manual Testing Checklist
- [ ] Run pipeline from CLI
- [ ] Answer questions interactively
- [ ] Verify suspension messages clear
- [ ] Check artifacts in task directory
- [ ] Verify final output formatting
- [ ] Test resume with wrong data

## Behavioral Contract

### Pipeline Definition
```yaml
# pipelines/examples/pii_collection.yaml
id: pii_collection
name: PII Collection Example
description: Demonstrates suspend/resume with interactive agent dialogue

parameters:
  - name: output_format
    type: string
    required: false
    default: json
    description: Output format for extracted data

steps:
  # Step 1: Interactive agent collects PII
  - name: collect_pii
    plugin: agent
    config:
      questions:
        - "What is your name?"
        - "What is your address?"
      agent_name: default
    fail_on_error: true

  # Step 2: Extract structured data from dialogue
  - name: extract_pii
    plugin: data_extract
    depends_on: [collect_pii]
    config:
      field_mapping:
        name: "What is your name?"
        address: "What is your address?"
      output_format: "${output_format}"
      fuzzy_match: true
    fail_on_error: true

  # Step 3: Display the result
  - name: display_result
    plugin: shell_command
    depends_on: [extract_pii]
    config:
      command: |
        echo "=== Collected PII Data ==="
        echo ""
        cat artifacts/*/extracted_data.${output_format}
        echo ""
        echo "=== Collection Complete ==="
    fail_on_error: false
```

### Expected Execution Flow
```
$ praxis pipeline run pii_collection

🔄 collect_pii: running

Agent question: What is your name?

⏸️ Pipeline suspended: Agent question: What is your name?
Checkpoint ID: abc123-def456
Task ID: task-2025-01-22-001

To resume, run:
  praxis pipeline resume task-2025-01-22-001

$ praxis pipeline resume task-2025-01-22-001
Enter your response: John Doe

🔄 collect_pii: running

Agent question: What is your address?

⏸️ Pipeline suspended: Agent question: What is your address?
Checkpoint ID: ghi789-jkl012
Task ID: task-2025-01-22-001

To resume, run:
  praxis pipeline resume task-2025-01-22-001

$ praxis pipeline resume task-2025-01-22-001
Enter your response: 123 Main St, Anytown, USA

✅ collect_pii: completed
🔄 extract_pii: running
✅ extract_pii: completed
🔄 display_result: running

=== Collected PII Data ===

{
  "name": "John Doe",
  "address": "123 Main St, Anytown, USA"
}

=== Collection Complete ===

✅ display_result: completed

Pipeline completed successfully!
Task ID: task-2025-01-22-001
```

### Integration Test
```python
@pytest.mark.asyncio
async def test_pii_collection_pipeline():
    """Test full PII collection flow with suspend/resume."""
    # Start pipeline
    executor = PipelineExecutor()
    
    # First execution - should suspend
    with pytest.raises(SystemExit) as exc_info:
        await executor.execute("pii_collection", {})
    assert exc_info.value.code == 0  # Clean exit
    
    # Get task ID from output
    task_id = extract_task_id(capsys.readouterr().out)
    
    # First resume - provide name
    resume_data = {"collect_pii": {"answer": "Test User"}}
    checkpoint1 = checkpoint_manager.load_checkpoint(task_id)
    
    # Resume should suspend again
    with pytest.raises(SystemExit) as exc_info:
        await resume_pipeline(checkpoint1, resume_data)
    assert exc_info.value.code == 0
    
    # Second resume - provide address
    resume_data = {"collect_pii": {"answer": "456 Test Ave"}}
    checkpoint2 = checkpoint_manager.load_checkpoint(task_id)
    
    # Should complete successfully
    result = await resume_pipeline(checkpoint2, resume_data)
    assert result.status == "completed"
    
    # Verify artifacts
    artifacts = artifact_manager.list_artifacts(task_id)
    assert "dialogue.json" in artifacts
    assert "extracted_data.json" in artifacts
    
    # Verify extracted data
    extracted = json.loads(artifact_manager.get_artifact(task_id, "extracted_data.json"))
    assert extracted["name"] == "Test User"
    assert extracted["address"] == "456 Test Ave"
```

## Parent/Sub Tasks
- Depends on:
  - TASK-20250121-16-checkpoint-manager-infrastructure
  - TASK-20250121-17-dag-executor-suspend-resume
  - TASK-20250122-01-minimal-agent-plugin
  - TASK-20250122-02-cli-resume-command
  - TASK-20250122-03-data-extraction-plugin
- Sub Tasks: None

## Cross-Task Validation
- Pipeline must work with all implemented components
- Agent plugin must suspend correctly
- CLI must handle resume properly
- Data extraction must read dialogue artifacts
- Shell command must access extracted data

## Implementation Details

### File Structure
```
pipelines/examples/
├── pii_collection.yaml
└── README.md (explains the example)

tests/e2e/
└── test_pii_collection.py

docs/examples/
└── suspend_resume_example.md
```

### Documentation Content
- Explain suspend/resume concept
- Show complete execution flow
- Provide variations (different questions)
- Explain how to extend for real use cases
- Link to relevant plugin documentation

### Variations to Document
1. Single question example
2. Multiple choice questions
3. Validation and retry on invalid input
4. Branching based on answers
5. Integration with real agent service

## Notes
- This is the MVP example - keep it simple
- Focus on demonstrating the suspend/resume flow
- Make error messages very clear
- Consider adding progress indicators
- Future: Add more complex examples with branching 