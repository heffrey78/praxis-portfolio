# Enhanced Control Flow Implementation Plan for Praxis

## Executive Summary

This document provides a comprehensive implementation plan for enhancing Praxis's control flow system to be more developer-ergonomic with the existing YAML-based pipeline definitions. The plan introduces a hybrid approach that allows both declarative YAML configurations and programmatic pipeline building, inspired by Mastra's fluent API design.

## 1. Current Understanding of the Problem

### 1.1 Current System Analysis

The current Praxis control flow system has the following characteristics:

1. **External Control Flow**: Control flow logic is implemented through specialized plugins (`condition_if`, `loop_controller`) rather than being built into the pipeline execution engine
2. **Configuration-Heavy**: All control flow must be defined in YAML files using specific syntax
3. **Conditional Dependencies**: Uses `.true` and `.false` suffixes on step dependencies (e.g., `depends_on: [check_priority.true]`)
4. **Nested Structures**: Loops contain a `loop_config.body` array with complete step definitions
5. **Limited Developer Ergonomics**: Complex control flow requires verbose YAML configurations

### 1.2 Comparison with Mastra's Approach

Mastra's control flow system offers:

1. **Inline Control Flow**: Control flow is part of the workflow builder API (`.branch()`, `.dowhile()`, etc.)
2. **Code-First**: Conditions are executable functions, not configuration
3. **Type Safety**: Full TypeScript type safety for control flow
4. **Fluent API**: Method chaining for intuitive workflow construction

### 1.3 Key Requirements

1. **Maintain YAML as Source of Truth**: All pipelines must be representable in YAML format
3. **Improve Developer Experience**: Provide programmatic alternatives for complex pipelines
4. **Preserve DAG Visualization**: Maintain the ability to visualize pipeline structure

## 2. Key Insights About the Application

### 2.1 Pipeline Loading Process

1. **YAML Loading**: `DependencyContainer._load_pipeline_definitions()` loads all `.yaml` files from `src/pipelines/`
2. **Step Parsing**: `_parse_step_configs()` recursively parses steps, including loop bodies
3. **Registration**: Pipelines are registered in `PipelineRegistry` as `PipelineDefinition` objects
4. **Plugin Factory**: `PipelinePluginFactory` converts pipelines into reusable plugins

### 2.2 Control Flow Execution

1. **DAG Validation**: `DAGValidator` parses conditional dependencies using regex pattern matching
2. **Conditional Execution**: Steps with `.true`/`.false` dependencies execute based on plugin boolean results
3. **Loop Execution**: `LoopExecutionStrategy` manages loop iterations with isolated contexts
4. **State Management**: `DAGState` tracks step execution status for control flow decisions

### 2.3 Critical Design Patterns

1. **Dependency Injection**: All components use `DependencyContainer` for service access
2. **Plugin Architecture**: Plugins inherit from `PluginBase` with standardized interfaces
3. **Context Propagation**: `PipelineContext` carries data between steps
4. **Async Execution**: DAG executor uses asyncio for concurrent step execution

## 3. Complete List of Files Involved

### 3.1 Core Files to Modify

| File Path | Description | Required Changes |
|-----------|-------------|------------------|
| `/src/core/dependency_container.py` | Loads and registers pipelines | Add support for loading Python-based pipeline definitions |
| `/src/core/pipeline_definition.py` | Defines pipeline structure | Add methods for programmatic construction |
| `/src/core/step_config.py` | Defines step configuration | Enhance with inline condition support |
| `/src/core/dag_validator.py` | Validates pipeline structure | Support new dependency syntax |
| `/src/core/dag_executor.py` | Executes pipeline steps | Handle inline conditions and enhanced loops |
| `/src/core/loop_execution_strategy.py` | Manages loop execution | Support new loop syntax |
| `/src/plugins/plugin_base.py` | Base class for all plugins | No changes needed (maintain compatibility) |

### 3.2 New Files to Create

| File Path | Description | Purpose |
|-----------|-------------|---------|
| `/src/core/pipeline_builder.py` | Fluent API for pipeline construction | Programmatic pipeline building |
| `/src/core/condition_parser.py` | Parses inline condition expressions | Evaluate string-based conditions |
| `/src/core/pipeline_compiler.py` | Compiles Python pipelines to YAML | Export programmatic pipelines |
| `/src/cli/pipeline_generate.py` | CLI command for pipeline generation | Interactive pipeline creation |

### 3.3 Files for Testing

| File Path | Description | Test Coverage |
|-----------|-------------|---------------|
| `/tests/test_pipeline_builder.py` | Tests for pipeline builder | Fluent API functionality |
| `/tests/test_condition_parser.py` | Tests for condition parsing | Expression evaluation |
| `/tests/test_enhanced_control_flow.py` | Integration tests | End-to-end control flow |


### 3.4 Documentation Files

| File Path | Description |
|-----------|-------------|
| `/docs/enhanced-control-flow-guide.md` | User guide for new features |
| `/docs/migration-guide.md` | Guide for migrating existing pipelines |
| `/examples/control-flow-examples/` | Example pipelines using new features |

## 4. Detailed Implementation Steps

### Phase 1: Enhanced YAML Syntax (Week 1-2)

#### Step 1.1: Extend Step Configuration Schema

**File**: `/src/core/step_config.py`

```python
# Add to existing imports
from typing import Union, Callable
from dataclasses import dataclass

@dataclass
class ConditionalDependency:
    """Represents a dependency with an inline condition."""
    step: str
    when: Optional[str] = None  # Condition expression
    
@dataclass 
class EnhancedStepConfig(StepConfig):
    """Extended step configuration with inline conditions."""
    depends_on: List[Union[str, ConditionalDependency]] = field(default_factory=list)
    
    def __post_init__(self):
        # Convert string dependencies to ConditionalDependency objects
        processed_deps = []
        for dep in self.depends_on:
            if isinstance(dep, str):
                # Check for .true/.false syntax
                if dep.endswith('.true') or dep.endswith('.false'):
                    processed_deps.append(dep)
                else:
                    processed_deps.append(ConditionalDependency(step=dep))
            elif isinstance(dep, dict):
                processed_deps.append(ConditionalDependency(**dep))
            else:
                processed_deps.append(dep)
        self.depends_on = processed_deps
```

#### Step 1.2: Create Condition Parser

**File**: `/src/core/condition_parser.py` (NEW)

```python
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
    
    ALLOWED_NAMES = {'True', 'False', 'None'}
    
    def __init__(self):
        self._cache = {}
    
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
        elif isinstance(node, ast.BinOp):
            if isinstance(node.op, (ast.And, ast.Or)):
                self._validate_ast(node.left)
                self._validate_ast(node.right)
            else:
                raise ValueError(f"Unsupported binary operator: {type(node.op)}")
        elif isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                self._validate_ast(node.operand)
            else:
                raise ValueError(f"Unsupported unary operator: {type(node.op)}")
        elif isinstance(node, ast.Attribute):
            self._validate_ast(node.value)
        elif isinstance(node, ast.Name):
            if node.id not in self.ALLOWED_NAMES:
                pass  # Context variables are allowed
        elif isinstance(node, (ast.Constant, ast.Str, ast.Num)):
            pass  # Literals are safe
        elif isinstance(node, ast.List):
            for elt in node.elts:
                self._validate_ast(elt)
        else:
            raise ValueError(f"Unsupported AST node type: {type(node)}")
    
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
        elif isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.And):
                return self._eval_node(node.left, context) and self._eval_node(node.right, context)
            elif isinstance(node.op, ast.Or):
                return self._eval_node(node.left, context) or self._eval_node(node.right, context)
        elif isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return not self._eval_node(node.operand, context)
        elif isinstance(node, ast.Attribute):
            obj = self._eval_node(node.value, context)
            return getattr(obj, node.attr)
        elif isinstance(node, ast.Name):
            if node.id in self.ALLOWED_NAMES:
                return {'True': True, 'False': False, 'None': None}[node.id]
            return self._get_context_value(context, node.id)
        elif isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.List):
            return [self._eval_node(elt, context) for elt in node.elts]
        else:
            raise ValueError(f"Cannot evaluate node type: {type(node)}")
    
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
```

