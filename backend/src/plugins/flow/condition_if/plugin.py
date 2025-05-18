import logging
from typing import Any, Dict, Optional, List
import operator as op

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase

from .models import (
    ConditionIfConfig,
    ConditionIfInput,
    ConditionIfOutput,
    ConditionItem,
)

logger = logging.getLogger(__name__)

# Helper to get nested values using dot notation
def get_nested_value(data: Dict[str, Any], path: str, default: Any = None) -> Any:
    """Retrieves a value from a nested dictionary using dot notation."""
    keys = path.split('.')
    value = data
    try:
        for key in keys:
            if isinstance(value, list):
                # Handle list index access if needed (e.g., path.0.name)
                try:
                    key_index = int(key)
                    if key_index >= len(value):
                        logger.debug(f"Index {key_index} out of bounds for list at path prefix leading to '{key}'")
                        return default # Index out of bounds
                    value = value[key_index]
                except ValueError:
                    # Key is not an integer, maybe trying to access dict within list?
                    logger.warning(f"Attempted to access list with non-integer key '{key}' in path '{path}'")
                    return default
            elif isinstance(value, dict):
                value = value[key]
            else:
                # Cannot traverse further
                logger.debug(f"Cannot traverse non-dict/list value at path prefix leading to '{key}'")
                return default
        return value
    except (KeyError, IndexError, TypeError):
        logger.debug(f"Path '{path}' not found or invalid type during traversal.")
        return default

class ConditionIfPlugin(PluginBase):
    """Evaluates conditions based on context data and directs pipeline flow."""

    InputModel = ConditionIfInput # type: ignore[assignment]
    OutputModel = ConditionIfOutput # type: ignore[assignment]
    ConfigModel = ConditionIfConfig # type: ignore[assignment]

    NAME = "condition_if"
    VERSION = "0.1.0"
    DESCRIPTION = "Evaluates one or more conditions based on context data to control pipeline branching."

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)
        # Config parsing handled by PluginBase

    async def run(self, inputs: ConditionIfInput, context: PipelineContext) -> bool: 
        """Evaluates the configured conditions and returns the boolean result."""
        if not isinstance(self.cfg, ConditionIfConfig):
            raise TypeError(
                f"Plugin configuration is not ConditionIfConfig, got {type(self.cfg)}"
            )
        cfg: ConditionIfConfig = self.cfg
        
        condition_results: List[bool] = []

        # If inputs.input_data is provided (via CLI), add it to the context for evaluation
        if inputs and inputs.input_data:
            context["input_data"] = inputs.input_data

        for i, condition in enumerate(cfg.conditions):
            condition_results.append(self._evaluate_condition(context, condition, i))

        # Combine results
        if cfg.combine_with == "AND":
            final_result = all(condition_results)
        elif cfg.combine_with == "OR":
            final_result = any(condition_results)
        else:
            # Should be caught by Pydantic validation, but defensively check
            logger.error(f"Invalid combine_with value: {cfg.combine_with}")
            final_result = False 

        logger.info(f"Condition evaluation result: {final_result}")
        
        # Store result in context for potential downstream use / testing via plugin run
        context["condition_result"] = final_result
        
        # Return the raw boolean result for the DAGExecutor
        return final_result

    def _evaluate_condition(self, context: PipelineContext, condition: ConditionItem, index: int) -> bool:
        """Evaluates a single ConditionItem."""
        path = condition.input_value_path
        operator = condition.operator
        compare_value = condition.comparison_value
        
        # Determine where to look for the value: input_data (for CLI run) or main context
        search_dict = context._data # Default to main context
        if "input_data" in context and isinstance(context["input_data"], dict):
            # If input_data exists and is a dict, use it as the primary source for path lookups
            search_dict = context["input_data"]
            logger.debug(f"Condition #{index+1}: Searching within context['input_data'] for path '{path}'")
        else:
            logger.debug(f"Condition #{index+1}: Searching within main context data for path '{path}'")

        actual_value = get_nested_value(search_dict, path, default=KeyError) # Use KeyError as sentinel
        value_exists = actual_value is not KeyError

        logger.debug(
            f"Evaluating condition #{index+1}: path='{path}', operator='{operator}', "
            f"compare_value={repr(compare_value)}, actual_value_exists={value_exists}, "
            f"actual_value={repr(actual_value) if value_exists else '<Not Found>'}"
        )

        # Handle existence checks first
        if operator == "exists":
            return value_exists
        if operator == "does_not_exist":
            return not value_exists

        # If value doesn't exist for other operators, it's usually false (or error?)
        # Let's treat non-existence as false for comparison operators
        if not value_exists:
            logger.warning(f"Path '{path}' not found for operator '{operator}'. Evaluating as False.")
            return False

        # Handle emptiness checks
        if operator == "is_empty":
            if isinstance(actual_value, (str, list, dict)):
                return len(actual_value) == 0
            logger.warning(f"Operator 'is_empty' applied to non-container type ({type(actual_value)}) for path '{path}'. Evaluating as False.")
            return False # Cannot be empty if not a container/string
        if operator == "is_not_empty":
            if isinstance(actual_value, (str, list, dict)):
                return len(actual_value) > 0
            logger.warning(f"Operator 'is_not_empty' applied to non-container type ({type(actual_value)}) for path '{path}'. Evaluating as True.")
            return True # Cannot be empty if not a container/string

        # Type Coercion for comparison (attempt basic conversions)
        try:
            if isinstance(compare_value, (int, float)) and isinstance(actual_value, str):
                actual_value = float(actual_value) # Try converting string context value to float
            elif isinstance(compare_value, str) and isinstance(actual_value, (int, float)):
                 actual_value = str(actual_value) # Convert numeric context value to string
            elif isinstance(compare_value, bool) and isinstance(actual_value, str):
                 actual_value = actual_value.lower() in ['true', '1', 'yes', 'on'] # Basic bool conversion
        except (ValueError, TypeError) as e:
             logger.warning(f"Type coercion failed for path '{path}': {e}. Proceeding with original types.")

        # Perform comparison
        try:
            if operator == "equals":
                return actual_value == compare_value
            if operator == "not_equals":
                return actual_value != compare_value
            
            # Type-specific operators
            if isinstance(actual_value, (int, float)) and isinstance(compare_value, (int, float)):
                if operator == "greater_than": return op.gt(actual_value, compare_value)
                if operator == "less_than": return op.lt(actual_value, compare_value)
                if operator == "greater_than_or_equal": return op.ge(actual_value, compare_value)
                if operator == "less_than_or_equal": return op.le(actual_value, compare_value)
            
            if isinstance(actual_value, str):
                compare_str = str(compare_value) # Ensure comparison value is string
                if operator == "contains": return compare_str in actual_value
                if operator == "not_contains": return compare_str not in actual_value
                if operator == "starts_with": return actual_value.startswith(compare_str)
                if operator == "ends_with": return actual_value.endswith(compare_str)
                
            if isinstance(actual_value, list):
                 if operator == "contains": return compare_value in actual_value
                 if operator == "not_contains": return compare_value not in actual_value

            # If we reached here, the operator might be invalid for the type
            logger.error(f"Operator '{operator}' not supported for actual value type {type(actual_value)} and comparison type {type(compare_value)} (path: '{path}')")
            return False
        
        except TypeError as e:
             logger.error(f"Type error during comparison for path '{path}': {e}. Operator: '{operator}', Actual: {type(actual_value)}, Compare: {type(compare_value)}.")
             return False
        except Exception as e:
             logger.error(f"Unexpected error during condition evaluation for path '{path}': {e}", exc_info=True)
             return False 