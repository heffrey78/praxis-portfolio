import pytest
from unittest.mock import Mock, MagicMock

from src.core.dag_validator import DAGValidator, ParsedDependency
from src.core.step_config import StepConfig
from src.core.step_registry import StepRegistry


class TestDAGValidator:
    """Test suite for the DAGValidator class."""

    @pytest.fixture
    def step_registry(self):
        """Create a mock step registry for testing."""
        registry = Mock(spec=StepRegistry)
        
        # Setup get_plugin_class to return successfully for known plugins
        def get_plugin_class_side_effect(plugin_name):
            if plugin_name in ["test_plugin", "another_plugin"]:
                return MagicMock()
            raise ValueError(f"Unknown plugin: {plugin_name}")
            
        registry.get_plugin_class.side_effect = get_plugin_class_side_effect
        return registry
        
    @pytest.fixture
    def validator(self, step_registry):
        """Create a DAGValidator instance with a mock step registry."""
        return DAGValidator(step_registry)
    
    def test_validate_steps_with_valid_dag(self, validator):
        """Test that a valid DAG passes validation."""
        # Arrange
        steps = [
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="test_plugin", depends_on=["step1"]),
            StepConfig(name="step3", plugin="another_plugin", depends_on=["step1", "step2"])
        ]
        
        # Act
        result = validator.validate_steps(steps)
        
        # Assert
        assert isinstance(result, dict)
        assert len(result) == 3
        assert all(isinstance(deps, list) for deps in result.values())
        # Verify the dependencies were parsed correctly
        assert len(result["step1"]) == 0
        assert len(result["step2"]) == 1
        assert result["step2"][0].step_name == "step1"
        assert len(result["step3"]) == 2
    
    def test_validate_steps_with_unknown_dependency(self, validator):
        """Test validation fails with unknown step dependency."""
        # Arrange
        steps = [
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="test_plugin", depends_on=["unknown_step"])
        ]
        
        # Act and Assert
        with pytest.raises(ValueError) as exc_info:
            validator.validate_steps(steps)
        
        assert "Unknown step dependency 'unknown_step'" in str(exc_info.value)
    
    def test_validate_steps_with_unknown_plugin(self, validator):
        """Test validation fails with unknown plugin when fail_on_error is True."""
        # Arrange
        steps = [
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="unknown_plugin", depends_on=["step1"], fail_on_error=True)
        ]
        
        # Act and Assert
        with pytest.raises(ValueError) as exc_info:
            validator.validate_steps(steps)
            
        assert "Unknown plugin 'unknown_plugin'" in str(exc_info.value)
    
    def test_validate_steps_with_unknown_plugin_non_critical(self, validator, step_registry):
        """Test validation passes with unknown plugin when fail_on_error is False."""
        # Arrange
        steps = [
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="unknown_plugin", depends_on=["step1"], fail_on_error=False)
        ]
        
        # Act
        result = validator.validate_steps(steps)
        
        # Assert
        assert isinstance(result, dict)
        assert len(result) == 2
        # Verify warning was logged (would need caplog fixture to test this properly)
        step_registry.get_plugin_class.assert_any_call("unknown_plugin")
    
    def test_validate_steps_with_cycle(self, validator):
        """Test validation fails with circular dependencies."""
        # Arrange
        steps = [
            StepConfig(name="step1", plugin="test_plugin", depends_on=["step3"]),
            StepConfig(name="step2", plugin="test_plugin", depends_on=["step1"]),
            StepConfig(name="step3", plugin="test_plugin", depends_on=["step2"])
        ]
        
        # Act and Assert
        with pytest.raises(ValueError) as exc_info:
            validator.validate_steps(steps)
            
        assert "Pipeline contains circular dependencies" in str(exc_info.value)
    
    def test_parse_dependency_regular(self, validator):
        """Test parsing a regular dependency."""
        # Arrange
        dep_str = "step1"
        
        # Act
        result = validator._parse_dependency(dep_str)
        
        # Assert
        assert isinstance(result, ParsedDependency)
        assert result.step_name == "step1"
        assert result.is_conditional is False
        assert result.required_outcome is None
    
    def test_parse_dependency_conditional_true(self, validator):
        """Test parsing a conditional dependency requiring a True outcome."""
        # Arrange
        dep_str = "step1.true"
        
        # Act
        result = validator._parse_dependency(dep_str)
        
        # Assert
        assert isinstance(result, ParsedDependency)
        assert result.step_name == "step1"
        assert result.is_conditional is True
        assert result.required_outcome is True
    
    def test_parse_dependency_conditional_false(self, validator):
        """Test parsing a conditional dependency requiring a False outcome."""
        # Arrange
        dep_str = "step1.false"
        
        # Act
        result = validator._parse_dependency(dep_str)
        
        # Assert
        assert isinstance(result, ParsedDependency)
        assert result.step_name == "step1"
        assert result.is_conditional is True
        assert result.required_outcome is False
    
    def test_has_cycle_acyclic_graph(self, validator):
        """Test cycle detection with an acyclic graph."""
        # Arrange
        graph = {
            "A": ["B", "C"],
            "B": ["D"],
            "C": ["D"],
            "D": []
        }
        
        # Act
        result = validator._has_cycle(graph)
        
        # Assert
        assert result is False
        
    def test_has_cycle_cyclic_graph(self, validator):
        """Test cycle detection with a cyclic graph."""
        # Arrange
        graph = {
            "A": ["B"],
            "B": ["C"],
            "C": ["A"]
        }
        
        # Act
        result = validator._has_cycle(graph)
        
        # Assert
        assert result is True
        
    def test_has_cycle_self_loop(self, validator):
        """Test cycle detection with a self-loop."""
        # Arrange
        graph = {
            "A": ["A"],
            "B": []
        }
        
        # Act
        result = validator._has_cycle(graph)
        
        # Assert
        assert result is True
        
    def test_validate_steps_with_conditional_dependencies(self, validator):
        """Test validation with conditional dependencies."""
        # Arrange
        steps = [
            StepConfig(name="step1", plugin="test_plugin", depends_on=[]),
            StepConfig(name="step2", plugin="test_plugin", depends_on=["step1.true"]),
            StepConfig(name="step3", plugin="test_plugin", depends_on=["step1.false"])
        ]
        
        # Act
        result = validator.validate_steps(steps)
        
        # Assert
        assert isinstance(result, dict)
        assert len(result) == 3
        # Check step2's conditional dependency
        assert len(result["step2"]) == 1
        assert result["step2"][0].step_name == "step1"
        assert result["step2"][0].is_conditional is True
        assert result["step2"][0].required_outcome is True
        # Check step3's conditional dependency
        assert len(result["step3"]) == 1
        assert result["step3"][0].step_name == "step1"
        assert result["step3"][0].is_conditional is True
        assert result["step3"][0].required_outcome is False 