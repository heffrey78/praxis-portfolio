"""
Condition parser for evaluating inline condition expressions safely.

This module provides a safe expression evaluator for pipeline conditions,
supporting common comparison and logical operations while preventing
execution of arbitrary code.
"""

import ast
import logging
import operator
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


class ConditionParser:
    """Parses and evaluates condition expressions safely."""

    # Allowed operators for safety
    ALLOWED_OPS: Dict[type[ast.cmpop], Callable[[Any, Any], bool]] = {
        ast.Eq: operator.eq,
        ast.NotEq: operator.ne,
        ast.Lt: operator.lt,
        ast.LtE: operator.le,
        ast.Gt: operator.gt,
        ast.GtE: operator.ge,
        ast.In: lambda x, y: x in y,
        ast.NotIn: lambda x, y: x not in y,
        ast.Is: operator.is_,
        ast.IsNot: operator.is_not,
    }

    ALLOWED_NAMES = {"True", "False", "None", "true", "false", "null"}

    def __init__(self) -> None:
        self._cache: Dict[str, ast.Expression] = {}

    def parse_expression(self, expr: str) -> ast.Expression:
        """Parse a condition expression into an AST."""
        if expr in self._cache:
            cached = self._cache[expr]
            assert isinstance(cached, ast.Expression)
            return cached

        try:
            tree = ast.parse(expr, mode="eval")
            assert isinstance(tree, ast.Expression)
            self._validate_ast(tree.body)
            self._cache[expr] = tree
            return tree
        except Exception as e:
            raise ValueError(f"Invalid condition expression '{expr}': {e}") from e

    def _validate_ast(self, node: ast.AST) -> None:
        """Validate AST node for safety."""
        if isinstance(node, ast.Compare):
            if len(node.ops) != 1 or type(node.ops[0]) not in self.ALLOWED_OPS:
                raise ValueError(f"Unsupported comparison operator: {node.ops}")
            self._validate_ast(node.left)
            for comp in node.comparators:
                self._validate_ast(comp)
        elif isinstance(node, ast.BoolOp):
            if isinstance(node.op, (ast.And, ast.Or)):
                for value in node.values:
                    self._validate_ast(value)
            else:
                raise ValueError(f"Unsupported boolean operator: {type(node.op)}")
        elif isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                self._validate_ast(node.operand)
            elif isinstance(node.op, (ast.USub, ast.UAdd)):
                # Allow unary minus and plus for negative/positive numbers
                self._validate_ast(node.operand)
            else:
                raise ValueError(f"Unsupported unary operator: {type(node.op)}")
        elif isinstance(node, ast.Attribute):
            # Only allow attribute access on context variables, not built-ins
            if isinstance(node.value, ast.Name):
                # Simple attribute access like user.name is OK
                pass
            elif isinstance(node.value, ast.Attribute):
                # Nested attribute access like user.profile.name
                self._validate_ast(node.value)
            else:
                # Block attribute access on literals like [].__class__
                raise ValueError("Attribute access on literals is not allowed")
        elif isinstance(node, ast.Name):
            # Context variables are allowed
            pass
        elif isinstance(node, ast.Constant):
            # Constants are safe
            pass
        elif isinstance(node, ast.List):
            for elt in node.elts:
                self._validate_ast(elt)
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=False):
                if key:
                    self._validate_ast(key)
                if value:
                    self._validate_ast(value)
        elif isinstance(node, ast.Call):
            # No function calls allowed for safety
            raise ValueError("Function calls are not allowed in conditions")
        else:
            raise ValueError(f"Unsupported AST node type: {type(node).__name__}")

    def evaluate(self, expr: str, context: Dict[str, Any]) -> Any:
        """Safely evaluate a condition expression."""
        tree = self.parse_expression(expr)
        return self._eval_node(tree.body, context)

    def _eval_node(self, node: ast.AST, context: Dict[str, Any]) -> Any:
        """Evaluate an AST node."""
        if isinstance(node, ast.Compare):
            left = self._eval_node(node.left, context)
            op = self.ALLOWED_OPS[type(node.ops[0])]
            right = self._eval_node(node.comparators[0], context)
            return op(left, right)
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                return all(self._eval_node(value, context) for value in node.values)
            if isinstance(node.op, ast.Or):
                return any(self._eval_node(value, context) for value in node.values)
            return None
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return not self._eval_node(node.operand, context)
            if isinstance(node.op, ast.USub):
                return -self._eval_node(node.operand, context)
            if isinstance(node.op, ast.UAdd):
                return +self._eval_node(node.operand, context)
            return None
        if isinstance(node, ast.Attribute):
            obj: Any = self._eval_node(node.value, context)
            if isinstance(obj, dict):
                attr_value: Any = obj.get(node.attr)
                return attr_value
            return getattr(obj, node.attr, None) if obj is not None else None
        if isinstance(node, ast.Name):
            if node.id in self.ALLOWED_NAMES:
                name_map: Dict[str, Optional[bool]] = {
                    "True": True,
                    "true": True,
                    "False": False,
                    "false": False,
                    "None": None,
                    "null": None,
                }
                return name_map[node.id]
            return self._get_context_value(context, node.id)
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.List):
            return [self._eval_node(elt, context) for elt in node.elts]
        if isinstance(node, ast.Dict):
            result: Dict[Any, Any] = {}
            for key, value in zip(node.keys, node.values, strict=False):
                if key:
                    k = self._eval_node(key, context)
                    v = self._eval_node(value, context) if value else None
                    result[k] = v
            return result
        raise ValueError(f"Cannot evaluate node type: {type(node).__name__}")

    def _get_context_value(self, context: Dict[str, Any], path: str) -> Any:
        """Get a value from context using dot notation."""
        parts = path.split(".")
        value: Any = context
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            elif value is not None:
                value = getattr(value, part, None)
            else:
                value = None
            if value is None:
                break
        return value
