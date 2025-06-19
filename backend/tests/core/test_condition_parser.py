"""Tests for the ConditionParser class."""

import pytest

from src.core.condition_parser import ConditionParser


class TestConditionParser:
    """Test cases for the ConditionParser."""

    def setup_method(self):
        """Set up test fixtures."""
        self.parser = ConditionParser()

    def test_simple_comparison_operators(self):
        """Test basic comparison operators."""
        # Equality
        assert self.parser.evaluate("x == 5", {"x": 5}) is True
        assert self.parser.evaluate("x == 5", {"x": 3}) is False

        # Inequality
        assert self.parser.evaluate("x != 5", {"x": 3}) is True
        assert self.parser.evaluate("x != 5", {"x": 5}) is False

        # Less than
        assert self.parser.evaluate("x < 5", {"x": 3}) is True
        assert self.parser.evaluate("x < 5", {"x": 7}) is False

        # Less than or equal
        assert self.parser.evaluate("x <= 5", {"x": 5}) is True
        assert self.parser.evaluate("x <= 5", {"x": 6}) is False

        # Greater than
        assert self.parser.evaluate("x > 5", {"x": 7}) is True
        assert self.parser.evaluate("x > 5", {"x": 3}) is False

        # Greater than or equal
        assert self.parser.evaluate("x >= 5", {"x": 5}) is True
        assert self.parser.evaluate("x >= 5", {"x": 4}) is False

    def test_in_and_not_in_operators(self):
        """Test membership operators."""
        assert (
            self.parser.evaluate(
                "x in items", {"x": "apple", "items": ["apple", "banana"]}
            )
            is True
        )
        assert (
            self.parser.evaluate(
                "x in items", {"x": "orange", "items": ["apple", "banana"]}
            )
            is False
        )

        assert (
            self.parser.evaluate(
                "x not in items", {"x": "orange", "items": ["apple", "banana"]}
            )
            is True
        )
        assert (
            self.parser.evaluate(
                "x not in items", {"x": "apple", "items": ["apple", "banana"]}
            )
            is False
        )

    def test_is_and_is_not_operators(self):
        """Test identity operators."""
        assert self.parser.evaluate("x is None", {"x": None}) is True
        assert self.parser.evaluate("x is None", {"x": 0}) is False

        assert self.parser.evaluate("x is not None", {"x": 5}) is True
        assert self.parser.evaluate("x is not None", {"x": None}) is False

    def test_boolean_operators(self):
        """Test logical operators (and, or, not)."""
        # AND
        assert self.parser.evaluate("x > 0 and y > 0", {"x": 5, "y": 3}) is True
        assert self.parser.evaluate("x > 0 and y > 0", {"x": 5, "y": -1}) is False

        # OR
        assert self.parser.evaluate("x > 0 or y > 0", {"x": -1, "y": 3}) is True
        assert self.parser.evaluate("x > 0 or y > 0", {"x": -1, "y": -1}) is False

        # NOT
        assert self.parser.evaluate("not x > 5", {"x": 3}) is True
        assert self.parser.evaluate("not x > 5", {"x": 7}) is False

    def test_complex_expressions(self):
        """Test complex nested expressions."""
        context = {"x": 10, "y": 5, "z": 3}

        assert self.parser.evaluate("(x > y) and (y > z)", context) is True
        assert self.parser.evaluate("(x < y) or (y > z)", context) is True
        assert self.parser.evaluate("not (x < y and y < z)", context) is True

        # Complex condition with multiple operators
        assert self.parser.evaluate("x > 5 and (y < 10 or z == 3)", context) is True

    def test_attribute_access(self):
        """Test accessing attributes and dictionary keys."""
        # Dictionary access
        context = {"user": {"name": "Alice", "age": 30}}
        assert self.parser.evaluate("user.name == 'Alice'", context) is True
        assert self.parser.evaluate("user.age > 25", context) is True

        # Nested access
        context = {"data": {"metrics": {"score": 95}}}
        assert self.parser.evaluate("data.metrics.score >= 90", context) is True

    def test_string_comparisons(self):
        """Test string comparison operations."""
        assert self.parser.evaluate("name == 'test'", {"name": "test"}) is True
        assert self.parser.evaluate("name != 'test'", {"name": "other"}) is True
        assert (
            self.parser.evaluate("'hello' in message", {"message": "hello world"})
            is True
        )

    def test_list_and_dict_literals(self):
        """Test list and dictionary literals in expressions."""
        # List literals
        assert self.parser.evaluate("x in [1, 2, 3]", {"x": 2}) is True
        assert self.parser.evaluate("x not in [1, 2, 3]", {"x": 5}) is True

        # Dict literals (checking keys)
        assert self.parser.evaluate("'key' in {'key': 'value'}", {}) is True

    def test_boolean_constants(self):
        """Test boolean constants (True, False, None)."""
        assert self.parser.evaluate("True", {}) is True
        assert self.parser.evaluate("False", {}) is False
        assert self.parser.evaluate("true", {}) is True  # lowercase variant
        assert self.parser.evaluate("false", {}) is False
        assert self.parser.evaluate("None is None", {}) is True
        assert self.parser.evaluate("null is None", {}) is True  # null variant

    def test_numeric_types(self):
        """Test different numeric types."""
        assert self.parser.evaluate("x > 3.14", {"x": 4.0}) is True
        assert self.parser.evaluate("x == 42", {"x": 42}) is True
        assert self.parser.evaluate("x < -10", {"x": -15}) is True

    def test_missing_context_values(self):
        """Test behavior with missing context values."""
        # Missing value should be None
        assert self.parser.evaluate("missing_var is None", {}) is True
        assert self.parser.evaluate("missing_var == None", {}) is True

        # Nested missing values
        assert self.parser.evaluate("user.missing_field is None", {"user": {}}) is True

    def test_expression_caching(self):
        """Test that expressions are cached for performance."""
        expr = "x > 5 and y < 10"

        # First evaluation
        result1 = self.parser.evaluate(expr, {"x": 7, "y": 8})

        # Second evaluation should use cache
        result2 = self.parser.evaluate(expr, {"x": 7, "y": 8})

        assert result1 == result2
        assert expr in self.parser._cache

    def test_invalid_expressions(self):
        """Test error handling for invalid expressions."""
        # Function calls not allowed
        with pytest.raises(ValueError, match="Function calls are not allowed"):
            self.parser.parse_expression("len(x)")

        # Invalid syntax
        with pytest.raises(ValueError, match="Invalid condition expression"):
            self.parser.parse_expression("x ==")

        # Unsupported operators
        with pytest.raises(ValueError, match="Unsupported"):
            self.parser.parse_expression("x ** 2")  # Power operator

    def test_safe_evaluation(self):
        """Test that dangerous operations are blocked."""
        # No function calls
        with pytest.raises(ValueError, match="Function calls are not allowed"):
            self.parser.evaluate("__import__('os').system('ls')", {})

        # No attribute access on built-ins
        with pytest.raises(
            ValueError, match="Attribute access on literals is not allowed"
        ):
            self.parser.evaluate("[].__class__.__bases__", {})

    def test_edge_cases(self):
        """Test edge cases and corner scenarios."""
        # Empty expression
        with pytest.raises(ValueError, match="invalid syntax"):
            self.parser.evaluate("", {})

        # Very long variable names
        long_var = "very_long_variable_name_that_should_still_work"
        assert self.parser.evaluate(f"{long_var} == 'test'", {long_var: "test"}) is True

        # Unicode in strings
        assert self.parser.evaluate("name == '测试'", {"name": "测试"}) is True

        # Mixed types in comparisons
        assert self.parser.evaluate("x == '5'", {"x": "5"}) is True
        assert self.parser.evaluate("x == 5", {"x": "5"}) is False  # String vs int

    def test_complex_nested_conditions(self):
        """Test deeply nested and complex conditions."""
        context = {
            "order": {
                "status": "completed",
                "total": 150.50,
                "items": [
                    {"name": "item1", "price": 50.0},
                    {"name": "item2", "price": 100.50},
                ],
                "customer": {"type": "premium", "loyalty_points": 1000},
            }
        }

        # Complex business rule
        condition = (
            "order.status == 'completed' and "
            "order.total > 100 and "
            "order.customer.type == 'premium' and "
            "order.customer.loyalty_points >= 500"
        )
        assert self.parser.evaluate(condition, context) is True

        # Another complex condition with OR
        condition2 = (
            "(order.status == 'pending' and order.total < 50) or "
            "(order.status == 'completed' and order.customer.type in ['premium', 'gold'])"
        )
        assert self.parser.evaluate(condition2, context) is True