#### Step 1.3: Update DAG Validator

**File**: `/src/core/dag_validator.py`

```python
# Add to imports
from src.core.step_config import ConditionalDependency

# Update ParsedDependency to handle inline conditions
@dataclass
class ParsedDependency:
    """Represents a parsed dependency from a step configuration."""
    step_name: str
    is_conditional: bool = False
    required_outcome: Optional[bool] = None  # True or False if conditional
    condition_expr: Optional[str] = None  # New: inline condition expression

# Update _parse_dependency method
def _parse_dependency(self, dep: Union[str, ConditionalDependency]) -> ParsedDependency:
    """Parse a dependency into a ParsedDependency object."""
    if isinstance(dep, ConditionalDependency):
        return ParsedDependency(
            step_name=dep.step,
            is_conditional=bool(dep.when),
            condition_expr=dep.when
        )
    elif isinstance(dep, str):
        # Existing logic for string dependencies
        match = CONDITIONAL_DEP_REGEX.match(dep)
        if match:
            step_name, outcome_str = match.groups()
            return ParsedDependency(
                step_name=step_name,
                is_conditional=True,
                required_outcome=outcome_str.lower() == 'true'
            )
        else:
            return ParsedDependency(step_name=dep)
    else:
        raise ValueError(f"Invalid dependency type: {type(dep)}")
```

#### Step 1.4: Update DAG Executor

**File**: `/src/core/dag_executor.py`

```python
# Add to imports
from src.core.condition_parser import ConditionParser

# Add to DAGExecutor.__init__
self._condition_parser = ConditionParser()

# Update _check_dependencies method
async def _check_dependencies(self, step: StepConfig, context: PipelineContext) -> bool:
    """Check if all dependencies for a step are satisfied."""
    for dep in self._parsed_dependencies.get(step.name, []):
        dep_status = self._dag_state.get_step_status(dep.step_name)
        
        if dep_status == StepStatus.FAILED:
            return False
        elif dep_status != StepStatus.COMPLETED:
            return False
        
        # Handle inline conditions
        if dep.is_conditional and dep.condition_expr:
            try:
                # Evaluate the inline condition
                condition_result = self._condition_parser.evaluate(
                    dep.condition_expr, 
                    context._data
                )
                if not condition_result:
                    logger.debug(
                        f"Step '{step.name}' dependency on '{dep.step_name}' "
                        f"not satisfied: condition '{dep.condition_expr}' is False"
                    )
                    return False
            except Exception as e:
                logger.error(
                    f"Error evaluating condition '{dep.condition_expr}' "
                    f"for step '{step.name}': {e}"
                )
                return False
        
        # Handle traditional .true/.false dependencies
        elif dep.is_conditional and dep.required_outcome is not None:
            step_result = context.get(f"{dep.step_name}_result", None)
            if step_result != dep.required_outcome:
                return False
    
    return True
```

### Phase 2: Pipeline Builder API (Week 2-3)

#### Step 2.1: Create Pipeline Builder

**File**: `/src/core/pipeline_builder.py` (ENHANCE EXISTING)

```python
# This file exists but needs significant enhancement
from typing import Dict, List, Optional, Union, Callable, Any
from dataclasses import dataclass, field
import yaml
from pathlib import Path

from src.core.pipeline_definition import PipelineDefinition, ParamDefinition
from src.core.step_config import StepConfig, LoopConfig, ConditionalDependency

class FluentPipelineBuilder:
    """Fluent API for building pipelines programmatically."""
    
    def __init__(self, pipeline_id: str):
        self.pipeline_id = pipeline_id
        self.name = pipeline_id
        self.description = ""
        self.params: List[ParamDefinition] = []
        self.steps: List[StepConfig] = []
        self._current_step: Optional[StepConfig] = None
        self._step_counter = 0
    
    def with_name(self, name: str) -> 'FluentPipelineBuilder':
        """Set the pipeline name."""
        self.name = name
        return self
    
    def with_description(self, description: str) -> 'FluentPipelineBuilder':
        """Set the pipeline description."""
        self.description = description
        return self
    
    def with_param(
        self, 
        name: str, 
        param_type: str = "string",
        required: bool = True,
        description: str = "",
        default: Any = None
    ) -> 'FluentPipelineBuilder':
        """Add a parameter to the pipeline."""
        self.params.append(ParamDefinition(
            name=name,
            type=param_type,
            required=required,
            description=description,
            default=default
        ))
        return self
    
    def step(
        self, 
        plugin: str,
        name: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        fail_on_error: bool = True
    ) -> 'FluentPipelineBuilder':
        """Add a step to the pipeline."""
        if name is None:
            self._step_counter += 1
            name = f"{plugin}_step_{self._step_counter}"
        
        # Determine dependencies
        depends_on = []
        if self._current_step:
            depends_on = [self._current_step.name]
        
        step = StepConfig(
            name=name,
            plugin=plugin,
            depends_on=depends_on,
            fail_on_error=fail_on_error,
            config=config or {}
        )
        
        self.steps.append(step)
        self._current_step = step
        return self
    
    def branch(self, *branches: Tuple[str, List[Dict[str, Any]]]) -> 'FluentPipelineBuilder':
        """Add conditional branching."""
        if not self._current_step:
            raise ValueError("Cannot add branch without a preceding step")
        
        condition_step_name = f"{self._current_step.name}_condition"
        
        # Create condition_if step
        conditions = []
        for i, (condition_expr, _) in enumerate(branches):
            # Parse the condition expression to create proper condition config
            conditions.append({
                "input_value_path": self._extract_path_from_condition(condition_expr),
                "operator": self._extract_operator_from_condition(condition_expr),
                "comparison_value": self._extract_value_from_condition(condition_expr)
            })
        
        condition_step = StepConfig(
            name=condition_step_name,
            plugin="condition_if",
            depends_on=[self._current_step.name],
            config={
                "conditions": conditions,
                "combine_with": "OR"  # Each branch is independent
            }
        )
        self.steps.append(condition_step)
        
        # Add branch steps
        branch_end_steps = []
        for i, (_, branch_steps) in enumerate(branches):
            branch_dependency = f"{condition_step_name}.{'true' if i == 0 else 'false'}"
            
            for step_config in branch_steps:
                step = StepConfig(
                    name=step_config.get("name", f"branch_{i}_{step_config['plugin']}"),
                    plugin=step_config["plugin"],
                    depends_on=[branch_dependency],
                    fail_on_error=step_config.get("fail_on_error", True),
                    config=step_config.get("config", {})
                )
                self.steps.append(step)
                branch_end_steps.append(step)
                branch_dependency = step.name
        
        # The current step becomes a virtual merge point
        self._current_step = None  # Next step will depend on all branch ends
        return self
    
    def loop_while(
        self,
        condition: str,
        body: Callable[['FluentPipelineBuilder'], None],
        max_iterations: int = 100
    ) -> 'FluentPipelineBuilder':
        """Add a while loop."""
        loop_name = f"loop_while_{len(self.steps) + 1}"
        
        # Create a sub-builder for the loop body
        body_builder = FluentPipelineBuilder(f"{self.pipeline_id}_loop_body")
        body(body_builder)
        
        loop_step = StepConfig(
            name=loop_name,
            plugin="loop_controller",
            depends_on=[self._current_step.name] if self._current_step else [],
            loop_config=LoopConfig(
                body=body_builder.steps,
                condition=condition,
                max_iterations=max_iterations
            )
        )
        
        self.steps.append(loop_step)
        self._current_step = loop_step
        return self
    
    def loop_for_each(
        self,
        collection: str,
        item_name: str,
        body: Callable[['FluentPipelineBuilder'], None]
    ) -> 'FluentPipelineBuilder':
        """Add a for-each loop over a collection."""
        loop_name = f"loop_foreach_{len(self.steps) + 1}"
        
        # Create a sub-builder for the loop body
        body_builder = FluentPipelineBuilder(f"{self.pipeline_id}_loop_body")
        body(body_builder)
        
        loop_step = StepConfig(
            name=loop_name,
            plugin="loop_controller",
            depends_on=[self._current_step.name] if self._current_step else [],
            loop_config=LoopConfig(
                body=body_builder.steps,
                collection=collection,
                item_name=item_name
            )
        )
        
        self.steps.append(loop_step)
        self._current_step = loop_step
        return self
    
    def parallel(self, *parallel_steps: Dict[str, Any]) -> 'FluentPipelineBuilder':
        """Add steps that run in parallel."""
        base_dependencies = [self._current_step.name] if self._current_step else []
        
        parallel_step_names = []
        for step_config in parallel_steps:
            step = StepConfig(
                name=step_config.get("name", f"parallel_{step_config['plugin']}_{len(self.steps)}"),
                plugin=step_config["plugin"],
                depends_on=base_dependencies,
                fail_on_error=step_config.get("fail_on_error", True),
                config=step_config.get("config", {})
            )
            self.steps.append(step)
            parallel_step_names.append(step.name)
        
        # Create a virtual node that depends on all parallel steps
        self._current_step = None  # Next step will depend on all parallel steps
        self._parallel_dependencies = parallel_step_names
        return self
    
    def build(self) -> PipelineDefinition:
        """Build the pipeline definition."""
        return PipelineDefinition(
            id=self.pipeline_id,
            name=self.name,
            description=self.description,
            params=self.params,
            steps=self.steps
        )
    
    def to_yaml(self, output_path: Optional[Path] = None) -> str:
        """Export the pipeline as YAML."""
        pipeline_dict = {
            "id": self.pipeline_id,
            "name": self.name,
            "description": self.description,
            "params": [
                {
                    "name": p.name,
                    "type": p.type,
                    "required": p.required,
                    "description": p.description,
                    "default": p.default
                }
                for p in self.params
            ],
            "steps": []
        }
        
        # Convert steps to YAML-compatible format
        for step in self.steps:
            step_dict = {
                "name": step.name,
                "plugin": step.plugin,
                "depends_on": []
            }
            
            # Handle dependencies
            for dep in step.depends_on:
                if isinstance(dep, ConditionalDependency):
                    if dep.when:
                        step_dict["depends_on"].append({
                            "step": dep.step,
                            "when": dep.when
                        })
                    else:
                        step_dict["depends_on"].append(dep.step)
                else:
                    step_dict["depends_on"].append(dep)
            
            if step.fail_on_error is False:
                step_dict["fail_on_error"] = False
            
            if step.config:
                step_dict["config"] = step.config
            
            if step.loop_config:
                step_dict["loop_config"] = self._loop_config_to_dict(step.loop_config)
            
            pipeline_dict["steps"].append(step_dict)
        
        yaml_content = yaml.dump(pipeline_dict, sort_keys=False, default_flow_style=False)
        
        if output_path:
            output_path.write_text(yaml_content)
        
        return yaml_content
    
    def _loop_config_to_dict(self, loop_config: LoopConfig) -> Dict[str, Any]:
        """Convert LoopConfig to dictionary for YAML serialization."""
        config_dict = {}
        
        if loop_config.condition:
            config_dict["condition"] = loop_config.condition
        if loop_config.collection:
            config_dict["collection"] = loop_config.collection
        if loop_config.item_name:
            config_dict["item_name"] = loop_config.item_name
        if loop_config.max_iterations != 100:
            config_dict["max_iterations"] = loop_config.max_iterations
        
        # Convert body steps
        if loop_config.body:
            config_dict["body"] = []
            for step in loop_config.body:
                body_step = {
                    "name": step.name,
                    "plugin": step.plugin,
                    "depends_on": step.depends_on
                }
                if step.config:
                    body_step["config"] = step.config
                config_dict["body"].append(body_step)
        
        return config_dict
    
    def _extract_path_from_condition(self, condition: str) -> str:
        """Extract the variable path from a condition expression."""
        # Simple parser - in reality, use the ConditionParser AST
        parts = condition.split()
        return parts[0] if parts else ""
    
    def _extract_operator_from_condition(self, condition: str) -> str:
        """Extract the operator from a condition expression."""
        operator_map = {
            "==": "equals",
            "!=": "not_equals",
            "<": "less_than",
            ">": "greater_than",
            "<=": "less_than_or_equal",
            ">=": "greater_than_or_equal",
            "in": "contains"
        }
        for op, name in operator_map.items():
            if op in condition:
                return name
        return "equals"
    
    def _extract_value_from_condition(self, condition: str) -> Any:
        """Extract the comparison value from a condition expression."""
        # Simple parser - in reality, use the ConditionParser AST
        parts = condition.split()
        if len(parts) >= 3:
            value = parts[2].strip("'\"")
            # Try to convert to appropriate type
            try:
                return int(value)
            except ValueError:
                try:
                    return float(value)
                except ValueError:
                    return value
        return None
```

