# Loop Examples

This directory contains examples of different loop patterns using enhanced control flow.

## Examples

### 1. For-Each Loop (`for_each_loop.yaml`)

Demonstrates iterating over a collection of files:
- Lists files in a directory
- Processes each file with validation
- Handles both valid and invalid files
- Collects results from all iterations

**Key Concepts:**
- `collection` parameter for iteration
- Custom variable names (`item_name`, `index_name`)
- Collecting results with `result_name`
- `fail_fast: false` for resilient processing

**Usage:**
```bash
pdm run praxis pipeline run for-each-loop-example --param file_directory="/data/csv"
```

### 2. Count-Based Loop (`count_loop.yaml`)

Shows retry logic with exponential backoff:
- Fixed number of iterations
- Exponential backoff calculation
- Early exit on success
- Comprehensive error handling

**Key Concepts:**
- `count` parameter for fixed iterations
- Using loop index for calculations
- Conditional steps within loops
- Breaking out of loops early

**Usage:**
```bash
pdm run praxis pipeline run count-loop-example --param api_endpoint="https://api.example.com/data"
```

### 3. While Loop (`while_loop.yaml`)

Demonstrates polling until a condition is met:
- Continues while job is not complete
- Includes timeout handling
- Multiple exit conditions
- State-based branching after loop

**Key Concepts:**
- `condition` parameter for loop continuation
- `max_iterations` as safety limit
- Complex conditions with multiple variables
- Different handlers for exit states

**Usage:**
```bash
pdm run praxis pipeline run while-loop-example --param job_id="job-123"
```

### 4. Nested Loops (`nested_loops.yaml`)

Shows matrix processing with nested iterations:
- Outer loop over data sources
- Inner loop over processing modes
- Matrix result storage
- Comprehensive analysis

**Key Concepts:**
- Loops within loops
- Matrix indexing with loop variables
- Aggregating nested results
- Complex data structures

**Usage:**
```bash
pdm run praxis pipeline run nested-loops-example --param data_sources='["source1","source2","source3"]'
```

## Programmatic Equivalents

### For-Each Loop
```python
from src.core.pipeline_builder import PipelineBuilder

pipeline = (
    PipelineBuilder("for-each-example")
    .step("list_files")
    .loop_for_each(
        "files",
        lambda b: b
            .step("validate_file")
            .branch(
                ("file_valid == true", lambda b2: b2.step("process_file")),
                ("file_valid == false", lambda b2: b2.step("log_invalid"))
            ),
        item_name="current_file",
        result_name="processed_files"
    )
    .step("generate_summary")
    .build()
)
```

### Count Loop with Retry
```python
pipeline = (
    PipelineBuilder("retry-example")
    .step("init_request")
    .loop_count(
        3,
        lambda b: b
            .step("calculate_delay")
            .step("wait_before_retry", depends_on=[("calculate_delay", "attempt > 0")])
            .step("api_call")
            .step("check_success")
            .step("break_if_success", depends_on=[("check_success", "api_success == true")]),
        index_name="attempt"
    )
    .step("process_result")
    .build()
)
```

### While Loop
```python
pipeline = (
    PipelineBuilder("polling-example")
    .step("init_monitoring")
    .loop_while(
        "job_status not in ['completed', 'failed'] and not timeout_reached",
        lambda b: b
            .step("check_status")
            .step("check_timeout")
            .step("log_progress")
            .step("wait_interval"),
        max_iterations=180
    )
    .branch(
        ("job_status == 'completed'", lambda b: b.step("handle_success")),
        ("job_status == 'failed'", lambda b: b.step("handle_failure")),
        ("timeout_reached == true", lambda b: b.step("handle_timeout"))
    )
    .step("final_report")
    .build()
)
```

## Best Practices

1. **Always set max_iterations** for while loops to prevent infinite loops
2. **Use fail_fast appropriately** - false for data processing, true for critical operations
3. **Name your loop variables clearly** - `current_file` is better than `item`
4. **Consider performance** - nested loops can be expensive with large datasets
5. **Collect results thoughtfully** - use `result_name` when you need aggregated data
6. **Handle loop errors** - plan for partial failures in collection processing

## Common Patterns

### Retry with Backoff
- Use count-based loops
- Calculate delay based on attempt number
- Include max retries limit
- Break on success

### Batch Processing
- Use for-each loops over chunks
- Set fail_fast to false
- Collect successes and failures
- Generate summary reports

### Polling/Waiting
- Use while loops with conditions
- Always set max_iterations
- Include timeout checks
- Handle all exit conditions

### Matrix Operations
- Use nested loops for 2D processing
- Track indices for position
- Build results incrementally
- Analyze complete matrix after loops