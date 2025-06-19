# TASK-20250619-01 - Implement Dynamic Inline Plugin System
Status: ACTIVE
Priority: HIGH
Assignee: Development Team
Created: 2025-06-19
Updated: 2025-06-19

## User Story
As a pipeline developer
I want to write simple transformations and logic inline in my pipeline YAML
So that I don't need to create full plugins for basic operations

## Acceptance Criteria
- [ ] InlinePlugin supports both expression mode (one-liners) and script mode (multi-line)
- [ ] Expressions are evaluated securely without arbitrary code execution risks
- [ ] Scripts support common data transformations (filter, map, group, aggregate)
- [ ] Standard API provides access to inputs, outputs, context, and safe utilities
- [ ] Error messages clearly indicate line numbers and issues in inline code
- [ ] Performance is acceptable for typical transformations (<100ms overhead)
- [ ] Integration with existing type system and automatic connections
- [ ] Backward compatibility maintained with existing pipeline features

## Gherkin Scenarios

```gherkin
Feature: Inline Plugin Execution

Scenario: Simple expression evaluation
  Given a pipeline with an inline expression step
  When the expression "price * 0.9 if is_member else price"
  And price is 100 and is_member is true
  Then the output should be 90

Scenario: Multi-line script execution
  Given a pipeline with an inline script step
  When the script filters and groups items by category
  Then outputs should contain filtered_count and groups
  And no security violations should occur

Scenario: Dynamic branching based on computation
  Given a pipeline with inline logic determining next steps
  When the inline plugin returns a branch decision
  Then the DAG executor should follow the computed path
```

## Testing & Validation Steps
- Unit tests for expression evaluator extensions
- Unit tests for RestrictedPython integration
- Integration tests with pipeline executor
- Security tests attempting code injection
- Performance benchmarks for various script sizes
- End-to-end tests with real pipeline scenarios
- Manual testing of debugging experience

## Behavioral Contract

### Inputs
- `mode`: "expression" | "script" (default: "expression")
- `expression`: String containing Python expression (for expression mode)
- `script`: Multi-line Python script (for script mode)
- `timeout`: Maximum execution time in seconds (default: 5)

### Outputs
- For expression mode: Direct evaluation result
- For script mode: Contents of `outputs` dictionary
- Both modes update context as specified

### Available Variables in Scripts
```python
inputs: Dict[str, Any]      # Step inputs from connections/context
outputs: Dict[str, Any]     # Populate this for step outputs
context: PipelineContext    # Full pipeline context
artifacts: ArtifactManager  # For saving artifacts
logger: Logger             # For debugging
utils: UtilityNamespace    # Safe utility functions
```

### Security Invariants
- No import statements allowed
- No file system access except through artifacts
- No network operations
- No access to dangerous builtins (__import__, exec, eval, open, etc.)
- Memory usage limited
- Execution time bounded

## Parent/Sub Tasks
- Parent Task: None (top-level feature)
- Sub Tasks:
  - TASK-20250619-002: Enhance expression evaluator
  - TASK-20250619-003: Integrate RestrictedPython
  - TASK-20250619-004: Define standard API
  - TASK-20250619-005: Create utility library
  - TASK-20250619-006: Add caching layer
  - TASK-20250619-007: Security test suite
  - TASK-20250619-008: Documentation
  - TASK-20250619-009: Update echo plugin

## Cross-Task Validation
- Must work with existing loop constructs
- Must respect conditional dependencies
- Must integrate with type registry for connections
- Must handle artifact naming (including loop prefixes)
- Must work with async pipeline execution
- Compatible with all existing plugins

## Implementation Notes

### Phase 1: Core Implementation
1. Create `src/plugins/core/inline/` package
2. Implement `InlinePlugin` extending `PluginBase`
3. Create `expression_evaluator.py` extending ConditionParser
4. Set up RestrictedPython for script mode

### Phase 2: Integration
1. Register with plugin discovery system
2. Add type hints for IDE support
3. Integrate with connection resolution
4. Add logging and debugging helpers

### Phase 3: Enhancement
1. Build utility function library
2. Add expression/script caching
3. Create snippet templates
4. Optimize performance

### Example Usage
```yaml
# Simple transformation
- name: calculate_metrics
  plugin: inline
  config:
    expression: |
      {
        'total': sum(values),
        'average': sum(values) / len(values),
        'max': max(values)
      }

# Complex processing
- name: process_records
  plugin: inline
  config:
    mode: script
    script: |
      # Filter and transform records
      valid_records = []
      errors = []
      
      for record in records:
          if not record.get('id'):
              errors.append(f"Missing ID in record: {record}")
              continue
              
          if record.get('status') == 'active':
              valid_records.append({
                  'id': record['id'],
                  'name': record.get('name', 'Unknown'),
                  'value': float(record.get('value', 0)),
                  'processed_at': utils.current_timestamp()
              })
      
      outputs['valid_records'] = valid_records
      outputs['error_count'] = len(errors)
      outputs['errors'] = errors
      
      # Save detailed error log
      if errors:
          await artifacts.save_artifact('errors.json', utils.to_json(errors))
```