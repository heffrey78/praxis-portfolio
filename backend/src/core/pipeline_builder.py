"""
Pipeline builder API for constructing pipelines programmatically.

This module provides a fluent API for building pipelines with enhanced control flow,
avoiding legacy patterns and using modern conditional dependencies and loop configs.
"""

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import yaml

from src.core.pipeline_definition import ParamDefinition, PipelineDefinition
from src.core.step_config import ConditionalDependency, LoopConfig, StepConfig


@dataclass
class BranchContext:
    """Context for managing branches in the pipeline."""

    base_step: Optional[str] = None
    branch_steps: List[str] = field(default_factory=list)


class PipelineBuilder:
    """API for building pipelines programmatically with enhanced control flow."""

    def __init__(self, pipeline_id: Optional[str] = None):
        """Initialize the pipeline builder.

        Args:
            pipeline_id: Unique identifier for the pipeline. If not provided,
                        a UUID will be generated.
        """
        self.pipeline_id = pipeline_id or str(uuid.uuid4())
        self.name = self.pipeline_id
        self.description = ""
        self.params: List[ParamDefinition] = []
        self.steps: List[StepConfig] = []
        self._current_step: Optional[str] = None
        self._step_counter = 0
        self._branch_context: Optional[BranchContext] = None

    def with_name(self, name: str) -> "PipelineBuilder":
        """Set the pipeline name."""
        self.name = name
        return self

    def with_description(self, description: str) -> "PipelineBuilder":
        """Set the pipeline description."""
        self.description = description
        return self

    def with_param(
        self,
        name: str,
        param_type: str = "string",
        required: bool = True,
        description: str = "",
        default: Any = None,
    ) -> "PipelineBuilder":
        """Add a parameter to the pipeline.

        Args:
            name: Parameter name
            param_type: Type of the parameter (string, int, float, bool, list, dict)
            required: Whether the parameter is required
            description: Description of the parameter
            default: Default value if not required

        Returns:
            Self for method chaining
        """
        self.params.append(
            ParamDefinition(
                name=name,
                type=param_type,
                required=required,
                description=description,
                default=default,
            )
        )
        return self

    def step(
        self,
        plugin: str,
        name: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
        fail_on_error: bool = True,
        depends_on: Optional[
            List[Union[str, ConditionalDependency, Dict[str, Any]]]
        ] = None,
    ) -> "PipelineBuilder":
        """Add a step to the pipeline.

        Args:
            plugin: Name of the plugin to execute
            name: Name of the step (auto-generated if not provided)
            config: Configuration for the plugin
            fail_on_error: Whether to fail the pipeline if this step fails
            depends_on: Explicit dependencies (if not provided, depends on previous step)

        Returns:
            Self for method chaining
        """
        if name is None:
            self._step_counter += 1
            name = f"{plugin}_step_{self._step_counter}"

        # Determine dependencies
        if depends_on is None:
            if self._current_step:
                depends_on = [self._current_step]
            else:
                depends_on = []

        step = StepConfig(
            name=name,
            plugin=plugin,
            depends_on=depends_on,
            fail_on_error=fail_on_error,
            config=config or {},
        )

        self.steps.append(step)
        self._current_step = name

        # If we're in a branch context, track this step
        if self._branch_context:
            self._branch_context.branch_steps.append(name)

        return self

    def branch(
        self, *branches: Tuple[str, Callable[["PipelineBuilder"], None]]
    ) -> "PipelineBuilder":
        """Add conditional branching using enhanced control flow.

        This creates branches using ConditionalDependency with inline conditions,
        not the legacy condition_if plugin approach.

        Args:
            branches: Tuples of (condition_expression, branch_builder_function)
                     where condition_expression is evaluated using ConditionParser

        Returns:
            Self for method chaining
        """
        if not self._current_step:
            raise ValueError("Cannot add branch without a preceding step")

        base_step = self._current_step
        branch_end_steps: List[str] = []

        for condition_expr, branch_builder in branches:
            # Create a branch context
            self._branch_context = BranchContext(base_step=base_step)

            # Store current step before branch
            saved_current = self._current_step
            self._current_step = None  # Reset for branch

            # Build the branch
            branch_builder(self)

            # All steps in the branch should depend on base_step with condition
            for step_name in self._branch_context.branch_steps:
                # Find the step and update its dependency to be conditional
                for _i, step in enumerate(self.steps):
                    if step.name == step_name:
                        # First step in branch should depend on base with condition
                        if step_name == self._branch_context.branch_steps[0]:
                            step.depends_on = [
                                ConditionalDependency(
                                    step=base_step, when=condition_expr
                                )
                            ]
                        break

            # Track the last step of this branch
            if self._branch_context.branch_steps:
                branch_end_steps.append(self._branch_context.branch_steps[-1])

            # Clear branch context
            self._branch_context = None
            self._current_step = saved_current

        # The next step will depend on all branch end steps
        self._current_step = None  # Will be set by next step() call
        # Store branch ends for next step to depend on
        self._pending_dependencies = branch_end_steps

        return self

    def loop_while(
        self,
        condition: str,
        body: Callable[["PipelineBuilder"], None],
        max_iterations: int = 100,
    ) -> "PipelineBuilder":
        """Add a while loop using enhanced control flow.

        This creates a step with loop_config using the built-in loop execution,
        not the legacy loop_controller plugin.

        Args:
            condition: Condition expression to evaluate for continuing the loop
            body: Function to build the loop body steps
            max_iterations: Maximum number of iterations (safety limit)

        Returns:
            Self for method chaining
        """
        loop_name = f"while_loop_{self._step_counter + 1}"
        self._step_counter += 1

        # Create a sub-builder for the loop body
        body_builder = PipelineBuilder(f"{self.pipeline_id}_loop_body")
        body_builder._current_step = None  # Start fresh in loop body
        body(body_builder)

        # Create the loop step with loop_config
        loop_step = StepConfig(
            name=loop_name,
            plugin="pipeline_loop",  # Special marker plugin for loops
            depends_on=[self._current_step] if self._current_step else [],
            loop_config=LoopConfig(
                body=body_builder.steps,
                condition=condition,
                max_iterations=max_iterations,
            ),
        )

        self.steps.append(loop_step)
        self._current_step = loop_name
        return self

    def loop_for_each(
        self,
        collection: str,
        body: Callable[["PipelineBuilder"], None],
        item_name: str = "item",
        index_name: str = "index",
    ) -> "PipelineBuilder":
        """Add a for-each loop over a collection using enhanced control flow.

        Args:
            collection: Name of the collection variable in context to iterate over
            item_name: Variable name for the current item in the loop context
            index_name: Variable name for the current index in the loop context
            body: Function to build the loop body steps

        Returns:
            Self for method chaining
        """
        loop_name = f"foreach_loop_{self._step_counter + 1}"
        self._step_counter += 1

        # Create a sub-builder for the loop body
        body_builder = PipelineBuilder(f"{self.pipeline_id}_loop_body")
        body_builder._current_step = None  # Start fresh in loop body
        body(body_builder)

        # Create the loop step with loop_config
        loop_step = StepConfig(
            name=loop_name,
            plugin="pipeline_loop",  # Special marker plugin for loops
            depends_on=[self._current_step] if self._current_step else [],
            loop_config=LoopConfig(
                body=body_builder.steps,
                collection=collection,
                item_name=item_name,
                index_name=index_name,
            ),
        )

        self.steps.append(loop_step)
        self._current_step = loop_name
        return self

    def loop_count(
        self,
        count: int,
        body: Callable[["PipelineBuilder"], None],
        index_name: str = "index",
    ) -> "PipelineBuilder":
        """Add a count-based loop using enhanced control flow.

        Args:
            count: Number of iterations
            index_name: Variable name for the current index in the loop context
            body: Function to build the loop body steps

        Returns:
            Self for method chaining
        """
        loop_name = f"count_loop_{self._step_counter + 1}"
        self._step_counter += 1

        # Create a sub-builder for the loop body
        body_builder = PipelineBuilder(f"{self.pipeline_id}_loop_body")
        body_builder._current_step = None  # Start fresh in loop body
        body(body_builder)

        # Create the loop step with loop_config
        loop_step = StepConfig(
            name=loop_name,
            plugin="pipeline_loop",  # Special marker plugin for loops
            depends_on=[self._current_step] if self._current_step else [],
            loop_config=LoopConfig(
                body=body_builder.steps, count=count, index_name=index_name
            ),
        )

        self.steps.append(loop_step)
        self._current_step = loop_name
        return self

    def parallel(
        self, *parallel_steps: Callable[["PipelineBuilder"], None]
    ) -> "PipelineBuilder":
        """Add steps that run in parallel.

        Args:
            parallel_steps: Functions that add steps to run in parallel

        Returns:
            Self for method chaining
        """
        base_dependencies: List[Union[str, ConditionalDependency, Dict[str, Any]]] = (
            [self._current_step] if self._current_step else []
        )
        parallel_step_names: List[str] = []

        for step_builder in parallel_steps:
            # Save current state
            saved_current = self._current_step
            saved_counter = self._step_counter

            # Reset for parallel branch
            self._current_step = None

            # Build the parallel steps
            steps_before = len(self.steps)
            step_builder(self)
            steps_after = len(self.steps)

            # Update dependencies for new steps
            for i in range(steps_before, steps_after):
                step = self.steps[i]
                if i == steps_before:  # First step in parallel branch
                    step.depends_on = base_dependencies
                parallel_step_names.append(step.name)

            # Restore state
            self._current_step = saved_current
            self._step_counter = max(self._step_counter, saved_counter)

        # Next step will depend on all parallel steps
        self._current_step = None
        self._pending_dependencies = parallel_step_names
        return self

    def build(self) -> PipelineDefinition:
        """Build the pipeline definition."""
        return PipelineDefinition(
            id=self.pipeline_id,
            name=self.name,
            description=self.description,
            params=self.params,
            steps=self.steps,
        )

    def to_yaml(self, output_path: Optional[Path] = None) -> str:
        """Export the pipeline as YAML using enhanced control flow syntax.

        Args:
            output_path: Optional path to write the YAML file

        Returns:
            The YAML string representation
        """
        pipeline_dict: Dict[str, Any] = {
            "id": self.pipeline_id,
            "name": self.name,
            "description": self.description,
            "params": [
                {
                    "name": p.name,
                    "type": p.type,
                    "required": p.required,
                    "description": p.description,
                    "default": p.default,
                }
                for p in self.params
                if p.default is not None
                or p.required  # Omit optional params with no default
            ],
            "steps": [],
        }

        # Convert steps to YAML-compatible format
        for step in self.steps:
            step_dict: Dict[str, Any] = {
                "name": step.name,
                "plugin": step.plugin,
            }

            # Handle dependencies with enhanced control flow syntax
            if step.depends_on:
                deps_list: List[Union[str, Dict[str, str]]] = []
                for dep in step.depends_on:
                    if isinstance(dep, ConditionalDependency):
                        if dep.when:
                            deps_list.append({"step": dep.step, "when": dep.when})
                        else:
                            deps_list.append(dep.step)
                    else:
                        deps_list.append(dep)
                step_dict["depends_on"] = deps_list

            if step.fail_on_error is False:
                step_dict["fail_on_error"] = False

            if step.config:
                step_dict["config"] = step.config

            # Handle loop configuration
            if step.loop_config:
                loop_dict: Dict[str, Any] = {}
                loop_config = step.loop_config

                # Handle dict-based loop configs
                if isinstance(loop_config, dict):
                    loop_dict.update(loop_config)
                else:
                    # Handle LoopConfig object
                    if loop_config.condition:
                        loop_dict["condition"] = loop_config.condition
                    if loop_config.collection:
                        loop_dict["collection"] = loop_config.collection
                    if loop_config.item_name and loop_config.item_name != "item":
                        loop_dict["item_name"] = loop_config.item_name
                    if loop_config.index_name and loop_config.index_name != "index":
                        loop_dict["index_name"] = loop_config.index_name
                    if loop_config.count is not None:
                        loop_dict["count"] = loop_config.count
                    if loop_config.max_iterations != 100:
                        loop_dict["max_iterations"] = loop_config.max_iterations

                    # Convert body steps
                    if loop_config.body:
                        loop_dict["body"] = []
                        for body_step in loop_config.body:
                            body_step_dict: Dict[str, Any] = {
                                "name": body_step.name,
                                "plugin": body_step.plugin,
                            }
                            if body_step.depends_on:
                                body_step_dict["depends_on"] = body_step.depends_on
                            if body_step.config:
                                body_step_dict["config"] = body_step.config
                            loop_dict["body"].append(body_step_dict)

                step_dict["loop_config"] = loop_dict

            pipeline_dict["steps"].append(step_dict)

        yaml_content = yaml.dump(
            pipeline_dict, sort_keys=False, default_flow_style=False
        )

        if output_path:
            output_path.write_text(yaml_content)

        return yaml_content