### Phase 3: Enhanced Loop Syntax (Week 3-4)

#### Step 3.1: Update Loop Configuration

**File**: `/src/core/step_config.py`

```python
# Add enhanced loop configuration
@dataclass
class EnhancedLoopConfig(LoopConfig):
    """Enhanced loop configuration with better syntax support."""
    # Additional fields for new loop types
    foreach: Optional[str] = None  # Alternative to 'collection'
    while_expr: Optional[str] = None  # Alternative to 'condition'
    until_expr: Optional[str] = None  # Loop until condition is true
    
    def __post_init__(self):
        # Map new syntax to existing fields
        if self.foreach and not self.collection:
            self.collection = self.foreach
        if self.while_expr and not self.condition:
            self.condition = self.while_expr
```

#### Step 3.2: Update YAML Parser

**File**: `/src/core/dependency_container.py`

```python
# Update _parse_step_configs to handle enhanced syntax
def _parse_step_configs(self, steps_data: List[Dict[str, Any]]) -> List[StepConfig]:
    """Parse step configurations from YAML data."""
    steps = []
    
    for step in steps_data:
        # Handle enhanced loop syntax
        if "loop" in step:
            loop_data = step["loop"]
            
            # Convert simplified loop syntax to full loop_config
            loop_config = self._parse_enhanced_loop(loop_data)
            
            # Create step with loop
            step_config = StepConfig(
                name=step["name"],
                plugin="loop_controller",
                depends_on=step.get("depends_on", []),
                loop_config=loop_config
            )
        else:
            # Parse regular step or step with loop_config
            # ... existing logic ...
            pass
            
        steps.append(step_config)
    
    return steps

def _parse_enhanced_loop(self, loop_data: Dict[str, Any]) -> LoopConfig:
    """Parse enhanced loop syntax."""
    # Handle different loop styles
    if "over" in loop_data:  # for-each style
        return LoopConfig(
            collection=loop_data["over"],
            item_name=loop_data.get("as", "item"),
            index_name=loop_data.get("index"),
            body=self._parse_step_configs(loop_data.get("steps", []))
        )
    elif "while" in loop_data:  # while loop
        return LoopConfig(
            condition=loop_data["while"],
            max_iterations=loop_data.get("max", 100),
            body=self._parse_step_configs(loop_data.get("steps", []))
        )
    elif "until" in loop_data:  # do-until loop
        return LoopConfig(
            condition=f"not ({loop_data['until']})",
            max_iterations=loop_data.get("max", 100),
            body=self._parse_step_configs(loop_data.get("steps", []))
        )
    else:
        # Fall back to traditional syntax
        return LoopConfig(
            collection=loop_data.get("collection"),
            condition=loop_data.get("condition"),
            body=self._parse_step_configs(loop_data.get("body", []))
        )
```

### Phase 4: CLI Integration (Week 4)

#### Step 4.1: Create Pipeline Generation Command

**File**: `/src/cli/pipeline_generate.py` (NEW)

