"""Enhanced expression evaluator for inline plugin.

Extends the condition parser to support more expression types while
maintaining security through AST validation.
"""

import ast
import logging
import math
import operator
from typing import Any, Dict, List

from typing_extensions import override

from src.core.condition_parser import ConditionParser

logger = logging.getLogger(__name__)


class ExpressionEvaluator(ConditionParser):
    """Safe expression evaluator with extended capabilities."""

    # Extended operators
    ALLOWED_BINOPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }

    # Safe built-in functions
    SAFE_FUNCTIONS = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "float": float,
        "int": int,
        "len": len,
        "list": list,
        "max": max,
        "min": min,
        "round": round,
        "set": set,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "zip": zip,
        # Math functions
        "sqrt": math.sqrt,
        "ceil": math.ceil,
        "floor": math.floor,
    }

    # String methods we allow
    ALLOWED_STRING_METHODS = {
        "upper",
        "lower",
        "strip",
        "lstrip",
        "rstrip",
        "split",
        "join",
        "replace",
        "startswith",
        "endswith",
        "find",
        "count",
        "format",
        "capitalize",
        "title",
    }

    # List/dict methods we allow
    ALLOWED_COLLECTION_METHODS = {
        "append",
        "extend",
        "get",
        "keys",
        "values",
        "items",
        "pop",
        "update",
        "copy",
        "clear",
    }

    # Utils methods we allow
    ALLOWED_UTILS_METHODS = {
        "parse_json",
        "to_json",
        "current_timestamp",
        "format_date",
        "hash_value",
        "base64_encode",
        "base64_decode",
        "regex_match",
        "regex_findall",
        "regex_replace",
        "flatten_dict",
        "unflatten_dict",
        "group_by",
        "count_by",
        "safe_get",
        "merge_dicts",
        "chunk_list",
        "unique",
    }

    def __init__(self) -> None:
        super().__init__()
        self._function_cache: Dict[str, Any] = {}

    @override
    def _validate_ast(self, node: ast.AST) -> None:
        """Extended AST validation for expressions."""
        # First, run parent validation for conditionals
        try:
            super()._validate_ast(node)
            return
        except ValueError:
            # Continue with extended validation
            pass

        if isinstance(node, ast.BinOp):
            if type(node.op) in self.ALLOWED_BINOPS:
                self._validate_ast(node.left)
                self._validate_ast(node.right)
            else:
                raise ValueError(
                    f"Unsupported binary operator: {type(node.op).__name__}"
                )

        elif isinstance(node, ast.Call):
            # Allow safe function calls
            if isinstance(node.func, ast.Name) and node.func.id in self.SAFE_FUNCTIONS:
                for arg in node.args:
                    self._validate_ast(arg)
                for keyword in node.keywords:
                    self._validate_ast(keyword.value)
            elif isinstance(node.func, ast.Attribute):
                # Allow method calls on strings and collections
                self._validate_method_call(node)
            else:
                raise ValueError(f"Function call not allowed: {ast.dump(node.func)}")

        elif isinstance(node, ast.ListComp):
            # Allow list comprehensions
            self._validate_ast(node.elt)
            for generator in node.generators:
                self._validate_ast(generator.iter)
                self._validate_ast(generator.target)
                for if_clause in generator.ifs:
                    self._validate_ast(if_clause)

        elif isinstance(node, ast.DictComp):
            # Allow dict comprehensions
            self._validate_ast(node.key)
            self._validate_ast(node.value)
            for generator in node.generators:
                self._validate_ast(generator.iter)
                self._validate_ast(generator.target)
                for if_clause in generator.ifs:
                    self._validate_ast(if_clause)

        elif isinstance(node, ast.IfExp):
            # Allow ternary expressions
            self._validate_ast(node.test)
            self._validate_ast(node.body)
            self._validate_ast(node.orelse)

        elif isinstance(node, ast.Subscript):
            # Allow subscript access
            self._validate_ast(node.value)
            if isinstance(node.slice, ast.Slice):
                if node.slice.lower:
                    self._validate_ast(node.slice.lower)
                if node.slice.upper:
                    self._validate_ast(node.slice.upper)
                if node.slice.step:
                    self._validate_ast(node.slice.step)
            else:
                self._validate_ast(node.slice)

        else:
            # Delegate to parent for other node types
            super()._validate_ast(node)

    def _validate_method_call(self, node: ast.Call) -> None:
        """Validate method calls on objects."""
        if not isinstance(node.func, ast.Attribute):
            return

        method_name = node.func.attr

        # Check if it's a string method
        if method_name in self.ALLOWED_STRING_METHODS:
            self._validate_ast(node.func.value)
            for arg in node.args:
                self._validate_ast(arg)
            return

        # Check if it's a collection method
        if method_name in self.ALLOWED_COLLECTION_METHODS:
            self._validate_ast(node.func.value)
            for arg in node.args:
                self._validate_ast(arg)
            return

        # Check if it's a utils method
        if method_name in self.ALLOWED_UTILS_METHODS:
            self._validate_ast(node.func.value)
            for arg in node.args:
                self._validate_ast(arg)
            return

        raise ValueError(f"Method call not allowed: {method_name}")

    @override
    def _eval_node(self, node: ast.AST, context: Dict[str, Any]) -> Any:
        """Extended node evaluation."""
        # Try parent evaluation first
        try:
            return super()._eval_node(node, context)
        except ValueError:
            # Continue with extended evaluation
            pass

        if isinstance(node, ast.BinOp):
            left = self._eval_node(node.left, context)
            right = self._eval_node(node.right, context)
            op_type = type(node.op)
            op = self.ALLOWED_BINOPS.get(op_type)  # type: ignore[arg-type]
            if op:
                return op(left, right)
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")

        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                func = self.SAFE_FUNCTIONS.get(node.func.id)
                if func is not None and callable(func):
                    args = [self._eval_node(arg, context) for arg in node.args]
                    kwargs = {
                        kw.arg: self._eval_node(kw.value, context)
                        for kw in node.keywords
                        if kw.arg
                    }
                    return func(*args, **kwargs)

            elif isinstance(node.func, ast.Attribute):
                obj = self._eval_node(node.func.value, context)
                method_name = node.func.attr

                if hasattr(obj, method_name) and (
                    method_name in self.ALLOWED_STRING_METHODS
                    or method_name in self.ALLOWED_COLLECTION_METHODS
                    or method_name in self.ALLOWED_UTILS_METHODS
                ):
                    method = getattr(obj, method_name)
                    args = [self._eval_node(arg, context) for arg in node.args]
                    kwargs = {
                        kw.arg: self._eval_node(kw.value, context)
                        for kw in node.keywords
                        if kw.arg
                    }
                    return method(*args, **kwargs)

            raise ValueError("Invalid function call")

        if isinstance(node, ast.ListComp):
            # Evaluate list comprehension
            return self._eval_listcomp(node, context)

        if isinstance(node, ast.DictComp):
            # Evaluate dict comprehension
            return self._eval_dictcomp(node, context)

        if isinstance(node, ast.IfExp):
            # Ternary expression
            test = self._eval_node(node.test, context)
            if test:
                return self._eval_node(node.body, context)
            return self._eval_node(node.orelse, context)

        if isinstance(node, ast.Subscript):
            value = self._eval_node(node.value, context)
            if isinstance(node.slice, ast.Slice):
                lower = (
                    self._eval_node(node.slice.lower, context)
                    if node.slice.lower
                    else None
                )
                upper = (
                    self._eval_node(node.slice.upper, context)
                    if node.slice.upper
                    else None
                )
                step = (
                    self._eval_node(node.slice.step, context)
                    if node.slice.step
                    else None
                )
                return value[lower:upper:step]
            index = self._eval_node(node.slice, context)
            return value[index]

        return super()._eval_node(node, context)

    def _eval_listcomp(self, node: ast.ListComp, context: Dict[str, Any]) -> List[Any]:
        """Evaluate list comprehension."""
        result = []

        # Only support single generator for now
        if len(node.generators) != 1:
            raise ValueError("Multiple generators in comprehension not supported")

        gen = node.generators[0]
        iter_values = self._eval_node(gen.iter, context)

        # Create new context for each iteration
        for item in iter_values:
            loop_context = context.copy()
            # Assign loop variable
            if isinstance(gen.target, ast.Name):
                loop_context[gen.target.id] = item
            else:
                raise ValueError("Complex comprehension targets not supported")

            # Check if conditions
            if all(self._eval_node(if_clause, loop_context) for if_clause in gen.ifs):
                result.append(self._eval_node(node.elt, loop_context))

        return result

    def _eval_dictcomp(
        self, node: ast.DictComp, context: Dict[str, Any]
    ) -> Dict[Any, Any]:
        """Evaluate dict comprehension."""
        result = {}

        # Only support single generator for now
        if len(node.generators) != 1:
            raise ValueError("Multiple generators in comprehension not supported")

        gen = node.generators[0]
        iter_values = self._eval_node(gen.iter, context)

        # Create new context for each iteration
        for item in iter_values:
            loop_context = context.copy()
            # Assign loop variable
            if isinstance(gen.target, ast.Name):
                loop_context[gen.target.id] = item
            else:
                raise ValueError("Complex comprehension targets not supported")

            # Check if conditions
            if all(self._eval_node(if_clause, loop_context) for if_clause in gen.ifs):
                key = self._eval_node(node.key, loop_context)
                value = self._eval_node(node.value, loop_context)
                result[key] = value

        return result
