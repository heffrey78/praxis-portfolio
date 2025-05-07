import logging
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, validator, model_validator, ConfigDict

logger = logging.getLogger(__name__)

# Supported operators - could be extended
Operator = Literal[
    "equals",
    "not_equals",
    "greater_than",
    "less_than",
    "greater_than_or_equal",
    "less_than_or_equal",
    "contains",
    "not_contains",
    "exists",
    "does_not_exist",
    "is_empty",         # For strings, lists, dicts
    "is_not_empty",     # For strings, lists, dicts
    "starts_with",      # String specific
    "ends_with",        # String specific
]

class ConditionItem(BaseModel):
    """A single condition to evaluate."""
    input_value_path: str = Field(
        ..., description="Dot notation path to the value in the PipelineContext (e.g., 'data.name')."
    )
    operator: Operator = Field(..., description="The comparison operator to use.")
    comparison_value: Any = Field(
        # Default is None, which is necessary for operators like 'exists'
        None, 
        description="The value to compare against. Not required for unary operators like 'exists' or 'is_empty'."
    )

    @model_validator(mode='before')
    def check_comparison_value_needed(cls, values):
        if not isinstance(values, dict):
            # If values is not a dict (e.g., during partial validation), skip
            return values
        operator = values.get('operator')
        comparison_value = values.get('comparison_value')
        unary_ops = {"exists", "does_not_exist", "is_empty", "is_not_empty"}
        
        if operator not in unary_ops and comparison_value is None:
            raise ValueError(
                f"comparison_value is required for operator '{operator}' in condition item evaluating '{values.get('input_value_path')}'"
            )
        elif operator in unary_ops and comparison_value is not None:
            logger.warning(
                f"comparison_value provided for unary operator '{operator}' but will be ignored (evaluating '{values.get('input_value_path')}')"
            )
            # Optionally nullify it: values['comparison_value'] = None
        return values

class ConditionIfConfig(BaseModel):
    """Configuration for the Conditional If plugin."""
    conditions: List[ConditionItem] = Field(
        ..., description="A list of conditions to evaluate.", min_length=1
    )
    combine_with: Literal["AND", "OR"] = Field(
        "AND", description="How to combine multiple conditions (AND requires all true, OR requires any true)."
    )
    # Future: Add option to pass input data through context key on true/false?

class ConditionIfInput(BaseModel):
    """Input model for the Conditional If plugin.

    Includes an optional field for passing test data via CLI.
    """
    # This field allows passing arbitrary data structures via `plugin run -p input_data='{...}'`
    input_data: Optional[Dict[str, Any]] = Field(None, description="Used for passing test context data via CLI run.")

    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["input_data"],
            "input_descriptions": {
                 "input_data": "Arbitrary structured object data for conditional evaluation."
            }
        }
    )

class ConditionIfOutput(BaseModel):
    """Output model for the Conditional If plugin."""
    condition_result: bool = Field(..., description="The final boolean result of evaluating the conditions.")
    
    model_config = ConfigDict(
        json_schema_extra={
            "output_types": ["condition_result"],
            "output_descriptions": {
                "condition_result": "Boolean result of the conditional evaluation."
            }
        }
    ) 