```python
import typer
from typing import Optional, List
from pathlib import Path
import yaml

from src.core.pipeline_builder import FluentPipelineBuilder
from src.core.dependency_container import DependencyContainer

app = typer.Typer(help="Generate pipelines programmatically")

@app.command()
def create(
    pipeline_id: str = typer.Argument(..., help="Unique identifier for the pipeline"),
    name: Optional[str] = typer.Option(None, help="Human-readable name"),
    description: Optional[str] = typer.Option(None, help="Pipeline description"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output YAML file path"),
    interactive: bool = typer.Option(False, "--interactive", "-i", help="Interactive mode")
):
    """Create a new pipeline using the fluent API."""
    if interactive:
        builder = create_pipeline_interactive(pipeline_id)
    else:
        builder = FluentPipelineBuilder(pipeline_id)
        if name:
            builder.with_name(name)
        if description:
            builder.with_description(description)
    
    # Export to YAML
    yaml_content = builder.to_yaml()
    
    if output:
        output.write_text(yaml_content)
        typer.echo(f"Pipeline saved to {output}")
    else:
        typer.echo(yaml_content)

def create_pipeline_interactive(pipeline_id: str) -> FluentPipelineBuilder:
    """Create a pipeline interactively."""
    builder = FluentPipelineBuilder(pipeline_id)
    
    # Get basic info
    name = typer.prompt("Pipeline name", default=pipeline_id)
    description = typer.prompt("Pipeline description", default="")
    
    builder.with_name(name).with_description(description)
    
    # Add parameters
    while typer.confirm("Add a parameter?", default=True):
        param_name = typer.prompt("Parameter name")
        param_type = typer.prompt("Parameter type", default="string")
        required = typer.confirm("Required?", default=True)
        param_desc = typer.prompt("Description", default="")
        
        builder.with_param(param_name, param_type, required, param_desc)
    
    # Add steps
    while typer.confirm("Add a step?", default=True):
        add_step_interactive(builder)
    
    return builder

def add_step_interactive(builder: FluentPipelineBuilder):
    """Add a step interactively."""
    step_type = typer.prompt(
        "Step type",
        type=typer.Choice(["simple", "branch", "loop", "parallel"])
    )
    
    if step_type == "simple":
        plugin = typer.prompt("Plugin name")
        name = typer.prompt("Step name (optional)", default="")
        builder.step(plugin, name=name if name else None)
    
    elif step_type == "branch":
        num_branches = typer.prompt("Number of branches", type=int, default=2)
        branches = []
        
        for i in range(num_branches):
            typer.echo(f"\nBranch {i + 1}:")
            condition = typer.prompt("Condition expression")
            # Simplified - in reality, would recursively build branch steps
            branches.append((condition, []))
        
        builder.branch(*branches)
    
    elif step_type == "loop":
        loop_type = typer.prompt(
            "Loop type",
            type=typer.Choice(["foreach", "while", "until"])
        )
        
        if loop_type == "foreach":
            collection = typer.prompt("Collection name")
            item_name = typer.prompt("Item variable name", default="item")
            builder.loop_for_each(collection, item_name, lambda b: add_step_interactive(b))
        
        elif loop_type == "while":
            condition = typer.prompt("While condition")
            builder.loop_while(condition, lambda b: add_step_interactive(b))

@app.command()
def from_code(
    python_file: Path = typer.Argument(..., help="Python file defining the pipeline"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output YAML file path")
):
    """Generate pipeline YAML from Python code."""
    # Import and execute the Python file
    import importlib.util
    spec = importlib.util.spec_from_file_location("pipeline_module", python_file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    # Look for a 'pipeline' variable or 'build_pipeline' function
    if hasattr(module, 'pipeline'):
        pipeline = module.pipeline
    elif hasattr(module, 'build_pipeline'):
        pipeline = module.build_pipeline()
    else:
        raise ValueError("Python file must define 'pipeline' variable or 'build_pipeline()' function")
    
    # Generate YAML
    if isinstance(pipeline, FluentPipelineBuilder):
        yaml_content = pipeline.to_yaml()
    elif isinstance(pipeline, PipelineDefinition):
        yaml_content = yaml.dump(pipeline.to_dict())
    else:
        raise ValueError("Pipeline must be FluentPipelineBuilder or PipelineDefinition")
    
    if output:
        output.write_text(yaml_content)
        typer.echo(f"Pipeline saved to {output}")
    else:
        typer.echo(yaml_content)
```

#### Step 4.2: Update Main CLI

**File**: `/src/cli/main.py`

```python
# Add to imports
from src.cli import pipeline_generate

# Add to the main app
app.add_typer(pipeline_generate.app, name="generate", help="Generate pipelines")
```

### Phase 5: Testing and Migration (Week 5)

#### Step 5.1: Create Comprehensive Tests

**File**: `/tests/test_enhanced_control_flow.py` (NEW)

```python
import pytest
from src.core.pipeline_builder import FluentPipelineBuilder
from src.core.pipeline_definition import PipelineDefinition
from src.core.dependency_container import DependencyContainer
from src.core.condition_parser import ConditionParser

class TestEnhancedControlFlow:
    """Test suite for enhanced control flow features."""
    
    def test_inline_conditions(self):
        """Test inline condition syntax in YAML."""
        yaml_content = """
        id: test_inline_conditions
        name: Test Inline Conditions
        steps:
          - name: check_value
            plugin: data_extractor
            
          - name: high_value_handler
            plugin: display_message
            depends_on:
              - step: check_value
                when: "value > 100"
                
          - name: low_value_handler
            plugin: display_message
            depends_on:
              - step: check_value
                when: "value <= 100"
        """
        # Test that pipeline loads correctly
        # Test that conditions are parsed
        # Test that execution follows correct path
    
    def test_fluent_builder_basic(self):
        """Test basic fluent pipeline builder."""
        pipeline = (
            FluentPipelineBuilder("test_pipeline")
            .with_name("Test Pipeline")
            .with_description("A test pipeline")
            .with_param("input_text", "string", True, "Input text to process")
            .step("text_processor", config={"mode": "analyze"})
            .step("summarizer")
            .build()
        )
        
        assert pipeline.id == "test_pipeline"
        assert len(pipeline.steps) == 2
        assert pipeline.steps[1].depends_on == ["text_processor_step_1"]
    
    def test_fluent_builder_branching(self):
        """Test branching with fluent builder."""
        pipeline = (
            FluentPipelineBuilder("test_branching")
            .step("data_extractor")
            .branch(
                ("priority == 'high'", [
                    {"plugin": "urgent_handler", "name": "handle_urgent"}
                ]),
                ("priority == 'low'", [
                    {"plugin": "normal_handler", "name": "handle_normal"}
                ])
            )
            .build()
        )
        
        # Verify condition_if step was created
        condition_steps = [s for s in pipeline.steps if s.plugin == "condition_if"]
        assert len(condition_steps) == 1
        
        # Verify branch steps have correct dependencies
        urgent_steps = [s for s in pipeline.steps if s.name == "handle_urgent"]
        assert urgent_steps[0].depends_on[0].endswith(".true")
    
    def test_fluent_builder_loops(self):
        """Test loop creation with fluent builder."""
        pipeline = (
            FluentPipelineBuilder("test_loops")
            .step("get_items")
            .loop_for_each("items", "current_item", lambda b: 
                b.step("process_item")
                 .step("save_result")
            )
            .step("summarize_all")
            .build()
        )
        
        # Find loop step
        loop_steps = [s for s in pipeline.steps if s.plugin == "loop_controller"]
        assert len(loop_steps) == 1
        assert loop_steps[0].loop_config is not None
        assert loop_steps[0].loop_config.collection == "items"
        assert len(loop_steps[0].loop_config.body) == 2
    
    def test_yaml_export(self):
        """Test YAML export functionality."""
        pipeline = (
            FluentPipelineBuilder("test_export")
            .with_name("Test Export")
            .step("downloader")
            .step("processor")
            .build()
        )
        
        yaml_content = pipeline.to_yaml()
        assert "id: test_export" in yaml_content
        assert "name: Test Export" in yaml_content
        assert "plugin: downloader" in yaml_content

class TestConditionParser:
    """Test suite for condition parser."""
    
    def test_simple_comparisons(self):
        """Test simple comparison expressions."""
        parser = ConditionParser()
        context = {"value": 10, "status": "active"}
        
        assert parser.evaluate("value > 5", context) is True
        assert parser.evaluate("value < 5", context) is False
        assert parser.evaluate("status == 'active'", context) is True
        assert parser.evaluate("status != 'inactive'", context) is True
    
    def test_complex_expressions(self):
        """Test complex boolean expressions."""
        parser = ConditionParser()
        context = {
            "count": 10,
            "status": "active",
            "priority": "high"
        }
        
        assert parser.evaluate(
            "count > 5 and status == 'active'", 
            context
        ) is True
        
        assert parser.evaluate(
            "count < 5 or priority == 'high'", 
            context
        ) is True
    
    def test_nested_attributes(self):
        """Test accessing nested attributes."""
        parser = ConditionParser()
        context = {
            "data": {
                "user": {
                    "age": 25,
                    "status": "active"
                }
            }
        }
        
        assert parser.evaluate("data.user.age >= 18", context) is True
        assert parser.evaluate("data.user.status == 'active'", context) is True
    
    def test_invalid_expressions(self):
        """Test that invalid expressions are rejected."""
        parser = ConditionParser()
        
        with pytest.raises(ValueError):
            parser.parse_expression("import os")  # No imports allowed
        
        with pytest.raises(ValueError):
            parser.parse_expression("eval('malicious')")  # No eval allowed
        
        with pytest.raises(ValueError):
            parser.parse_expression("__import__('os')")  # No __import__
```

