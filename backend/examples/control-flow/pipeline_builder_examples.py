"""
Pipeline Builder Examples

This module demonstrates how to programmatically create pipelines with
enhanced control flow using the PipelineBuilder API.
"""

from pathlib import Path

from src.core.pipeline_builder import PipelineBuilder


def create_simple_conditional_pipeline():
    """Create a simple if-then-else pipeline."""
    return (
        PipelineBuilder("simple-conditional")
        .with_name("Simple Conditional Pipeline")
        .with_description("Demonstrates basic conditional execution")
        .with_param("threshold", "float", default=0.5)
        .with_param("input_data", "string", required=True)
        .step("analyze", config={"data": "${input_data}"})
        .branch(
            (
                "score > threshold",
                lambda b: b.step("high_score_handler").step("premium_processing"),
            ),
            (
                "score <= threshold",
                lambda b: b.step("low_score_handler").step("basic_processing"),
            ),
        )
        .step("generate_report")
        .build()
    )


def create_retry_pipeline():
    """Create a pipeline with retry logic."""
    return (
        PipelineBuilder("api-retry")
        .with_name("API Call with Retry")
        .with_description("Retries API calls with exponential backoff")
        .with_param("api_url", "string", required=True)
        .with_param("max_retries", "int", default=3)
        .step("prepare_request", config={"url": "${api_url}"})
        .loop_count(
            "${max_retries}",
            lambda b: b.step(
                "calculate_delay", config={"formula": "2 ** attempt", "base": 1}
            )
            .step("wait", depends_on=[("calculate_delay", "attempt > 0")])
            .step("api_call", fail_on_error=False)
            .step("check_response")
            .step(
                "break_on_success", depends_on=[("check_response", "success == true")]
            ),
            index_name="attempt",
        )
        .step("process_response")
        .build()
    )


def create_data_processing_pipeline():
    """Create a complex data processing pipeline."""
    return (
        PipelineBuilder("data-processor")
        .with_name("Multi-Stage Data Processor")
        .with_description("Process data with quality checks and transformations")
        .with_param("data_sources", "list", required=True)
        .with_param("quality_threshold", "float", default=0.8)
        .with_param("output_format", "string", default="parquet")
        # Stage 1: Load and validate sources
        .step("init_processing")
        .loop_for_each(
            "data_sources",
            lambda b: b.step("load_source")
            .step("validate_schema")
            .step("assess_quality")
            .branch(
                (
                    "quality_score >= quality_threshold",
                    lambda b2: b2.step("mark_valid"),
                ),
                (
                    "quality_score < quality_threshold",
                    lambda b2: b2.step("attempt_repair").step("revalidate"),
                ),
            ),
            item_name="source",
            result_name="validated_sources",
        )
        # Stage 2: Transform valid sources
        .step(
            "filter_valid",
            config={"sources": "${validated_sources}", "filter": "status == 'valid'"},
        )
        .parallel(
            lambda b: b.step("normalize_data"),
            lambda b: b.step("enrich_data"),
            lambda b: b.step("calculate_metrics"),
        )
        # Stage 3: Aggregate and output
        .step("aggregate_results")
        .branch(
            ("output_format == 'parquet'", lambda b: b.step("write_parquet")),
            ("output_format == 'csv'", lambda b: b.step("write_csv")),
            ("output_format == 'json'", lambda b: b.step("write_json")),
        )
        .step("generate_summary")
        .build()
    )


def create_ml_pipeline():
    """Create a machine learning pipeline with model selection."""
    return (
        PipelineBuilder("ml-training")
        .with_name("AutoML Pipeline")
        .with_description("Train multiple models and select the best")
        .with_param("dataset", "string", required=True)
        .with_param("target_metric", "string", default="accuracy")
        .with_param("models", "list", default=["logistic", "random_forest", "xgboost"])
        # Data preparation
        .step("load_data", config={"path": "${dataset}"})
        .step("exploratory_analysis")
        .branch(
            ("has_missing_values", lambda b: b.step("impute_missing")),
            ("has_outliers", lambda b: b.step("handle_outliers")),
            ("is_imbalanced", lambda b: b.step("balance_classes")),
        )
        .step("feature_engineering")
        .step("split_data", config={"test_size": 0.2})
        # Model training loop
        .loop_for_each(
            "models",
            lambda b: b.step("init_model")
            .step("hyperparameter_search", config={"cv_folds": 5, "n_trials": 20})
            .step("train_best_model")
            .step("evaluate", config={"metrics": ["accuracy", "f1", "auc"]})
            .step("save_results"),
            item_name="model_type",
            result_name="model_results",
        )
        # Model selection
        .step("compare_models", config={"metric": "${target_metric}"})
        .step("select_best")
        .branch(
            ("best_score > 0.9", lambda b: b.step("deploy_model")),
            ("best_score > 0.8", lambda b: b.step("manual_review")),
            ("best_score <= 0.8", lambda b: b.step("retrain_ensemble")),
        )
        .step("generate_report")
        .build()
    )


