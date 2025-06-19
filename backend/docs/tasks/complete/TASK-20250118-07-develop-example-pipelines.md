# TASK-20250118-07 - Develop Example Pipelines Showcasing Control Flow

Status: COMPLETED
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-18
Updated: 2025-01-18
Completed: 2025-01-18

## User Story

As a developer
I want example pipelines demonstrating control flow features
So that I can learn by example and adapt patterns to my needs

## Acceptance Criteria

- Examples cover all control flow features
- Range from simple to complex scenarios
- Include real-world use cases
- Well-commented and documented
- Executable and tested
- Show both YAML and programmatic approaches
- Include anti-patterns to avoid

## Testing & Validation Steps

- Verify all examples execute successfully
- Test with various input data
- Ensure examples are educational
- Get feedback from users
- Validate performance characteristics
- Check examples stay up-to-date

## Behavioral Contract

### Inputs
- Control flow feature specifications
- Common use case patterns
- User feedback on needed examples

### Outputs
- Example pipeline YAML files
- Example Python pipeline definitions
- README files explaining each example
- Test data for examples

### State Transitions
- Examples demonstrate various state transitions
- Show how context flows through control structures
- Illustrate error handling

### Integration Points
- All control flow features
- Pipeline execution system
- Documentation references
- Test infrastructure

## Parent/Sub Tasks

- Parent Task: Enhanced Control Flow Implementation Plan
- Depends on: Implementation tasks
- Sub Tasks:
  - Create basic branching examples
  - Develop complex routing examples
  - Build loop pattern examples
  - Create nested control flow examples
  - Add real-world scenarios
  - Document anti-patterns

## Cross-Task Validation

- Must use all implemented features
- Should align with documentation
- Examples referenced in guides
- Used in testing scenarios

## Completion Notes

Successfully created a comprehensive set of example pipelines demonstrating enhanced control flow features:

### Created Examples Structure

1. **Basic Branching** (`examples/control-flow/basic-branching/`)
   - `simple_conditional.yaml` - Basic if-then-else pattern
   - `multi_branch.yaml` - Multiple conditional branches based on quality scores
   - `README.md` - Documentation with usage and programmatic equivalents

2. **Loops** (`examples/control-flow/loops/`)
   - `for_each_loop.yaml` - File processing with collection iteration
   - `count_loop.yaml` - API retry with exponential backoff
   - `while_loop.yaml` - Job status polling with timeout
   - `nested_loops.yaml` - Matrix processing with nested iterations
   - `README.md` - Comprehensive loop patterns documentation

3. **Complex Routing** (`examples/control-flow/complex-routing/`)
   - `parallel_branches.yaml` - Multi-channel analysis with conditional convergence
   - `dynamic_routing.yaml` - Adaptive processing based on runtime characteristics
   - `error_recovery.yaml` - Transaction processing with compensation logic
   - `README.md` - Advanced patterns and best practices

4. **Real-World Examples** (`examples/control-flow/real-world/`)
   - `etl_pipeline.yaml` - Production ETL with validation and rollback
   - `ml_training_pipeline.yaml` - ML model training with hyperparameter optimization
   - `microservices_deployment.yaml` - Kubernetes deployment with canary releases
   - `README.md` - Production patterns and adaptation guide

5. **Main Documentation** (`examples/control-flow/README.md`)
   - Overview of all examples
   - Learning path recommendations
   - Quick start guide
   - Troubleshooting tips

### Key Features Demonstrated

- **All Control Flow Features**: Inline conditions, for-each loops, count loops, while loops, nested structures
- **Progressive Complexity**: From simple branching to production-ready pipelines
- **Real-World Patterns**: ETL, ML training, microservices deployment
- **Best Practices**: Error handling, compensation, monitoring, rollback
- **Both Formats**: YAML examples with programmatic PipelineBuilder equivalents

### Documentation Quality

- Comprehensive comments in YAML files
- Detailed README files for each category
- Usage examples with actual commands
- Troubleshooting sections
- Cross-references to main documentation

All examples are well-structured, educational, and ready for developers to learn from and adapt to their needs.