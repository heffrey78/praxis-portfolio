# Legacy Code Removal Checklist

## Overview

This checklist ensures complete removal of all legacy control flow code from the Praxis backend.

## Pre-Removal Validation

Run these commands BEFORE starting to establish a baseline:

```bash
# Count current occurrences
echo "=== Legacy Pattern Counts ==="
echo "'.true/.false' patterns:"
rg '\.true|\.false' src/ --type py | wc -l

echo "CONDITIONAL_DEP_REGEX:"
rg 'CONDITIONAL_DEP_REGEX' src/ | wc -l

echo "Deleted plugins:"
rg 'condition_if|loop_controller' src/ | wc -l

# Save detailed results
rg '\.true|\.false' src/ --type py > legacy_patterns_before.txt
```

## Files to Modify

### 1. ✅ `/src/core/connections.py`
- [ ] Remove line 31: `CONDITIONAL_DEP_REGEX = re.compile(...)`
- [ ] Remove lines 450-458: Conditional dependency parsing block
- [ ] Run: `pdm run pytest tests/core/test_connections.py`
- [ ] Verify: `rg 'CONDITIONAL_DEP_REGEX' src/core/connections.py` returns nothing

### 2. ✅ `/src/core/dag_validator.py`
- [ ] Update line 102: Remove `.true` from comment
- [ ] Run: `pdm run pytest tests/core/test_dag_validator.py`
- [ ] Verify: `rg '\.true' src/core/dag_validator.py` returns nothing

### 3. ✅ `/src/core/dag_executor.py`
- [ ] Remove line 823: Obsolete comment about condition_if
- [ ] Run: `pdm run pytest tests/core/test_dag_executor.py`
- [ ] Verify: `rg 'condition_if' src/core/dag_executor.py` returns nothing

## Test Updates Required

Search for tests using old syntax:

```bash
# Find test files that might need updates
rg '\.true|\.false' tests/ --type py
rg 'condition_if|loop_controller' tests/ --type py
```

For each test found:
- [ ] Update to use `ConditionalDependency` with `when` clause
- [ ] Remove any references to deleted plugins
- [ ] Ensure test still validates the intended behavior

## Post-Removal Validation

### 1. Verify Complete Removal

```bash
# These should ALL return 0 results:
echo "=== Checking for legacy patterns ==="
rg '\.true|\.false' src/core/ --type py
rg 'CONDITIONAL_DEP_REGEX' src/core/
rg 'condition_if|loop_controller' src/core/ --type py

# This SHOULD find results (new system):
echo "=== Verifying new system present ==="
rg 'ConditionalDependency' src/core/ | wc -l
rg 'ConditionParser' src/core/ | wc -l
```

### 2. Run Full Test Suite

```bash
# All tests must pass
pdm run pytest -xvs

# Run with coverage to ensure no dead code
pdm run pytest --cov=src/core --cov-report=term-missing
```

### 3. Test Real Pipelines

```bash
# Test existing pipeline
pdm run praxis pipeline run web_scrape -p url="http://example.com" --debug

# Create and test a pipeline with conditions
cat > test_conditions.yaml << 'EOF'
id: test_conditions
name: Test Conditional Flow
steps:
  - name: check_value
    plugin: data_extractor
    config:
      data: {"value": 150}
      
  - name: high_value
    plugin: display_message
    depends_on:
      - step: check_value
        when: "value > 100"
    config:
      message: "High value detected"
      
  - name: low_value
    plugin: display_message
    depends_on:
      - step: check_value
        when: "value <= 100"
    config:
      message: "Low value detected"
EOF

pdm run praxis pipeline run test_conditions --debug
```

## What We're Keeping

These are part of the NEW system and should NOT be removed:

1. **ConditionalDependency class** - The new way to express conditions
2. **ConditionParser class** - Evaluates inline conditions
3. **Loop support in StepConfig** - Built-in loop functionality
4. **LoopExecutionStrategy** - Executes loops

## Common Pitfalls

1. **Don't remove ConditionalDependency** - This is the new system!
2. **Don't remove is_conditional** - Used by the new system
3. **Don't remove condition_expr** - Part of inline conditions
4. **Don't break imports** - Remove unused imports after code removal

## Final Verification

Create this test file to ensure legacy syntax is rejected:

```python
# tests/core/test_no_legacy_syntax.py
import pytest
from src.core.dag_validator import DAGValidator
from src.core.step_config import StepConfig

def test_legacy_syntax_rejected():
    """Ensure legacy .true/.false syntax is not supported."""
    validator = DAGValidator()
    
    # This should NOT work anymore
    step = StepConfig(
        name="test_step",
        plugin="test_plugin",
        depends_on=["previous_step.true"]  # Legacy syntax
    )
    
    # Depending on implementation, this might raise an error
    # or the dependency might not be recognized as conditional
    # Either way, the legacy behavior should not work
```

## Sign-off Checklist

- [ ] All legacy patterns removed (verified by grep)
- [ ] All tests updated and passing
- [ ] Real pipelines tested successfully
- [ ] No performance regression
- [ ] Code review completed
- [ ] Documentation updated if needed

## Rollback Information

If rollback needed:
- Git commit before changes: ________
- Specific files changed: connections.py, dag_validator.py, dag_executor.py
- Tests that were updated: ________