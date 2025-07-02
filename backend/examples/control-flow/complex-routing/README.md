# Complex Routing Examples

This directory contains advanced examples of complex routing patterns using enhanced control flow.

## Examples

### 1. Dynamic Routing (`dynamic_routing.yaml`)

Demonstrates intelligent content routing based on multiple factors:
- Content type detection (video, image, text)
- Size-based routing decisions
- Priority-based processing paths
- Multiple routing rules with fallback
- Post-processing based on routing decisions

**Key Concepts:**
- Rule-based routing engine
- Complex conditions combining multiple variables
- Fallback processing for edge cases
- Convergence with routing metadata

**Usage:**
```bash
pdm run praxis pipeline run dynamic-routing-example --param content_path="/path/to/content" --param priority="high"
```

### 2. Conditional Aggregation (`conditional_aggregation.yaml`)

Shows multi-source data aggregation with quality-based processing:
- Parallel processing of multiple sources
- Quality assessment and thresholds
- Conditional data recovery
- Strategy-based aggregation
- Confidence-based enrichment

**Key Concepts:**
- Loop-based parallel source processing
- Multi-level quality conditions
- Aggregation strategies (weighted, average, consensus)
- Confidence-driven post-processing

**Usage:**
```bash
pdm run praxis pipeline run conditional-aggregation-example --param data_sources='[{"name":"source1","weight":0.5},{"name":"source2","weight":0.3}]'
```

### 3. Cascading Decisions (`cascading_decisions.yaml`)

Demonstrates multi-stage decision trees with early exits:
- Risk assessment with cascading evaluations
- Early exits for clear cases
- Progressive depth based on risk level
- Multiple decision paths with different outcomes
- Complex re-evaluation logic

**Key Concepts:**
- Early exit patterns
- Progressive assessment depth
- Decision cascades with dependencies
- Risk-based branching
- Aggregated decision tracking

**Usage:**
```bash
pdm run praxis pipeline run cascading-decisions-example --param entity_id="entity-123" --param assessment_level="comprehensive"
```

## Advanced Patterns

### Dynamic Routing Pattern
```yaml
# Define routing rules
config:
  rules:
    - condition: "type == 'A' and size > threshold"
      route: "heavy_processor"
    - condition: "type == 'A'"
      route: "standard_processor"
    - default: "generic_processor"

# Route to appropriate processor
depends_on:
  - step: router
    when: "selected_route == 'heavy_processor'"
```

### Quality-Based Aggregation
```yaml
# Process only high-quality sources
depends_on:
  - step: quality_check
    when: "quality_score >= min_threshold"

# Different handling for quality levels
- high_quality: "quality >= 0.9"
- medium_quality: "quality >= 0.7"
- low_quality: "quality < 0.7"
```

### Cascading Decisions
```yaml
# Early exit
depends_on:
  - step: initial_check
    when: "is_blacklisted == true"

# Progressive depth
- quick_check: "risk_level == 'low'"
- standard_check: "risk_level == 'medium'"
- deep_analysis: "risk_level in ['high', 'critical']"
```

## Programmatic Examples

### Dynamic Router
```python
from src.core.pipeline_builder import PipelineBuilder

pipeline = (
    PipelineBuilder("dynamic-router")
    .step("analyze_content")
    .step("determine_route", config={
        "rules": [
            {"condition": "size > 1000000", "route": "large"},
            {"condition": "size > 1000", "route": "medium"},
            {"default": "small"}
        ]
    })
    .branch(
        ("selected_route == 'large'", lambda b: b.step("large_processor")),
        ("selected_route == 'medium'", lambda b: b.step("medium_processor")),
        ("selected_route == 'small'", lambda b: b.step("small_processor"))
    )
    .step("merge_results")
    .build()
)
```

### Conditional Aggregator
```python
pipeline = (
    PipelineBuilder("conditional-aggregator")
    .step("init_aggregation")
    .loop_for_each(
        "data_sources",
        lambda b: b
            .step("fetch_data", fail_on_error=False)
            .step("validate_data", depends_on=[("fetch_data", "status == 'success'")])
            .step("assess_quality", depends_on=[("validate_data", "valid == true")])
            .branch(
                ("quality >= 0.8", lambda b2: b2.step("process_high_quality")),
                ("quality >= 0.5", lambda b2: b2.step("process_medium_quality")),
                ("quality < 0.5", lambda b2: b2.step("attempt_recovery"))
            ),
        result_name="processed_sources"
    )
    .step("aggregate_results")
    .branch(
        ("confidence >= 0.8", lambda b: b.step("enrich_data")),
        ("confidence >= 0.5", lambda b: b.step("validate_further")),
        ("confidence < 0.5", lambda b: b.step("flag_for_review"))
    )
    .build()
)
```

## Best Practices

1. **Design for Clarity**: Complex routing should still be understandable
2. **Handle All Cases**: Ensure every possible path has a handler
3. **Use Meaningful Names**: Route names should indicate their purpose
4. **Consider Performance**: Complex routing can add latency
5. **Add Observability**: Include logging and metrics for route decisions
6. **Test Edge Cases**: Complex routing often has subtle edge cases

## Common Pitfalls

1. **Overlapping Conditions**: Ensure routing conditions are mutually exclusive
2. **Missing Fallbacks**: Always include default/fallback routes
3. **Circular Dependencies**: Be careful with re-routing scenarios
4. **State Management**: Complex routing may need careful state tracking
5. **Error Propagation**: Consider how errors affect routing decisions

## Performance Considerations

- Route determination should be fast
- Consider caching routing decisions
- Minimize condition evaluation complexity
- Use early exits to skip unnecessary work
- Monitor routing distribution for optimization