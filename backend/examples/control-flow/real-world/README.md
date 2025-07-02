# Real-World Pipeline Examples

This directory contains production-ready pipeline examples demonstrating enhanced control flow in real-world scenarios.

## Examples

### 1. ETL Pipeline (`etl_pipeline.yaml`)

A comprehensive Extract, Transform, Load pipeline for customer data:

**Features:**
- Incremental data extraction
- Data quality validation with quarantine
- Batch processing with error handling
- Staging table pattern with rollback
- Reconciliation and audit trails
- Automated reporting and alerting

**Key Patterns:**
- Conditional quarantine for bad data
- Loop-based batch transformation
- Conditional merge or rollback
- Multi-channel report distribution

**Usage:**
```bash
pdm run praxis pipeline run etl-pipeline-example \
  --param source_database="postgresql://source-db" \
  --param target_warehouse="snowflake://warehouse"
```

### 2. ML Training Pipeline (`ml_training_pipeline.yaml`)

Production ML model training with automated hyperparameter tuning:

**Features:**
- Data validation and balancing
- Automated feature engineering
- Bayesian hyperparameter optimization
- Model fairness validation
- A/B deployment with canary
- Automated monitoring setup

**Key Patterns:**
- Early stopping in hyperparameter search
- Conditional data balancing
- Multi-criteria model validation
- Environment-specific deployment

**Usage:**
```bash
pdm run praxis pipeline run ml-training-pipeline-example \
  --param training_data_path="s3://data/training.parquet" \
  --param deployment_target="staging"
```

### 3. Microservices Deployment (`microservices_deployment.yaml`)

Kubernetes microservices deployment with canary releases:

**Features:**
- Dependency-ordered deployment
- Progressive canary rollout
- Automated rollback on failure
- Service mesh configuration
- Integration testing
- Multi-wave deployments

**Key Patterns:**
- Nested loops for wave deployments
- Progressive traffic shifting
- Conditional rollback logic
- Parallel service building

**Usage:**
```bash
pdm run praxis pipeline run microservices-deployment-example \
  --param services_config="./services.yaml" \
  --param environment="staging" \
  --param deployment_strategy="canary"
```

## Production Patterns Demonstrated

### Error Handling and Recovery
- Try-catch-compensate patterns
- Graceful degradation
- Automatic rollback mechanisms
- Manual intervention queuing

### Performance Optimization
- Parallel processing where possible
- Batch operations for efficiency
- Early termination conditions
- Resource-aware scheduling

### Monitoring and Observability
- Comprehensive logging at each step
- Metrics collection and analysis
- Automated alerting setup
- Audit trail maintenance

### Safety and Reliability
- Pre-flight checks
- Health verification loops
- Reconciliation steps
- Rollback capabilities

## Best Practices Illustrated

1. **Defensive Programming**
   - Validate inputs early
   - Handle partial failures gracefully
   - Always have rollback plans

2. **Progressive Deployment**
   - Start with small traffic percentages
   - Monitor key metrics continuously
   - Automate rollback triggers

3. **Comprehensive Testing**
   - Unit test individual components
   - Integration test the full pipeline
   - Performance test under load

4. **Clear Observability**
   - Log all decisions and actions
   - Track metrics at each step
   - Generate human-readable reports

## Adapting for Your Use Case

These examples can be adapted by:

1. **Modifying Parameters**
   - Adjust thresholds and limits
   - Change deployment strategies
   - Configure different endpoints

2. **Adding/Removing Steps**
   - Insert custom validation
   - Add organization-specific checks
   - Remove unnecessary features

3. **Changing Plugins**
   - Replace with your implementations
   - Use different tool integrations
   - Add custom business logic

## Performance Considerations

- **ETL Pipeline**: Optimize batch sizes based on memory constraints
- **ML Pipeline**: Balance search iterations vs. model quality
- **Deployment Pipeline**: Adjust canary percentages based on risk tolerance

## Security Notes

- Store credentials in secure vaults
- Use service accounts with minimal permissions
- Encrypt sensitive data in transit and at rest
- Audit all access and modifications

## Testing These Examples

Each pipeline should be tested in a non-production environment:

```bash
# Dry run mode (if supported by plugins)
pdm run praxis pipeline run <pipeline-id> --dry-run

# Test with small datasets
pdm run praxis pipeline run <pipeline-id> --param test_mode=true

# Validate pipeline structure
pdm run praxis pipeline validate <pipeline-yaml>
```

## Contributing

When adding new real-world examples:
1. Ensure they solve actual production problems
2. Include comprehensive error handling
3. Document all assumptions and requirements
4. Provide clear usage instructions
5. Test thoroughly in realistic conditions