# Enhanced Control Flow Cleanup Strategy

## Overview

This document outlines the strategy for implementing enhanced control flow while ensuring:
1. No legacy code remains in the codebase
2. Existing YAML pipelines continue to work
3. Tests are updated appropriately
4. The system remains stable throughout the transition

## Current State Analysis

### What's Already Implemented
- ✅ `ConditionParser` - Safe expression evaluation
- ✅ `ConditionalDependency` - Inline condition support
- ✅ `LoopConfig` - Built-in loop support in StepConfig
- ✅ DAG State integration with condition parser
- ✅ DAG Executor supports loops via LoopExecutionStrategy

### What Contains Legacy Code
- ❌ DAG Executor - Still has `.true`/`.false` regex patterns
- ❌ DAG Validator - Still parses conditional suffixes
- ❌ Connection resolution - Still handles conditional dependencies
- ❌ Tests - Many still use old syntax

### What's Missing
- ❌ PipelineBuilder implementation
- ❌ CLI generation commands
- ❌ Documentation

## Implementation Strategy

### Phase 1: Clean Up Legacy Code (PRIORITY: HIGH)

**Tasks: TASK-20250118-11**

1. **Remove Conditional Suffix Support**:
   ```python
   # Files to modify:
   - /src/core/dag_executor.py
   - /src/core/dag_validator.py
   - /src/core/connections.py
   ```

2. **Update Tests**:
   - Convert all `.true`/`.false` tests to inline conditions
   - Ensure web_scrape pipeline still works

3. **Validation**:
   ```bash
   # After changes, these should all pass:
   pdm run pytest
   pdm run praxis pipeline run web_scrape -p url="http://example.com"
   ```

### Phase 2: Implement PipelineBuilder Correctly (PRIORITY: HIGH)

**Tasks: TASK-20250118-12, TASK-20250118-01**

1. **Key Design Decisions**:
   - PipelineBuilder should NOT create `condition_if` or `loop_controller` plugins
   - Use ConditionalDependency for branching
   - Use StepConfig with loop_config for loops

2. **Example Implementation**:
   ```python
   def branch(self, *branches):
       # Instead of creating condition_if plugin:
       for condition, steps in branches:
           for step_config in steps:
               # Add conditional dependency
               step = StepConfig(
                   name=step_config["name"],
                   plugin=step_config["plugin"],
                   depends_on=[ConditionalDependency(
                       step=self._current_step.name,
                       when=condition
                   )]
               )
   ```

### Phase 3: Complete Implementation (PRIORITY: HIGH)

**Tasks: TASK-20250118-02, TASK-20250118-03, TASK-20250118-04**

1. Pipeline compiler (Python to YAML)
2. CLI commands
3. Comprehensive tests

### Phase 4: Documentation (PRIORITY: MEDIUM)

**Tasks: TASK-20250118-05 through TASK-20250118-10**

## Critical Success Factors

### 1. Maintain Working Pipeline Execution

```bash
# This MUST continue to work throughout all changes:
pdm run praxis pipeline run web_scrape -p url="http://example.com"
```

### 2. Test-Driven Cleanup

Before removing any code:
1. Identify tests that use the feature
2. Update tests to new syntax
3. Verify tests pass
4. Then remove the old code

### 3. Incremental Changes

Each PR should:
- Focus on one aspect (e.g., just DAG executor cleanup)
- Include updated tests
- Pass all existing tests
- Not break pipeline execution

## Execution Order

1. **TASK-20250118-11**: Remove legacy conditional code
   - This unblocks everything else
   - Makes the codebase cleaner
   - Forces us to use new syntax

2. **TASK-20250118-12**: Refactor PipelineBuilder design
   - Critical to get right before implementation
   - Ensures we don't perpetuate legacy patterns

3. **TASK-20250118-01**: Implement PipelineBuilder
   - Core feature for programmatic pipeline creation
   - Must use new control flow directly

4. **TASK-20250118-02**: Pipeline Compiler
   - Enables Python to YAML export

5. **TASK-20250118-03**: CLI Integration
   - User-facing features

6. **TASK-20250118-04**: Test Suite
   - Comprehensive validation

7. **Documentation tasks**: Can be done in parallel

## Validation Checklist

After each phase, ensure:

- [ ] `pdm run pytest` passes
- [ ] `pdm run praxis pipeline run web_scrape -p url="http://example.com"` works
- [ ] No references to `.true`/`.false` remain (use grep)
- [ ] No references to deleted plugins remain
- [ ] New features use enhanced control flow only

## Code Search Commands

Use these to find legacy code:

```bash
# Find .true/.false references
rg "\.true|\.false" src/ tests/

# Find condition_if references
rg "condition_if" src/ tests/

# Find loop_controller references  
rg "loop_controller" src/ tests/

# Find CONDITIONAL_DEP_REGEX
rg "CONDITIONAL_DEP_REGEX" src/
```

## Risk Mitigation

1. **Risk**: Breaking existing pipelines
   - **Mitigation**: Test with web_scrape after each change
   - **Mitigation**: Create more test pipelines using new syntax

2. **Risk**: Incomplete cleanup leaves mixed syntax
   - **Mitigation**: Use code search commands above
   - **Mitigation**: Fail tests if legacy syntax detected

3. **Risk**: PipelineBuilder creates invalid pipelines
   - **Mitigation**: Design review before implementation
   - **Mitigation**: Comprehensive test coverage

## Summary

The key insight is that we need to:
1. Clean up legacy code FIRST
2. Design PipelineBuilder to use enhanced control flow DIRECTLY
3. Never reference deleted plugins
4. Keep pipelines working throughout

This approach ensures a clean, maintainable codebase without legacy baggage.