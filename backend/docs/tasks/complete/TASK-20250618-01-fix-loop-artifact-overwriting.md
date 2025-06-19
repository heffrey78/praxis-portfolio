# TASK-20250618-01 - Fix Loop Artifact Overwriting Issue

Status: BACKLOG
Priority: HIGH
Assignee: Claude
Created: 2025-06-18
Updated: 2025-06-19

## User Story

As a pipeline developer
I want each loop iteration to create unique artifacts with proper naming
So that I can see outputs from all iterations without overwriting

## Current Problem

When running loops in pipelines, each iteration's artifacts overwrite the previous ones because all iterations save to the same filename (e.g., `echo_output.txt`). The loop execution system correctly sets `_loop_iteration_index` in the context, and the `save_artifact` method has logic to prefix filenames with `loop_{index}_`, but this only works when the plugin is executed within a loop body.

Currently:
- Direct plugin loops (intuitive syntax) don't execute the plugin at all
- Loop steps show `"artifacts": {}` in the task history
- Only body-based loops (using `pipeline_loop` plugin) work correctly
- Individual loop iterations don't create artifacts despite appearing to execute

## Current Architecture

The enhanced control flow system has two loop patterns:

1. **Body-based loops** (current working pattern):
   ```yaml
   - name: loop_step
     plugin: pipeline_loop
     loop_config:
       body:
         - name: sub_step
           plugin: echo
   ```

2. **Direct plugin loops** (desired pattern - currently not working):
   ```yaml
   - name: loop_step
     plugin: echo
     loop_config:
       collection: items
   ```

## Root Cause Analysis

The `LoopExecutionStrategy._execute_collection_or_count_loop` method calls `_run_loop_body(iteration_context, loop_config.body)`. When `body` is empty (direct plugin pattern), no plugin executes during iterations. The step's own plugin (`echo` in the example) is ignored.

## Recommended Approach: Unified Execution Model

Transform both loop patterns into a unified execution model by creating synthetic body steps when none are defined. This maintains a single, consistent execution path while enabling the intuitive direct plugin syntax.

### Implementation Strategy

1. **Detect Direct Plugin Pattern**: When a step has `loop_config` but no `body` and isn't using `pipeline_loop`
2. **Create Synthetic Body**: Generate a single-step body from the parent step's configuration
3. **Execute Uniformly**: Use the existing `_run_loop_body` method for all patterns

### Core Implementation

In `src/core/loop_execution_strategy.py`, modify the loop execution methods:

```python
def _create_synthetic_body(self, step: StepConfig) -> List[StepConfig]:
    """Create a synthetic loop body from the step's own configuration."""
    if step.plugin == 'pipeline_loop' or (step.loop_config and step.loop_config.body):
        # Already has a body or is a pipeline_loop - no synthesis needed
        return step.loop_config.body if step.loop_config else []
    
    # Create a synthetic step that mirrors the parent step
    synthetic_step = StepConfig(
        name=f"{step.name}_iteration",
        plugin=step.plugin,
        config=step.config.copy() if step.config else {},
        depends_on=None,  # No dependencies within loop iteration
        fail_on_error=step.fail_on_error,
        description=f"Synthetic iteration step for {step.name}"
    )
    
    return [synthetic_step]

async def _execute_collection_or_count_loop(self, ...):
    # ... existing setup code ...
    
    # Determine effective body - use existing or create synthetic
    effective_body = self._create_synthetic_body(step)
    
    if not effective_body:
        logger.warning(f"Loop step {step.name} has no executable body")
        return False
    
    for i, item_data in enumerate(items):
        # ... existing iteration setup ...
        
        # Single execution path for all loop patterns
        await self._run_loop_body(iteration_context, effective_body)
        
        # ... rest of existing logic ...
```

Apply the same pattern to `_execute_condition_based_loop`.

## Acceptance Criteria

Given a pipeline with direct plugin loops (no body defined)
When the pipeline executes 
Then each loop iteration should:
- Execute the step's plugin with proper context
- Create unique artifacts with `loop_{index}_{original_name}` pattern
- Maintain all existing loop functionality

**Test scenarios:**
- Direct plugin loop creates numbered artifacts: `loop_0_echo_output.txt`, `loop_1_echo_output.txt`, etc.
- Loop context variables (`${color}`, `${idx}`) are properly available to the plugin
- Body-based loops continue to work exactly as before (no regression)
- Mixed pipelines with both patterns work correctly
- Error handling and fail_fast behavior work in direct plugin loops
- Nested direct plugin loops work correctly

## Testing & Validation Steps

- [ ] Unit tests for synthetic body creation
- [ ] Unit tests for both loop execution methods with synthetic bodies
- [ ] Integration test verifying artifact creation in direct plugin loops
- [ ] Integration test for nested direct plugin loops
- [ ] Manual test with `test-echo-control-flow.yaml` pipeline
- [ ] Regression tests for existing body-based loops
- [ ] Performance test ensuring no overhead for body-based loops
- [ ] Edge case: pipeline_loop with loop_config (should error gracefully)

## Behavioral Contract

**Inputs:**
- StepConfig with `loop_config` and a plugin (not `pipeline_loop`)
- PipelineContext with proper loop variables set

**Outputs:**
- Multiple artifacts with `loop_{index}_` prefix
- Plugin execution for each iteration
- Context updates from each iteration properly merged
- Identical behavior to body-based loops

**Invariants:**
- `_loop_iteration_index` set before plugin execution
- All loop features (fail_fast, delay, max_iterations) work identically
- No breaking changes to existing pipelines
- Single execution path through `_run_loop_body`

## Implementation Details

### Validation Rules
1. A step cannot have both `plugin: pipeline_loop` AND a direct plugin
2. Synthetic body creation only occurs for non-`pipeline_loop` plugins
3. Empty body with `pipeline_loop` should warn (no-op loop)

### Edge Cases to Handle
- Step with `loop_config` but `plugin: pipeline_loop` and no body
- Direct plugin loop with complex configs that reference loop variables
- Nested loops where outer is body-based and inner is direct (or vice versa)

## Files to Modify

### Primary Changes
- `src/core/loop_execution_strategy.py` (~50 lines)
  - Add `_create_synthetic_body` method
  - Modify `_execute_collection_or_count_loop` 
  - Modify `_execute_condition_based_loop`
  - Update logging to indicate synthetic body usage

### Test Files
- `tests/core/test_loop_execution_strategy.py` (new test cases)
- `tests/core/test_enhanced_control_flow_integration.py` (artifact tests)

### Documentation Updates
- Update examples to showcase both patterns
- Add guidance on when to use each pattern

## Success Metrics

- Direct plugin loops work intuitively without documentation lookup
- Zero breaking changes to existing pipelines
- Performance identical between synthetic and explicit bodies
- Total implementation time < 4 hours
- Code coverage maintained or improved

## ROI Justification

**High Value:**
- Enables the syntax developers naturally expect
- Reduces cognitive load (one less concept to learn)
- Unifies two patterns into one consistent model
- Simplifies mental model of loop execution

**Low Risk:**
- Changes isolated to loop execution strategy
- Builds on existing, tested infrastructure
- Easy to revert if issues arise
- Can be rolled out with feature flag if needed

**Architecture Benefits:**
- Single execution path simplifies debugging
- Reduces code duplication
- Makes future enhancements easier
- Improves testability

This unified approach delivers a better developer experience while actually simplifying the codebase.