def create_deployment_pipeline():
    """Create a CI/CD deployment pipeline."""
    return (
        PipelineBuilder("deployment")
        .with_name("Application Deployment")
        .with_description("Deploy application with safety checks")
        .with_param("environment", "string", required=True)
        .with_param("version", "string", required=True)
        .with_param("strategy", "string", default="rolling")
        # Pre-deployment checks
        .step("validate_version")
        .step("check_dependencies")
        .parallel(
            lambda b: b.step("security_scan"),
            lambda b: b.step("license_check"),
            lambda b: b.step("performance_baseline"),
        )
        # Environment-specific deployment
        .branch(
            (
                "environment == 'dev'",
                lambda b: b.step("deploy_dev", config={"strategy": "recreate"}),
            ),
            (
                "environment == 'staging'",
                lambda b: b.step("deploy_staging", config={"strategy": "${strategy}"})
                .step("run_integration_tests")
                .branch(
                    ("tests_passed", lambda b2: b2.step("promote_to_prod_candidate")),
                    ("not tests_passed", lambda b2: b2.step("rollback_staging")),
                ),
            ),
            (
                "environment == 'prod'",
                lambda b: b.step("request_approval")
                .step("create_backup")
                .step(
                    "deploy_prod",
                    config={"strategy": "${strategy}", "canary_percentage": 10},
                )
                .loop_while(
                    "not deployment_complete",
                    lambda b2: b2.step("check_health")
                    .step("check_metrics")
                    .branch(
                        (
                            "health_ok and metrics_ok",
                            lambda b3: b3.step(
                                "increase_traffic", config={"increment": 10}
                            ),
                        ),
                        (
                            "not (health_ok and metrics_ok)",
                            lambda b3: b3.step("pause_rollout").step("alert_ops"),
                        ),
                    )
                    .step("wait", config={"seconds": 60}),
                    max_iterations=10,
                ),
            ),
        )
        # Post-deployment
        .step("verify_deployment")
        .step("update_monitoring")
        .step("notify_stakeholders")
        .build()
    )


def create_nested_pipeline():
    """Create a pipeline with nested control structures."""
    return (
        PipelineBuilder("nested-processor")
        .with_name("Nested Loop and Branch Example")
        .with_description("Demonstrates complex nested control flow")
        .with_param("categories", "list", required=True)
        .with_param("items_per_category", "dict", required=True)
        .loop_for_each(
            "categories",
            lambda b: b.step("load_category")
            .branch(
                (
                    "category_type == 'premium'",
                    lambda b2: b2.step("apply_premium_rules").loop_for_each(
                        "items_per_category[category]",
                        lambda b3: b3.step("validate_premium_item")
                        .step("calculate_premium_price")
                        .step("apply_discounts"),
                        item_name="item",
                    ),
                ),
                (
                    "category_type == 'standard'",
                    lambda b2: b2.step("apply_standard_rules").loop_for_each(
                        "items_per_category[category]",
                        lambda b3: b3.step("validate_standard_item").step(
                            "calculate_standard_price"
                        ),
                        item_name="item",
                    ),
                ),
            )
            .step("summarize_category"),
            item_name="category",
            result_name="category_results",
        )
        .step("aggregate_all_categories")
        .step("generate_report")
        .build()
    )


def save_all_examples():
    """Save all example pipelines to YAML files."""
    examples_dir = Path("examples/control-flow/generated")
    examples_dir.mkdir(parents=True, exist_ok=True)

    examples = {
        "simple_conditional": create_simple_conditional_pipeline(),
        "retry_pattern": create_retry_pipeline(),
        "data_processing": create_data_processing_pipeline(),
        "ml_training": create_ml_pipeline(),
        "deployment": create_deployment_pipeline(),
        "nested_control": create_nested_pipeline(),
    }

    for name, pipeline in examples.items():
        output_path = examples_dir / f"{name}.yaml"
        pipeline.to_yaml(output_path)
        print(f"Saved {name} to {output_path}")


if __name__ == "__main__":
    # Example: Create and print a simple pipeline
    pipeline = create_simple_conditional_pipeline()
    print("Simple Conditional Pipeline:")
    print(pipeline.to_yaml())

    # Save all examples
    save_all_examples()
