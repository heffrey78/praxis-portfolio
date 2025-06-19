#!/usr/bin/env python3
"""
Demo of PipelineBuilder with enhanced control flow.

This example shows how to build pipelines programmatically using the new
enhanced control flow features (inline conditions and loop configs) without
relying on legacy plugins like condition_if or loop_controller.
"""

from src.core.pipeline_builder import PipelineBuilder


def create_data_processing_pipeline():
    """Create a data processing pipeline with branching and loops."""
    pipeline = (
        PipelineBuilder("data-processor")
        .with_name("Data Processing Pipeline")
        .with_description("Processes data with conditional logic and loops")
        .with_param("input_file", "string", required=True)
        .with_param("batch_size", "int", default=100)
        .with_param("mode", "string", default="batch")
        # Step 1: Load data
        .step("file_reader", config={"path": "${input_file}"})
        # Step 2: Branch based on processing mode
        .branch(
            # Branch 1: Batch processing
            (
                "mode == 'batch'",
                lambda b: b.step(
                    "batch_splitter", config={"size": "${batch_size}"}
                ).loop_for_each(
                    "batches",
                    lambda b2: b2.step("validate_batch").branch(
                        (
                            "batch_valid",
                            lambda b3: b3.step("process_batch").step("save_results"),
                        ),
                        (
                            "not batch_valid",
                            lambda b3: b3.step("log_invalid_batch").step("skip_batch"),
                        ),
                    ),
                ),
            ),
            # Branch 2: Stream processing
            (
                "mode == 'stream'",
                lambda b: b.step("stream_initializer").loop_while(
                    "has_more_data",
                    lambda b2: b2.step("read_chunk")
                    .step("process_chunk")
                    .step("check_stream_status"),
                ),
            ),
        )
        # Step 3: Aggregate results
        .step("aggregate_results")
        # Step 4: Generate report
        .step("generate_report")
        .build()
    )

    return pipeline


def create_ml_training_pipeline():
    """Create an ML training pipeline with loops and conditions."""
    pipeline = (
        PipelineBuilder("ml-trainer")
        .with_name("ML Training Pipeline")
        .with_description("Trains models with hyperparameter tuning")
        .with_param("dataset", "string", required=True)
        .with_param("max_epochs", "int", default=10)
        .with_param("early_stopping", "bool", default=True)
        # Load and prepare data
        .step("load_dataset", config={"path": "${dataset}"})
        .step("split_data", config={"train_ratio": 0.8})
        # Hyperparameter search
        .step("generate_hyperparams")
        .loop_for_each(
            "hyperparameter_sets",
            lambda b: b.step(
                "create_model", config={"params": "${current_hyperparam_set}"}
            )
            .loop_count(
                "${max_epochs}",
                lambda b2: b2.step("train_epoch")
                .step("validate")
                .branch(
                    (
                        "early_stopping and should_stop",
                        lambda b3: b3.step("break_training"),
                    ),
                    (
                        "not (early_stopping and should_stop)",
                        lambda b3: b3.step("continue_training"),
                    ),
                ),
                index_name="epoch",
            )
            .step("evaluate_model")
            .step("save_metrics"),
        )
        # Select best model
        .step("compare_models")
        .step("select_best_model")
        .step("final_evaluation")
        .build()
    )

    return pipeline


def create_parallel_processing_pipeline():
    """Create a pipeline that demonstrates parallel execution."""
    pipeline = (
        PipelineBuilder("parallel-processor")
        .with_name("Parallel Processing Pipeline")
        .with_description("Processes data in parallel branches")
        .with_param("data_source", "string", required=True)
        # Initial data loading
        .step("load_data", config={"source": "${data_source}"})
        # Process in parallel
        .parallel(
            lambda b: b.step("text_analysis").step("sentiment_scoring"),
            lambda b: b.step("entity_extraction").step("entity_linking"),
            lambda b: b.step("topic_modeling").step("cluster_analysis"),
        )
        # Merge results from all parallel branches
        .step("merge_analyses")
        .step("generate_insights")
        .build()
    )

    return pipeline


def main():
    """Generate example pipelines and export them to YAML."""
    from pathlib import Path

    # Create examples directory
    examples_dir = Path("examples/generated_pipelines")
    examples_dir.mkdir(parents=True, exist_ok=True)

    # Generate pipelines
    pipelines = {
        "data_processing": create_data_processing_pipeline(),
        "ml_training": create_ml_training_pipeline(),
        "parallel_processing": create_parallel_processing_pipeline(),
    }

    # Export to YAML
    for name, pipeline in pipelines.items():
        # Create builder to export YAML
        builder = PipelineBuilder()
        builder.pipeline_id = pipeline.id
        builder.name = pipeline.name
        builder.description = pipeline.description
        builder.params = pipeline.params
        builder.steps = pipeline.steps

        yaml_path = examples_dir / f"{name}.yaml"
        builder.to_yaml(yaml_path)

        print(f"Generated {name} pipeline:")
        print(f"  - ID: {pipeline.id}")
        print(f"  - Steps: {len(pipeline.steps)}")
        print(f"  - Saved to: {yaml_path}")
        print()

    # Show one example YAML
    print("Example YAML output (data_processing.yaml):")
    print("-" * 60)
    with (examples_dir / "data_processing.yaml").open() as f:
        print(f.read())


if __name__ == "__main__":
    main()
