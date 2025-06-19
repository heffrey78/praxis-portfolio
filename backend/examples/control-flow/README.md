# Enhanced Control Flow Examples

This directory contains comprehensive examples demonstrating the enhanced control flow features in Praxis pipelines.

## Directory Structure

```
control-flow/
├── basic-branching/     # Simple conditional patterns
├── loops/              # Different loop types and patterns
├── complex-routing/    # Advanced routing and error handling
└── real-world/        # Production-ready pipeline examples
```

## Example Categories

### 1. Basic Branching (`basic-branching/`)

Start here to learn fundamental conditional patterns:
- **Simple Conditional**: Basic if-then-else logic
- **Multi-Branch**: Multiple exclusive paths based on conditions

Perfect for: Learning syntax, understanding conditional dependencies

### 2. Loops (`loops/`)

Explore different iteration patterns:
- **For-Each Loop**: Iterate over collections
- **Count Loop**: Fixed number of iterations
- **While Loop**: Continue until condition is met
- **Nested Loops**: Loops within loops

Perfect for: Batch processing, retries, polling, matrix operations

### 3. Complex Routing (`complex-routing/`)

Advanced control flow patterns:
- **Parallel Branches**: Concurrent execution with conditional convergence
- **Dynamic Routing**: Runtime path selection
- **Error Recovery**: Compensation and rollback patterns

Perfect for: Production pipelines, error handling, performance optimization

### 4. Real-World Examples (`real-world/`)

Production-ready pipeline templates:
- **ETL Pipeline**: Data extraction, transformation, and loading
- **ML Training**: Model training with hyperparameter optimization
- **Microservices Deployment**: Kubernetes deployment with canary releases

Perfect for: Starting points for real projects, best practices reference

## Quick Start

### Running Examples

All examples can be run using the Praxis CLI:

```bash
# Basic example
pdm run praxis pipeline run simple-conditional-example --param input_data="test"

# With custom parameters
pdm run praxis pipeline run etl-pipeline-example \
  --param source_database="postgresql://localhost/source" \
  --param target_warehouse="postgresql://localhost/target"
```

### Creating Your Own

Use PipelineBuilder for programmatic creation:

```python
from src.core.pipeline_builder import PipelineBuilder

pipeline = (
    PipelineBuilder("my-pipeline")
    .step("validate")
    .branch(
        ("is_valid", lambda b: b.step("process")),
        ("not is_valid", lambda b: b.step("handle_error"))
    )
    .step("report")
    .build()
)
```

Or write YAML directly:

```yaml
steps:
  - name: validate
    plugin: validator
    
  - name: process
    plugin: processor
    depends_on:
      - step: validate
        when: "is_valid == true"
```

## Feature Summary

### Inline Conditions
- Direct conditions in `depends_on`
- Rich expression support
- Access to full pipeline context

### Native Loops
- For-each over collections
- Count-based iterations
- While conditions
- Early exit support

### Advanced Control
- Parallel execution
- Dynamic routing
- Error compensation
- Nested structures

## Best Practices

1. **Start Simple**: Begin with basic examples and gradually increase complexity
2. **Test Thoroughly**: Test all conditional branches and edge cases
3. **Handle Errors**: Always plan for failure scenarios
4. **Document Intent**: Use descriptive names and comments
5. **Monitor Performance**: Be aware of loop iterations and parallel execution

## Learning Path

1. **Beginners**: Start with `basic-branching/simple_conditional.yaml`
2. **Intermediate**: Explore `loops/for_each_loop.yaml` and `loops/count_loop.yaml`
3. **Advanced**: Study `complex-routing/dynamic_routing.yaml`
4. **Production**: Reference `real-world/` examples for complete solutions

## Common Use Cases

### Data Processing
- Validate → Process valid / Handle invalid → Report
- See: `basic-branching/simple_conditional.yaml`

### Batch Operations
- Load items → Process each → Aggregate results
- See: `loops/for_each_loop.yaml`

### Retry Logic
- Try operation → Check success → Retry with backoff
- See: `loops/count_loop.yaml`

### Deployment
- Build → Test → Deploy to staging → Validate → Promote to production
- See: `real-world/microservices_deployment.yaml`

## Troubleshooting

### Condition Not Working
1. Check variable exists in context
2. Verify correct syntax (strings need quotes)
3. Use context_debugger plugin to inspect

### Loop Not Iterating
1. Ensure collection exists and is not empty
2. Check max_iterations limit
3. Verify loop type matches your need

### Performance Issues
1. Limit parallel execution
2. Optimize loop body operations
3. Consider batching strategies

## Contributing

To add new examples:
1. Choose appropriate category directory
2. Follow naming convention: `feature_description.yaml`
3. Include comprehensive comments
4. Add entry to category README
5. Test example thoroughly

## Related Documentation

- [Enhanced Control Flow Guide](../../docs/enhanced-control-flow-guide.md)
- [Quick Reference](../../docs/enhanced-control-flow-quick-reference.md)
- [API Reference](../../docs/api-reference.md)

## Support

For questions or issues:
1. Check example comments and README files
2. Refer to main documentation
3. Review test files for additional patterns
4. Open an issue with a minimal reproduction