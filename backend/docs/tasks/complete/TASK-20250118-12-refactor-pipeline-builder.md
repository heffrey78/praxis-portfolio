# TASK-20250118-12 - Refactor PipelineBuilder to Use Enhanced Control Flow Directly

Status: COMPLETED
Priority: HIGH
Assignee: TBD
Created: 2025-01-18
Updated: 2025-01-18

## User Story

As a developer
I want PipelineBuilder to generate pipelines using the new enhanced control flow syntax
So that we don't create legacy dependencies on removed plugins

## Context

The implementation plan shows PipelineBuilder creating steps with:
- `plugin="condition_if"` for branching
- `plugin="loop_controller"` for loops

But these plugins have been DELETED. The new system uses:
- Inline conditions in dependencies
- Built-in loop support in StepConfig

## Acceptance Criteria

- PipelineBuilder generates inline conditions, not condition_if plugins
- Loops are created as steps with loop_config, not loop_controller plugins
- Generated YAML uses only the new enhanced syntax
- All builder methods work with the new control flow system
- No references to deleted plugins

## Testing & Validation Steps

- Create pipelines with branching using PipelineBuilder
- Create pipelines with loops using PipelineBuilder
- Export to YAML and verify new syntax
- Load and execute generated pipelines
- Ensure no references to deleted plugins

## Behavioral Contract

### Changes Required

1. **branch() method**:
   - Don't create condition_if steps
   - Use ConditionalDependency with inline conditions
   - Steps depend directly on previous steps with `when` clauses

2. **loop_while() method**:
   - Don't use loop_controller plugin
   - Create regular steps with loop_config
   - Use the built-in loop execution

3. **loop_for_each() method**:
   - Same as loop_while - use loop_config
   - No plugin reference needed

### Example Transformations

**OLD (from plan):**
```python
# Creates condition_if plugin step
.branch(
    ("value > 100", [...]),
    ("value <= 100", [...])
)
```

**NEW (should be):**
```python
# Creates steps with conditional dependencies
.branch(
    ("value > 100", [...]),
    ("value <= 100", [...])
)
# But internally uses ConditionalDependency(step="prev", when="value > 100")
```

## Implementation Approach

1. Study how the current system handles loops (LoopConfig in StepConfig)
2. Study how inline conditions work (ConditionalDependency)
3. Rewrite branch() to use conditional dependencies
4. Rewrite loop methods to create steps with loop_config
5. Ensure YAML export uses new syntax

## Parent/Sub Tasks

- Parent Task: Enhanced Control Flow Implementation Plan
- Depends on: TASK-20250118-11 (Remove legacy code)
- Blocks: All other PipelineBuilder tasks
- Sub Tasks:
  - Refactor branch() method
  - Refactor loop_while() method
  - Refactor loop_for_each() method
  - Update YAML export
  - Create tests for new approach

## Cross-Task Validation

- Must work with enhanced control flow system
- Cannot reference deleted plugins
- Generated pipelines must execute correctly
- YAML must use new syntax only

## Completion Notes

Implemented PipelineBuilder from scratch with enhanced control flow:

1. **Created new PipelineBuilder class** (`src/core/pipeline_builder.py`):
   - Uses ConditionalDependency for branches (no condition_if plugin)
   - Uses LoopConfig for loops (no loop_controller plugin)
   - Generates YAML with enhanced control flow syntax
   - Full support for branching, loops (while/for-each/count), and parallel execution

2. **Key implementation details**:
   - `branch()` method creates steps with ConditionalDependency objects
   - Loop methods create steps with `loop_config` attribute
   - Uses "pipeline_loop" as a marker plugin for loop steps
   - YAML export properly formats enhanced control flow syntax

3. **Created comprehensive tests** (`tests/core/test_pipeline_builder.py`):
   - All 8 tests passing
   - Verified no legacy plugins are created
   - Tested complex nested control flow scenarios

4. **Created demo script** (`examples/pipeline_builder_demo.py`):
   - Shows data processing, ML training, and parallel processing examples
   - Demonstrates proper usage of enhanced control flow

5. **Fixed type issues**:
   - Fixed pipeline_plugin.py unused parameter warning
   - Fixed pipeline_definition.py type checking issues

The PipelineBuilder now fully uses enhanced control flow without any references to deleted plugins.