#### Step 5.2: Create Migration Guide

**File**: `/docs/control-flow-migration-guide.md` (NEW)

```markdown
# Control Flow Migration Guide

## Overview

This guide helps you migrate existing pipelines to use the new enhanced control flow features

## Migration Strategies

### 1. Gradual Migration (Recommended)

Keep existing pipelines as-is and adopt new features only for new pipelines or during major refactoring.

### 2. Syntax Enhancement

Update existing pipelines to use cleaner syntax without changing behavior:

#### Before:
```yaml
steps:
  - name: check_priority
    plugin: condition_if
    config:
      conditions:
        - input_value_path: "priority"
          operator: "equals"
          comparison_value: "high"
          
  - name: urgent_handler
    plugin: process_urgent
    depends_on: ["check_priority.true"]
```

#### After:
```yaml
steps:
  - name: check_priority
    plugin: data_extractor
    
  - name: urgent_handler
    plugin: process_urgent
    depends_on:
      - step: check_priority
        when: "priority == 'high'"
```

### 3. Loop Syntax Update

#### Before:
```yaml
steps:
  - name: process_loop
    plugin: loop_controller
    loop_config:
      collection: "items"
      item_name: "current_item"
      body:
        - name: process_item
          plugin: item_processor
```

#### After:
```yaml
steps:
  - name: process_loop
    loop:
      over: "${items}"
      as: "current_item"
      steps:
        - name: process_item
          plugin: item_processor
```

## Using the Pipeline Builder

For complex pipelines, consider using the Python builder API:

```python
from src.core.pipeline_builder import FluentPipelineBuilder

# Create pipeline programmatically
pipeline = (
    FluentPipelineBuilder("my_pipeline")
    .with_name("My Enhanced Pipeline")
    .step("data_loader")
    .branch(
        ("data_type == 'video'", [
            {"plugin": "video_processor"},
            {"plugin": "video_transcriber"}
        ]),
        ("data_type == 'text'", [
            {"plugin": "text_analyzer"}
        ])
    )
    .step("summarizer")
    .build()
)

# Export to YAML
yaml_content = pipeline.to_yaml()
```

## Best Practices

1. **Test Thoroughly**: Always test migrated pipelines with production-like data
2. **Version Control**: Keep original pipeline versions for rollback
3. **Document Changes**: Add comments explaining any syntax updates
4. **Incremental Updates**: Migrate one pipeline at a time
5. **Monitor Performance**: Ensure new syntax doesn't impact performance

## Common Patterns

### Pattern 1: Multi-Branch Conditions

```yaml
# Using enhanced syntax
steps:
  - name: router
    plugin: data_analyzer
    
  - name: high_priority
    plugin: urgent_processor
    depends_on:
      - step: router
        when: "priority > 8"
        
  - name: medium_priority
    plugin: normal_processor
    depends_on:
      - step: router
        when: "priority >= 5 and priority <= 8"
        
  - name: low_priority
    plugin: batch_processor
    depends_on:
      - step: router
        when: "priority < 5"
```

### Pattern 2: Nested Loops

```yaml
steps:
  - name: process_categories
    loop:
      over: "${categories}"
      as: "category"
      steps:
        - name: process_items
          loop:
            over: "${category.items}"
            as: "item"
            steps:
              - name: analyze_item
                plugin: item_analyzer
```

### Pattern 3: Conditional Loops

```yaml
steps:
  - name: retry_operation
    loop:
      while: "retry_count < 3 and not success"
      max: 3
      steps:
        - name: attempt_operation
          plugin: operation_executor
          
        - name: check_success
          plugin: status_checker
```

## Troubleshooting

### Issue: Condition expressions not evaluating correctly

**Solution**: Check that variable names in conditions match context keys exactly. Use debug logging to inspect context values.

### Issue: Loop steps not executing

**Solution**: Verify that the collection or condition variable exists in the context before the loop step.

### Issue: YAML syntax errors

**Solution**: Use a YAML validator and ensure proper indentation (2 spaces).

## Getting Help

- Check example pipelines in `/examples/control-flow-examples/`
- Run `praxis generate --help` for CLI assistance
- Review test cases in `/tests/test_enhanced_control_flow.py`
```

### Phase 6: Documentation and Examples (Week 5-6)

#### Step 6.1: Create User Guide

**File**: `/docs/enhanced-control-flow-guide.md` (NEW)

```markdown
# Enhanced Control Flow Guide

## Introduction

Praxis now supports enhanced control flow features that make pipeline creation more intuitive while maintaining full YAML compatibility.

## Features Overview

### 1. Inline Conditions

Define conditions directly in step dependencies:

```yaml
depends_on:
  - step: previous_step
    when: "condition_expression"
```

### 2. Fluent Pipeline Builder

Create pipelines programmatically using Python:

```python
pipeline = (
    FluentPipelineBuilder("my_pipeline")
    .step("plugin_name")
    .branch(...)
    .loop_while(...)
    .build()
)
```

### 3. Enhanced Loop Syntax

More intuitive loop definitions:

```yaml
loop:
  over: "${collection}"
  as: "item"
  steps:
    - name: process
      plugin: processor
```

## Detailed Examples

[Include comprehensive examples for each feature]

## API Reference

[Document all new classes and methods]
```

#### Step 6.2: Create Example Pipelines

**Directory**: `/examples/control-flow-examples/`

Create multiple example files showing different patterns:

1. `basic_branching.yaml` - Simple conditional execution
2. `complex_routing.yaml` - Multi-way branching
3. `nested_loops.yaml` - Loops within loops
4. `programmatic_pipeline.py` - Python-based pipeline
5. `migration_example.yaml` - Before/after migration

## 5. Implementation Timeline

### Week 1-2: Foundation
- Implement enhanced YAML syntax parsing
- Create condition parser
- Update DAG validator and executor

### Week 2-3: Builder API
- Implement FluentPipelineBuilder
- Add YAML export functionality
- Create pipeline compiler

### Week 3-4: Loop Enhancements
- Implement enhanced loop syntax
- Update loop execution strategy
- Add new loop types (foreach, while, until)

### Week 4: CLI Integration
- Create pipeline generation commands
- Add interactive pipeline builder
- Integrate with existing CLI

### Week 5: Testing
- Write comprehensive test suites
- Performance testing

### Week 5-6: Documentation
- Create user guides
- Write migration documentation
- Develop example pipelines
- Update API documentation

## 6. Documentation Update Phase (Week 6-7)

### Phase Overview

A comprehensive documentation update is critical for successful adoption of the enhanced control flow features. This phase ensures all existing documentation is updated and new documentation is created to support users.

### 6.1 Documentation Audit

#### Step 6.1.1: Inventory Existing Documentation

**Files to Review and Update:**

| File Path | Current Content | Required Updates |
|-----------|-----------------|------------------|
| `/docs/hierarchical-breakdown.md` | System architecture overview | Add control flow enhancement section |
| `/docs/development.md` | Development guide | Add pipeline builder usage |
| `/docs/pipeline-plugins-architecture.md` | Pipeline plugin system | Update with new control flow integration |
| `/docs/plugin_connections.md` | Connection system | Add inline condition examples |
| `/docs/pipeline_params.md` | Parameter documentation | Add programmatic parameter definition |
| `/docs/cli.md` | CLI documentation | Add `generate` command documentation |
| `/docs/testing.md` | Testing guide | Add control flow testing patterns |
| `/README.md` | Project overview | Add enhanced control flow features |
| `/src/pipelines/README.md` | Pipeline directory guide | Add new syntax examples |

