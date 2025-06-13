"""
Condition parser for evaluating inline condition expressions safely.

This module provides a safe expression evaluator for pipeline conditions,
supporting common comparison and logical operations while preventing
execution of arbitrary code.
"""

import ast
import operator
from typing import Any, Dict
import logging

logger = logging.getLogger(__name__)


class ConditionParser:
    """Parses and evaluates condition expressions safely."""
    
    # Allowed operators for safety
    ALLOWED_OPS = {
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
    
    ALLOWED_NAMES = {'True', 'False', 'None', 'true', 'false', 'null'}
    
    def __init__(self):
        self._cache: Dict[str, ast.AST] = {}
    
    def parse_expression(self, expr: str) -> ast.AST:
        """Parse a condition expression into an AST."""
        if expr in self._cache:
            return self._cache[expr]
        
        try:
            tree = ast.parse(expr, mode='eval')
            self._validate_ast(tree.body)
            self._cache[expr] = tree
            return tree
        except Exception as e:
            raise ValueError(f"Invalid condition expression '{expr}': {e}")
    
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
            else:
                raise ValueError(f"Unsupported unary operator: {type(node.op)}")
        elif isinstance(node, ast.Attribute):
            self._validate_ast(node.value)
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
            for key, value in zip(node.keys, node.values):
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
        elif isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                for value in node.values:
                    if not self._eval_node(value, context):
                        return False
                return True
            elif isinstance(node.op, ast.Or):
                for value in node.values:
                    if self._eval_node(value, context):
                        return True
                return False
        elif isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return not self._eval_node(node.operand, context)
        elif isinstance(node, ast.Attribute):
            obj = self._eval_node(node.value, context)
            if isinstance(obj, dict):
                return obj.get(node.attr)
            return getattr(obj, node.attr, None)
        elif isinstance(node, ast.Name):
            if node.id in self.ALLOWED_NAMES:
                return {
                    'True': True, 'true': True,
                    'False': False, 'false': False,
                    'None': None, 'null': None
                }[node.id]
            return self._get_context_value(context, node.id)
        elif isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.List):
            return [self._eval_node(elt, context) for elt in node.elts]
        elif isinstance(node, ast.Dict):
            result = {}
            for key, value in zip(node.keys, node.values):
                if key:
                    k = self._eval_node(key, context)
                    v = self._eval_node(value, context) if value else None
                    result[k] = v
            return result
        else:
            raise ValueError(f"Cannot evaluate node type: {type(node).__name__}")
    
    def _get_context_value(self, context: Dict[str, Any], path: str) -> Any:
        """Get a value from context using dot notation."""
        parts = path.split('.')
        value = context
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            else:
                value = getattr(value, part, None)
            if value is None:
                break
        return value