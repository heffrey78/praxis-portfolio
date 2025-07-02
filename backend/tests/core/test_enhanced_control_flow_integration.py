"""Integration tests for enhanced control flow features."""

from unittest.mock import Mock

import pytest

from src.core.context import PipelineContext
from src.core.dag_state import DAGState
from src.core.dag_validator import DAGValidator, ParsedDependency
from src.core.loop_execution_strategy import LoopExecutionStrategy
from src.core.step_config import ConditionalDependency, LoopConfig, StepConfig
from src.core.step_registry import StepRegistry


class TestEnhancedControlFlowIntegration:
    """Integration tests for control flow execution."""

    def test_condition_parser_integration(self):
        """Test condition parser with real context evaluation."""
        from src.core.condition_parser import ConditionParser

        # Create a simple context
        context = {"value": 75, "items": ["a", "b", "c"], "counter": 0, "threshold": 50}

        parser = ConditionParser()

        # Test various real-world conditions
        assert parser.evaluate("value > 50", context) is True
        assert parser.evaluate("value <= 50", context) is False
        assert parser.evaluate("value > 50 and counter == 0", context) is True
        assert parser.evaluate("'a' in items", context) is True
        # Note: len() is not allowed in conditions for security reasons

        # Test with missing values
        assert parser.evaluate("missing_key == null", context) is True
        assert parser.evaluate("missing_key != null", context) is False

    def test_loop_config_validation(self):
        """Test loop configuration validation."""
        # Valid for-each loop
        loop1 = LoopConfig(collection="my_list", item_name="item")
        assert loop1.collection == "my_list"
        assert loop1.item_name == "item"

        # Valid count loop
        loop2 = LoopConfig(count=5)
        assert loop2.count == 5

        # Valid while loop
        loop3 = LoopConfig(condition="counter < 10", max_iterations=100)
        assert loop3.condition == "counter < 10"
        assert loop3.max_iterations == 100

    def test_parsed_dependency_creation(self):
        """Test ParsedDependency creation and properties."""
        # Simple dependency
        dep1 = ParsedDependency(step_name="step1", is_conditional=False)
        assert dep1.step_name == "step1"
        assert dep1.is_conditional is False
        assert dep1.condition_expr is None

        # Conditional dependency
        dep2 = ParsedDependency(
            step_name="step2", is_conditional=True, condition_expr="value > 50"
        )
        assert dep2.step_name == "step2"
        assert dep2.is_conditional is True
        assert dep2.condition_expr == "value > 50"

    def test_dag_validator_parse_dependency(self):
        """Test DAGValidator dependency parsing."""
        step_registry = Mock(spec=StepRegistry)
        validator = DAGValidator(step_registry)

        # Parse simple string dependency
        parsed = validator._parse_dependency("step1")
        assert parsed.step_name == "step1"
        assert parsed.is_conditional is False
        assert parsed.condition_expr is None

        # Parse conditional dependency
        cond_dep = ConditionalDependency(step="step2", when="flag == true")
        parsed = validator._parse_dependency(cond_dep)
        assert parsed.step_name == "step2"
        assert parsed.is_conditional is True
        assert parsed.condition_expr == "flag == true"

    def test_dag_state_initialization(self):
        """Test DAGState initialization with steps."""
        steps = [
            StepConfig(name="step1", plugin="plugin1", depends_on=[]),
            StepConfig(name="step2", plugin="plugin2", depends_on=["step1"]),
            StepConfig(
                name="step3",
                plugin="plugin3",
                depends_on=[ConditionalDependency(step="step2", when="result > 0")],
            ),
        ]

        state = DAGState(steps)

        # Verify initial state
        assert state.has_step("step1")
        assert state.has_step("step2")
        assert state.has_step("step3")

    @pytest.mark.asyncio()
    async def test_loop_execution_strategy_execute(self):
        """Test LoopExecutionStrategy execution."""
        # Create a mock container
        container = Mock()
        container.get_step_registry.return_value = Mock()
        container.get_task_manager.return_value = Mock()
        container.get_artifact_manager.return_value = Mock()

        strategy = LoopExecutionStrategy(
            parent_executor_container=container,
            parent_executor_max_workers=4,
            parent_executor_use_connections=False,
        )

        # Test that execute_loop validates loop config
        regular_step = StepConfig(
            name="regular_step", plugin="processor", depends_on=[]
        )

        # Create a context
        context = PipelineContext("test-task", artifact_manager=Mock())

        # Should raise ValueError for step without loop_config
        with pytest.raises(ValueError, match="missing loop configuration"):
            await strategy.execute_loop(context, regular_step)

    def test_step_config_with_conditional_dependencies(self):
        """Test StepConfig creation with conditional dependencies."""
        step = StepConfig(
            name="conditional_step",
            plugin="processor",
            depends_on=[
                "regular_dep",
                ConditionalDependency(step="conditional_dep", when="value > 10"),
            ],
        )

        assert step.name == "conditional_step"
        assert step.plugin == "processor"
        assert len(step.depends_on) == 2
        assert step.depends_on[0] == "regular_dep"
        assert isinstance(step.depends_on[1], ConditionalDependency)
        assert step.depends_on[1].step == "conditional_dep"
        assert step.depends_on[1].when == "value > 10"

    def test_step_config_with_loop_config(self):
        """Test StepConfig creation with loop configuration."""
        step = StepConfig(
            name="loop_step",
            plugin="processor",
            loop_config=LoopConfig(collection="items", item_name="current_item"),
            depends_on=[],
        )

        assert step.name == "loop_step"
        assert step.loop_config is not None
        assert step.loop_config.collection == "items"
        assert step.loop_config.item_name == "current_item"