### 6.2 Update Existing Documentation

#### Step 6.2.1: Update Hierarchical Breakdown

**File**: `/docs/hierarchical-breakdown.md`

Add new section after "Pipeline Execution Flow":

```markdown
### Enhanced Control Flow System

The enhanced control flow system provides multiple ways to define pipeline logic:

1. **Traditional YAML**: Using `condition_if` and `loop_controller` plugins
2. **Enhanced YAML**: Inline conditions and improved loop syntax
3. **Programmatic**: Python-based pipeline builder API

**Control Flow Components:**
- `ConditionParser`: Safely evaluates inline condition expressions
- `FluentPipelineBuilder`: Programmatic pipeline construction
- `EnhancedStepConfig`: Supports inline conditions in dependencies
- `EnhancedLoopConfig`: Simplified loop syntax

**Example - Inline Conditions:**
```yaml
depends_on:
  - step: analyzer
    when: "confidence > 0.8"
```
```

#### Step 6.2.2: Update Development Guide

**File**: `/docs/development.md`

Add new section:

```markdown
## Building Pipelines Programmatically

In addition to YAML-based pipelines, you can now create pipelines using Python:

### Using the Fluent Pipeline Builder

```python
from src.core.pipeline_builder import FluentPipelineBuilder

# Create a pipeline
pipeline = (
    FluentPipelineBuilder("my_pipeline")
    .with_name("My Pipeline")
    .with_description("Processes data conditionally")
    .with_param("input_file", "string", True, "Input file path")
    .step("file_loader")
    .branch(
        ("file_size > 1000000", [
            {"plugin": "large_file_processor"}
        ]),
        ("file_size <= 1000000", [
            {"plugin": "small_file_processor"}
        ])
    )
    .step("summarizer")
    .build()
)

# Export to YAML
yaml_content = pipeline.to_yaml()

# Or save to file
pipeline.to_yaml(Path("my_pipeline.yaml"))
```

### Control Flow Patterns

1. **Conditional Execution**
2. **Loops** (foreach, while, until)
3. **Parallel Execution**
4. **Nested Control Flow**

[Add detailed examples for each pattern]
```

#### Step 6.2.3: Update CLI Documentation

**File**: `/docs/cli.md`

Add new command section:

```markdown
## Pipeline Generation Commands

### generate

Generate pipelines programmatically or interactively.

#### Create a new pipeline interactively:
```bash
praxis generate create my_pipeline --interactive
```

#### Create from Python file:
```bash
praxis generate from-code pipeline_definition.py --output my_pipeline.yaml
```

#### Command Options:
- `--interactive, -i`: Interactive mode for step-by-step pipeline creation
- `--output, -o`: Output file path for generated YAML
- `--template`: Use a template pipeline as starting point

### Examples:

1. **Basic Pipeline Generation:**
```bash
praxis generate create data_processor \
  --name "Data Processing Pipeline" \
  --description "Processes various data types"
```

2. **From Python Definition:**
```python
# my_pipeline.py
from src.core.pipeline_builder import FluentPipelineBuilder

pipeline = FluentPipelineBuilder("advanced_pipeline")
# ... build pipeline ...

# Run: praxis generate from-code my_pipeline.py
```
```

### 6.3 Create New Documentation

#### Step 6.3.1: Control Flow Patterns Guide

**File**: `/docs/control-flow-patterns.md` (NEW)

```markdown
# Control Flow Patterns Guide

## Overview

This guide provides common patterns and best practices for using Praxis's enhanced control flow features.

## Pattern Categories

### 1. Conditional Patterns

#### Simple If-Then-Else
```yaml
steps:
  - name: evaluate
    plugin: data_analyzer
    
  - name: true_path
    plugin: processor_a
    depends_on:
      - step: evaluate
        when: "result == 'success'"
        
  - name: false_path
    plugin: processor_b
    depends_on:
      - step: evaluate
        when: "result != 'success'"
```

#### Multi-Way Branching
```yaml
steps:
  - name: classifier
    plugin: content_classifier
    
  - name: handle_video
    plugin: video_processor
    depends_on:
      - step: classifier
        when: "content_type == 'video'"
        
  - name: handle_audio
    plugin: audio_processor
    depends_on:
      - step: classifier
        when: "content_type == 'audio'"
        
  - name: handle_text
    plugin: text_processor
    depends_on:
      - step: classifier
        when: "content_type == 'text'"
```

### 2. Loop Patterns

#### Process Collection
```yaml
steps:
  - name: process_items
    loop:
      over: "${items}"
      as: "item"
      index: "idx"
      steps:
        - name: validate
          plugin: validator
          config:
            item: "${item}"
            
        - name: process
          plugin: processor
          depends_on: ["validate"]
```

#### Retry Pattern
```yaml
steps:
  - name: retry_operation
    loop:
      while: "attempts < 3 and not success"
      max: 3
      delay: 1000  # milliseconds
      steps:
        - name: attempt
          plugin: operation
          fail_on_error: false
          
        - name: check_success
          plugin: status_checker
```

#### Pagination Pattern
```yaml
steps:
  - name: paginate_results
    loop:
      while: "has_next_page"
      max: 100
      steps:
        - name: fetch_page
          plugin: api_fetcher
          config:
            page: "${current_page}"
            
        - name: process_page
          plugin: data_processor
          
        - name: update_pagination
          plugin: pagination_updater
```

### 3. Complex Patterns

#### Nested Loops with Conditions
```yaml
steps:
  - name: process_categories
    loop:
      over: "${categories}"
      as: "category"
      steps:
        - name: check_category
          plugin: category_validator
          
        - name: process_items
          loop:
            over: "${category.items}"
            as: "item"
            steps:
              - name: process_if_valid
                plugin: item_processor
                depends_on:
                  - step: check_category
                    when: "is_valid == true"
```

#### Fork-Join Pattern
```yaml
steps:
  - name: splitter
    plugin: data_splitter
    
  - name: process_chunk_1
    plugin: chunk_processor
    depends_on: ["splitter"]
    config:
      chunk_index: 0
      
  - name: process_chunk_2
    plugin: chunk_processor
    depends_on: ["splitter"]
    config:
      chunk_index: 1
      
  - name: process_chunk_3
    plugin: chunk_processor
    depends_on: ["splitter"]
    config:
      chunk_index: 2
      
  - name: merge_results
    plugin: result_merger
    depends_on: 
      - "process_chunk_1"
      - "process_chunk_2"
      - "process_chunk_3"
```

## Best Practices

1. **Keep Conditions Simple**: Complex conditions should be evaluated in a separate step
2. **Limit Loop Depth**: Avoid deeply nested loops for maintainability
3. **Use Meaningful Names**: Step names should clearly indicate their purpose
4. **Handle Edge Cases**: Always consider empty collections and failed conditions
5. **Set Loop Limits**: Always specify `max_iterations` to prevent infinite loops

## Anti-Patterns to Avoid

### 1. Overly Complex Conditions
❌ **Avoid:**
```yaml
depends_on:
  - step: check
    when: "(a > 5 and b < 10) or (c == 'test' and d != null) or (e in ['x', 'y', 'z'] and f > 0)"
```

✅ **Prefer:**
```yaml
steps:
  - name: complex_check
    plugin: condition_evaluator
    config:
      conditions:
        - check_a_b
        - check_c_d
        - check_e_f
        
  - name: process
    depends_on:
      - step: complex_check
        when: "result == true"
```

### 2. Unbounded Loops
❌ **Avoid:**
```yaml
loop:
  while: "should_continue"
  # No max_iterations!
```

✅ **Prefer:**
```yaml
loop:
  while: "should_continue"
  max: 1000  # Always set a reasonable limit
