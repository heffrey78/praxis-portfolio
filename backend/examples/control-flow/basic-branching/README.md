# Basic Branching Examples

This directory contains examples of basic conditional branching patterns using enhanced control flow.

## Examples

### 1. Simple Conditional (`simple_conditional.yaml`)

Demonstrates the most basic if-then-else pattern:
- Validates input data
- Branches to either process valid data or handle errors
- Always generates a final report

**Key Concepts:**
- Using `when` conditions in `depends_on`
- Simple boolean conditions (`is_valid == true`)
- Convergence after branching

**Usage:**
```bash
pdm run praxis pipeline run simple-conditional-example --param input_data="test data"
```

### 2. Multi-Branch Quality Processing (`multi_branch.yaml`)

Shows multiple conditional branches based on quality scores:
- Analyzes data quality
- Routes to premium, standard, basic, or rejection paths
- Demonstrates complex conditions with comparisons

**Key Concepts:**
- Multiple exclusive branches
- Complex conditions with logical operators
- Accessing nested parameter values
- Handling all possible cases

**Usage:**
```bash
pdm run praxis pipeline run multi-branch-example --param data_file="/path/to/data.csv"
```

## Programmatic Equivalents

These examples can also be created using the PipelineBuilder API:

```python
from src.core.pipeline_builder import PipelineBuilder

# Simple conditional
pipeline = (
    PipelineBuilder("simple-conditional")
    .with_param("input_data", "string", required=True)
    .step("validate_input")
    .branch(
        ("is_valid == true", lambda b: b.step("process_valid_data")),
        ("is_valid == false", lambda b: b.step("handle_invalid_data"))
    )
    .step("generate_report")
    .build()
)

# Multi-branch
pipeline = (
    PipelineBuilder("multi-branch")
    .with_param("data_file", "string", required=True)
    .step("analyze_quality")
    .branch(
        ("quality_score >= 0.9", lambda b: b.step("premium_processing")),
        ("quality_score >= 0.7", lambda b: b.step("standard_processing")),
        ("quality_score >= 0.5", lambda b: b.step("basic_processing")),
        ("quality_score < 0.5", lambda b: b.step("reject_data"))
    )
    .step("consolidate_results")
    .build()
)
```

## Best Practices

1. **Always handle all cases** - Ensure every possible condition has a branch
2. **Use meaningful condition names** - `is_valid` is clearer than `x`
3. **Consider fail_on_error** - Set to false for convergence steps
4. **Document branch purposes** - Add descriptions to each branch step