"""Tests for the PipelineBuilder with enhanced control flow."""

import yaml

from src.core.pipeline_builder import PipelineBuilder
from src.core.step_config import ConditionalDependency, LoopConfig


class TestPipelineBuilder:
    """Test cases for PipelineBuilder."""

    def test_basic_pipeline_creation(self) -> None:
        """Test creating a basic pipeline with sequential steps."""
        pipeline = (
            PipelineBuilder("test-pipeline")
            .with_name("Test Pipeline")
            .with_description("A test pipeline")
            .with_param("input_file", "string", required=True)
            .step("read_file", config={"file": "${input_file}"})
            .step("process_data")
            .step("write_output")
            .build()
        )

        assert pipeline.id == "test-pipeline"
        assert pipeline.name == "Test Pipeline"
        assert pipeline.description == "A test pipeline"
        assert len(pipeline.params) == 1
        assert pipeline.params[0].name == "input_file"
        assert len(pipeline.steps) == 3
        assert pipeline.steps[1].depends_on == ["read_file_step_1"]
        assert pipeline.steps[2].depends_on == ["process_data_step_2"]

    def test_branch_with_enhanced_control_flow(self) -> None:
        """Test branching creates ConditionalDependency, not condition_if plugins."""
        pipeline = (
            PipelineBuilder()
            .step("check_value", config={"value": 100})
            .branch(
                ("value > 100", lambda b: None if b.step("large_handler") else None),
                ("value <= 100", lambda b: None if b.step("small_handler") else None),
            )
            .build()
        )

        # Should have 3 steps total (check_value + 2 branch steps)
        assert len(pipeline.steps) == 3

        # Branch steps should have conditional dependencies
        large_step = next(s for s in pipeline.steps if s.name == "large_handler_step_2")
        small_step = next(s for s in pipeline.steps if s.name == "small_handler_step_3")

        # Check that dependencies are ConditionalDependency objects
        assert len(large_step.depends_on) == 1
        assert isinstance(large_step.depends_on[0], ConditionalDependency)
        assert large_step.depends_on[0].step == "check_value_step_1"
        assert large_step.depends_on[0].when == "value > 100"

        assert len(small_step.depends_on) == 1
        assert isinstance(small_step.depends_on[0], ConditionalDependency)
        assert small_step.depends_on[0].step == "check_value_step_1"
        assert small_step.depends_on[0].when == "value <= 100"

        # No condition_if plugin should be created
        assert not any(s.plugin == "condition_if" for s in pipeline.steps)

    def test_loop_while_with_enhanced_control_flow(self) -> None:
        """Test while loop creates loop_config, not loop_controller plugin."""
        pipeline = (
            PipelineBuilder()
            .step("init_counter", config={"counter": 0})
            .loop_while(
                "counter < 10",
                lambda b: None
                if b.step("increment", config={"by": 1}).step("log_value")
                else None,
            )
            .build()
        )

        # Should have 2 steps (init + loop)
        assert len(pipeline.steps) == 2

        loop_step = pipeline.steps[1]
        assert loop_step.name == "while_loop_2"
        assert loop_step.plugin == "pipeline_loop"
        assert loop_step.loop_config is not None
        assert isinstance(loop_step.loop_config, LoopConfig)
        assert loop_step.loop_config.condition == "counter < 10"
        assert len(loop_step.loop_config.body) == 2

        # No loop_controller plugin should be used
        assert not any(s.plugin == "loop_controller" for s in pipeline.steps)

    def test_loop_for_each_with_enhanced_control_flow(self) -> None:
        """Test for-each loop creates loop_config with collection."""
        pipeline = (
            PipelineBuilder()
            .step("get_items", config={"source": "database"})
            .loop_for_each(
                "items",
                lambda b: None
                if b.step("process_item", config={"item": "${current_item}"}).step(
                    "save_result"
                )
                else None,
                item_name="current_item",
                index_name="idx",
            )
            .build()
        )

        loop_step = pipeline.steps[1]
        assert loop_step.plugin == "pipeline_loop"
        assert loop_step.loop_config is not None
        assert isinstance(loop_step.loop_config, LoopConfig)
        assert loop_step.loop_config.collection == "items"
        assert loop_step.loop_config.item_name == "current_item"
        assert loop_step.loop_config.index_name == "idx"
        assert len(loop_step.loop_config.body) == 2

    def test_loop_count_with_enhanced_control_flow(self) -> None:
        """Test count-based loop creates loop_config with count."""
        pipeline = (
            PipelineBuilder()
            .loop_count(
                5,
                lambda b: None
                if b.step("iteration", config={"index": "${i}"})
                else None,
                index_name="i",
            )
            .build()
        )

        loop_step = pipeline.steps[0]
        assert loop_step.plugin == "pipeline_loop"
        assert loop_step.loop_config is not None
        assert isinstance(loop_step.loop_config, LoopConfig)
        assert loop_step.loop_config.count == 5
        assert loop_step.loop_config.index_name == "i"
        assert len(loop_step.loop_config.body) == 1

    def test_parallel_execution(self) -> None:
        """Test parallel step execution."""
        pipeline = (
            PipelineBuilder()
            .step("prepare_data")
            .parallel(
                lambda b: None if b.step("process_a") else None,
                lambda b: None if b.step("process_b") else None,
                lambda b: None if b.step("process_c") else None,
            )
            .step("merge_results")
            .build()
        )

        # All parallel steps should depend on prepare_data
        process_steps = [s for s in pipeline.steps if s.name.startswith("process_")]
        assert all(s.depends_on == ["prepare_data_step_1"] for s in process_steps)

        # merge_results should depend on all parallel steps
        # Note: This would need to be implemented in the actual execution

    def test_yaml_export_with_enhanced_syntax(self) -> None:
        """Test YAML export uses enhanced control flow syntax."""
        pipeline = (
            PipelineBuilder("yaml-test")
            .with_param("threshold", "int", default=100)
            .step("read_input")
            .branch(
                ("value > threshold", lambda b: None if b.step("high_path") else None),
                ("value <= threshold", lambda b: None if b.step("low_path") else None),
            )
            .step("final_step")
            .build()
        )

        # Create a builder and test its YAML output
        builder = PipelineBuilder("yaml-test")
        builder.pipeline_id = pipeline.id
        builder.name = pipeline.name
        builder.description = pipeline.description
        builder.params = pipeline.params
        builder.steps = pipeline.steps

        yaml_str = builder.to_yaml()
        parsed = yaml.safe_load(yaml_str)

        # Check the structure
        assert parsed["id"] == "yaml-test"
        assert len(parsed["steps"]) == 4

        # Check conditional dependencies in YAML
        high_step = next(s for s in parsed["steps"] if s["name"] == "high_path_step_2")
        assert high_step["depends_on"][0]["step"] == "read_input_step_1"
        assert high_step["depends_on"][0]["when"] == "value > threshold"

    def test_complex_nested_control_flow(self) -> None:
        """Test complex nested control flow scenarios."""
        pipeline = (
            PipelineBuilder()
            .step("init")
            .branch(
                (
                    "mode == 'batch'",
                    lambda b: None
                    if b.step("prepare_batch").loop_for_each(
                        "batch_items",
                        lambda b2: None
                        if b2.step("validate_item").branch(
                            (
                                "is_valid",
                                lambda b3: None if b3.step("process_valid") else None,
                            ),
                            (
                                "not is_valid",
                                lambda b3: None if b3.step("handle_invalid") else None,
                            ),
                        )
                        else None,
                    )
                    else None,
                ),
                (
                    "mode == 'stream'",
                    lambda b: None
                    if b.step("open_stream").loop_while(
                        "has_more_data",
                        body=lambda b2: None if b2.step("process_chunk") else None,
                    )
                    else None,
                ),
            )
            .step("cleanup")
            .build()
        )

        # Verify the structure was created correctly
        assert any(s.name == "init_step_1" for s in pipeline.steps)
        assert any(s.plugin == "pipeline_loop" for s in pipeline.steps)

        # Verify no legacy plugins
        assert not any(s.plugin == "condition_if" for s in pipeline.steps)
        assert not any(s.plugin == "loop_controller" for s in pipeline.steps)