```

## Performance Considerations

1. **Parallel When Possible**: Use parallel execution for independent operations
2. **Minimize Context Size**: Large contexts in loops can impact performance
3. **Batch Operations**: Process multiple items per iteration when appropriate
4. **Early Exit**: Use `fail_fast` in loops when appropriate

## Debugging Tips

1. **Use Descriptive Steps**: Add logging steps to track control flow
2. **Test Conditions**: Use the `condition_if` plugin to test complex conditions
3. **Validate Loop Data**: Check collection contents before loops
4. **Monitor Progress**: Use progress callbacks to track execution
```

#### Step 6.3.2: API Reference

**File**: `/docs/api-reference/control-flow.md` (NEW)

```markdown
# Control Flow API Reference

## Classes

### FluentPipelineBuilder

Provides a fluent interface for building pipelines programmatically.

#### Constructor
```python
FluentPipelineBuilder(pipeline_id: str)
```

#### Methods

##### with_name
```python
with_name(name: str) -> FluentPipelineBuilder
```
Sets the human-readable name for the pipeline.

##### with_description
```python
with_description(description: str) -> FluentPipelineBuilder
```
Sets the pipeline description.

##### with_param
```python
with_param(
    name: str,
    param_type: str = "string",
    required: bool = True,
    description: str = "",
    default: Any = None
) -> FluentPipelineBuilder
```
Adds a parameter to the pipeline.

##### step
```python
step(
    plugin: str,
    name: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    fail_on_error: bool = True
) -> FluentPipelineBuilder
```
Adds a step to the pipeline.

##### branch
```python
branch(
    *branches: Tuple[str, List[Dict[str, Any]]]
) -> FluentPipelineBuilder
```
Adds conditional branching to the pipeline.

##### loop_while
```python
loop_while(
    condition: str,
    body: Callable[[FluentPipelineBuilder], None],
    max_iterations: int = 100
) -> FluentPipelineBuilder
```
Adds a while loop to the pipeline.

##### loop_for_each
```python
loop_for_each(
    collection: str,
    item_name: str,
    body: Callable[[FluentPipelineBuilder], None]
) -> FluentPipelineBuilder
```
Adds a for-each loop over a collection.

##### parallel
```python
parallel(
    *parallel_steps: Dict[str, Any]
) -> FluentPipelineBuilder
```
Adds steps that execute in parallel.

##### build
```python
build() -> PipelineDefinition
```
Builds and returns the pipeline definition.

##### to_yaml
```python
to_yaml(output_path: Optional[Path] = None) -> str
```
Exports the pipeline as YAML.

### ConditionParser

Safely parses and evaluates condition expressions.

#### Methods

##### parse_expression
```python
parse_expression(expr: str) -> ast.AST
```
Parses a condition expression into an AST.

##### evaluate
```python
evaluate(expr: str, context: Dict[str, Any]) -> Any
```
Evaluates a condition expression against a context.

### ConditionalDependency

Represents a dependency with an inline condition.

#### Attributes
- `step: str` - The step name to depend on
- `when: Optional[str]` - The condition expression

### EnhancedLoopConfig

Enhanced loop configuration with improved syntax support.

#### Attributes
- `foreach: Optional[str]` - Alternative to 'collection'
- `while_expr: Optional[str]` - Alternative to 'condition'
- `until_expr: Optional[str]` - Loop until condition is true

## YAML Syntax Reference

### Inline Conditions
```yaml
depends_on:
  - step: previous_step
    when: "condition_expression"
```

### Enhanced Loop Syntax

#### For-Each Loop
```yaml
loop:
  over: "${collection_name}"
  as: "item_variable"
  index: "index_variable"  # optional
  steps:
    - name: process_item
      plugin: processor
```

#### While Loop
```yaml
loop:
  while: "condition_expression"
  max: 100  # maximum iterations
  delay: 1000  # milliseconds between iterations (optional)
  steps:
    - name: do_work
      plugin: worker
```

#### Until Loop
```yaml
loop:
  until: "condition_expression"
  max: 100
  steps:
    - name: try_operation
      plugin: operation
```

## Condition Expression Syntax

### Supported Operators

| Operator | Description | Example |
|----------|-------------|---------|
| `==` | Equals | `status == 'complete'` |
| `!=` | Not equals | `count != 0` |
| `<` | Less than | `value < 100` |
| `>` | Greater than | `score > 80` |
| `<=` | Less than or equal | `age <= 65` |
| `>=` | Greater than or equal | `progress >= 50` |
| `in` | Contains | `'error' in message` |
| `not in` | Does not contain | `item not in processed` |
| `and` | Logical AND | `a > 0 and b < 10` |
| `or` | Logical OR | `status == 'done' or timeout` |
| `not` | Logical NOT | `not is_valid` |

### Accessing Context Values

- Simple values: `variable_name`
- Nested values: `object.property`
- Deep nesting: `data.user.profile.age`

### Examples

```python
# Simple comparison
"count > 0"

# String comparison
"status == 'active'"

# Complex condition
"score >= 80 and attempts < 3"

# Nested property access
"user.account.balance > 1000"

# List membership
"category in ['video', 'audio']"
```
```

### 6.4 Update README Files

#### Step 6.4.1: Update Main README

**File**: `/README.md`

Add section after "Key Features":

```markdown
### Enhanced Control Flow 🚀

Praxis now supports multiple ways to define pipeline control flow:

**1. Enhanced YAML Syntax**
```yaml
steps:
  - name: process_if_large
    plugin: large_file_processor
    depends_on:
      - step: check_size
        when: "file_size > 1000000"
```

**2. Improved Loops**
```yaml
loop:
  over: "${items}"
  as: "item"
  steps:
    - name: process
      plugin: processor
```

**3. Programmatic Pipeline Building**
```python
pipeline = (
    FluentPipelineBuilder("my_pipeline")
    .step("loader")
    .branch(
        ("type == 'A'", [{"plugin": "handler_a"}]),
        ("type == 'B'", [{"plugin": "handler_b"}])
    )
    .build()
)
```

See the [Enhanced Control Flow Guide](docs/enhanced-control-flow-guide.md) for details.
```

#### Step 6.4.2: Update Pipelines README

**File**: `/src/pipelines/README.md`

Add new section:

```markdown
## Pipeline Definition Methods

### 1. Traditional YAML

Standard YAML files in this directory:
```yaml
id: my_pipeline
name: My Pipeline
steps:
  - name: step1
    plugin: plugin1
```

### 2. Enhanced YAML

YAML with inline conditions and improved loops:
```yaml
steps:
  - name: conditional_step
    plugin: processor
    depends_on:
      - step: checker
        when: "condition == true"
        
  - name: loop_step
    loop:
      over: "${collection}"
      as: "item"
      steps:
        - name: process
          plugin: processor
```

### 3. Python Definitions

Create pipelines programmatically and export to YAML:
```python
# pipelines/my_pipeline.py
from src.core.pipeline_builder import FluentPipelineBuilder

pipeline = FluentPipelineBuilder("my_pipeline")
# ... build pipeline ...

# Generate YAML:
# praxis generate from-code pipelines/my_pipeline.py
```
```

### 6.5 Create Video Tutorials Scripts

#### Step 6.5.1: Tutorial Scripts

**File**: `/docs/tutorials/control-flow-video-scripts.md` (NEW)

```markdown
# Control Flow Video Tutorial Scripts

## Video 1: Introduction to Enhanced Control Flow (5 min)

### Script:
"Welcome to Praxis Enhanced Control Flow. In this series, we'll explore the new control flow features that make building complex pipelines easier than ever.

Previously, control flow in Praxis required verbose YAML configurations using specialized plugins. Now, we have three powerful approaches:

1. Enhanced YAML syntax with inline conditions
2. Improved loop definitions
3. Programmatic pipeline building with Python

Let's start with a simple example..."

[Continue with detailed scripts for each video]

## Video 2: Inline Conditions (10 min)
## Video 3: Enhanced Loops (10 min)
## Video 4: Pipeline Builder API (15 min)
## Video 5: Migration Guide (10 min)
```

### 6.6 Documentation Quality Assurance

#### Step 6.6.1: Documentation Checklist

**File**: `/docs/documentation-checklist.md` (NEW)

```markdown
# Documentation Update Checklist

## Pre-Release Checklist

### Core Documentation
- [ ] README.md updated with new features
- [ ] All existing docs reviewed for accuracy
- [ ] New feature documentation complete
- [ ] API reference complete
- [ ] Migration guide tested with real pipelines

### Code Documentation
- [ ] All new classes have docstrings
- [ ] All public methods documented
- [ ] Complex algorithms have inline comments
- [ ] Type hints added throughout

### Examples
- [ ] Basic examples for each feature
- [ ] Complex real-world examples
- [ ] Anti-pattern examples
- [ ] Performance optimization examples

### Testing Documentation
- [ ] Test cases documented
- [ ] Testing guide updated
- [ ] CI/CD documentation updated

### User Guides
- [ ] Getting started guide updated
- [ ] Control flow patterns guide complete
- [ ] Troubleshooting guide updated
- [ ] FAQ section updated

### Developer Documentation
- [ ] Architecture diagrams updated
- [ ] Development guide enhanced
- [ ] Contributing guide updated
- [ ] Code style guide updated

## Post-Release Checklist

- [ ] Community feedback incorporated
- [ ] Common issues documented
- [ ] Performance tips added
- [ ] Advanced patterns documented
```

## 7. Rollout Strategy

### Phase 1: Alpha Release (Internal Testing)
1. Deploy to development environment
2. Run all existing pipelines to verify compatibility
3. Create test pipelines using new features
4. Gather feedback from development team

### Phase 2: Beta Release (Limited Rollout)
1. Deploy to staging environment
2. Migrate select non-critical pipelines
3. Monitor performance and stability
4. Collect user feedback

### Phase 3: General Availability
1. Deploy to production
2. Announce new features
3. Provide migration support
4. Monitor adoption metrics

## 8. Success Metrics

1. **Developer Adoption**: 50% of new pipelines use enhanced features within 3 months
2. **Performance**: No regression in pipeline execution time
3. **Code Reduction**: 30-50% reduction in YAML lines for complex pipelines
4. **User Satisfaction**: Positive feedback on developer ergonomics

## 8. Risk Mitigation

### Risk 1: Breaking Existing Pipelines
**Mitigation**: Comprehensive testing, gradual rollout, feature flags

### Risk 2: Performance Degradation
**Mitigation**: Performance benchmarks, profiling, optimization

### Risk 3: Complexity Increase
**Mitigation**: Clear documentation, examples, migration tools

### Risk 4: User Adoption
**Mitigation**: Training materials, migration support, clear benefits communication

## 9. Future Enhancements

1. **Visual Pipeline Builder**: GUI for creating pipelines
2. **Pipeline Optimization**: Automatic optimization of pipeline structure
3. **Advanced Conditions**: Support for more complex condition expressions
4. **Pipeline Templates**: Reusable pipeline patterns
5. **VS Code Extension**: IntelliSense for YAML pipeline authoring

## 10. Legacy Code Removal Phase (Final Phase - Brutal Refactor)

Since the flow control plugins have already been deleted and this is not yet in production, we can perform a complete removal of all legacy control flow code. This phase should be executed after the new enhanced control flow system is fully implemented and tested.

### 10.1 Core Module Cleanup

#### Step 10.1.1: Remove Conditional Dependency Patterns

**File**: `/src/core/dag_executor.py`
- Remove lines 119-120: `CONDITIONAL_DEP_REGEX` definition
- Remove lines 601-612: Conditional step outcome storage logic
- Simplify `_check_dependencies` to remove `.true`/`.false` handling
- Remove any logic that stores boolean outcomes for steps

**File**: `/src/core/dag_validator.py`
- Remove lines 11-12: `CONDITIONAL_DEP_REGEX` definition
- Remove lines 14-20: Update `ParsedDependency` to remove conditional fields
- Remove lines 93-112: Simplify `_parse_dependency` method
- Remove all `.true`/`.false` suffix parsing logic

**File**: `/src/core/connections.py`
- Remove lines 17-20: `CONDITIONAL_DEP_REGEX` import and usage
- Remove lines 376-392: Simplify `_find_compatible_outputs` method
- Remove all conditional dependency handling in connection resolution

#### Step 10.1.2: Remove Loop Configuration

**File**: `/src/core/step_config.py`
- Remove lines 5-33: Delete entire `LoopConfig` dataclass
- Remove line 86: Remove `loop_config` field from `StepConfig`
- Remove lines 95-100: Remove loop config initialization logic
- Update `StepConfig` to be a simple step without loop support

**File**: `/src/core/loop_execution_strategy.py`
- **DELETE ENTIRE FILE**: Remove loop execution strategy

**File**: `/src/core/dag_executor.py`
- Remove line 5: Remove `LoopConfig` import
- Remove lines 204-217: Delete `_execute_loop` method
- Remove lines 565-579: Remove loop execution logic from `executeDAG`
- Simplify execution to handle only sequential/parallel steps

#### Step 10.1.3: Clean Pipeline Loading

**File**: `/src/core/dependency_container.py`
- Remove line 10: Remove `LoopConfig` import
- Remove lines 260-296: Simplify `_parse_step_configs` method
- Remove all loop configuration parsing logic
- Remove nested step parsing for loop bodies

### 10.2 Test Suite Cleanup

#### Step 10.2.1: Remove Conditional Tests

**File**: `/tests/core/test_dag_validator.py`
- Remove lines 127-154: Delete conditional dependency parsing tests
- Remove lines 200-224: Delete conditional validation tests
- Update remaining tests to use only simple dependencies

**File**: `/tests/core/test_dag_state.py`
- Remove lines 37-43: Update test data to remove conditional dependencies
- Simplify all test cases to use direct dependencies only

#### Step 10.2.2: Remove Loop Tests

**File**: `/tests/core/test_dag_executor.py`
- Remove all tests related to loop execution
- Remove tests for `_execute_loop` method
- Update integration tests to remove loop scenarios

### 10.3 Pipeline and Documentation Cleanup

#### Step 10.3.1: Remove Example Pipelines

**Delete Files**:
- `/src/pipelines/conditional_ticket_routing.yaml`
- `/src/pipelines/conditional_ticket_routing_README.md`
- Any other pipelines using `condition_if` or `loop_controller` plugins

#### Step 10.3.2: Update Documentation

**File**: `/docs/hierarchical-breakdown.md`
- Remove all references to `condition_if` and `loop_controller` plugins
- Remove sections explaining conditional dependencies
- Remove loop execution documentation

**File**: `/docs/pipeline-plugins-architecture.md`
- Remove flow control plugin examples
- Update to show only transform/source/sink plugins

### 10.4 Code Simplification Benefits

After this brutal refactor:

1. **Cleaner DAG Execution**: No special cases for loops or conditionals
2. **Simpler Dependency Model**: Only direct dependencies, no suffixes
3. **Reduced Complexity**: Remove ~500-1000 lines of legacy code
4. **Better Performance**: No regex parsing for dependencies
5. **Clearer Architecture**: Control flow is built-in, not plugin-based

### 10.5 Migration Checklist

Before executing the brutal refactor:

- [ ] Enhanced control flow system fully implemented
- [ ] All new tests passing
- [ ] No existing pipelines use legacy syntax
- [ ] Team aligned on removal strategy
- [ ] Backup created of current codebase

### 10.6 Execution Order

1. **Remove imports** of deleted plugins/classes
2. **Delete dataclasses** (LoopConfig, etc.)
3. **Simplify core logic** (DAG execution, validation)
4. **Update tests** to remove legacy scenarios
5. **Delete example files** using legacy syntax
6. **Update all documentation**
7. **Run full test suite** to ensure nothing breaks

### 10.7 Post-Removal Validation

After the brutal refactor:

1. Run all tests: `pytest -xvs`
2. Verify no imports of removed modules
3. Search for any remaining `.true`/`.false` references
4. Ensure all pipelines load correctly
5. Benchmark performance improvements

This complete removal will result in a much cleaner, more maintainable codebase focused entirely on the new enhanced control flow system.

## Conclusion

This implementation plan provides a comprehensive roadmap for enhancing Praxis's control flow system. The phased approach introduces powerful new features that significantly improve developer experience. The detailed steps and code examples make it possible for any developer to implement these enhancements successfully. The final brutal refactor phase ensures a clean, modern codebase without legacy baggage.