"""Connection resolution for pipeline steps.

This module handles the resolution of connections between steps in a pipeline,
determining how outputs from one step connect to inputs of subsequent steps.
"""

import logging
import re
from copy import deepcopy
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set, Tuple, Union

from pydantic.fields import FieldInfo

from src.core.artifact_manager import ArtifactManager
from src.core.context import PipelineContext
from src.core.step_config import (
    ConditionalDependency,
    ConnectionInput,
    LoopConfig,
    StepConfig,
    StepConnections,
)

if TYPE_CHECKING:
    from src.core.pipeline_definition import PipelineDefinition
    from src.core.step_registry import StepRegistry

# Regular expression to parse ${step.field} references
CONNECTION_REF_REGEX = re.compile(r"\${([a-zA-Z0-9_-]+)\.([a-zA-Z0-9_-]+)}")

logger = logging.getLogger(__name__)


class ConnectionResolver:
    """Resolves connections between pipeline steps.

    This class analyzes the input and output models of pipeline steps,
    determines compatibility, and creates a connection map that defines
    how data flows between steps.
    """

    def __init__(self, step_registry: "StepRegistry") -> None:
        """Initialize the connection resolver.

        Args:
            step_registry: Registry to lookup plugin classes
        """
        self.step_registry = step_registry

    def resolve_connections(
        self, pipeline_definition: "PipelineDefinition"
    ) -> Dict[Tuple[str, str], Tuple[str, str]]:
        """Analyze steps and create a validated connection map.

        Args:
            pipeline_definition: The pipeline definition object

        Returns:
            A dictionary mapping (target_step, target_field) -> (source_step, source_field)

        Raises:
            ValueError: If connections cannot be resolved
        """
        connection_map: Dict[Tuple[str, str], Tuple[str, str]] = {}

        # Process each step in the pipeline
        for step in pipeline_definition.steps:
            if not step.depends_on:
                continue  # Skip steps with no dependencies

            # Get plugin class and input model
            self.step_registry.get_plugin_class(step.plugin)
            input_model = self.step_registry.get_input_model(step.plugin)
            if not input_model:
                logger.debug(
                    f"Step '{step.name}' plugin '{step.plugin}' has no resolved input model according to registry"
                )
                continue

            # Get model fields
            model_fields: Dict[str, FieldInfo] = {}
            try:
                if hasattr(input_model, "model_fields"):
                    # Pydantic v2
                    model_fields = getattr(input_model, "model_fields", {})
                elif hasattr(input_model, "__fields__"):
                    # Pydantic v1
                    model_fields = getattr(input_model, "__fields__", {})
                else:
                    logger.warning(
                        f"Could not extract fields from input model for step '{step.name}'"
                    )
                    continue
            except Exception as e:
                logger.warning(
                    f"Error accessing model fields for step '{step.name}': {e}"
                )
                continue

            # Get required fields from input model
            required_fields: Dict[str, FieldInfo] = {}
            for name, field in model_fields.items():
                # Check if field is required (Pydantic v2)
                is_required: bool = (
                    field.is_required()
                    if hasattr(field, "is_required") and callable(field.is_required)
                    else False
                )

                if is_required:
                    required_fields[name] = field

            # --- Add Debug Logging ---
            logger.debug(
                f"Step '{step.name}' (Plugin: '{step.plugin}'): Identified required fields for connection resolution: {list(required_fields.keys())}"
            )
            # --- End Debug Logging ---

            # Process explicit connections first
            explicit_connections: Dict[str, Union[ConnectionInput, str]] = {}
            if hasattr(step, "connections") and step.connections is not None:
                inputs_dict = getattr(step.connections, "inputs", {})
                if isinstance(inputs_dict, dict):
                    explicit_connections = inputs_dict

            # Check if the input model supports extra fields
            model_config = getattr(input_model, "model_config", None)
            supports_extra = False
            if model_config:
                if hasattr(model_config, "extra"):
                    # Pydantic v2
                    supports_extra = model_config.extra == "allow"
                elif isinstance(model_config, dict):
                    # ConfigDict
                    supports_extra = model_config.get("extra") == "allow"

            # If model supports extra fields, process ALL explicit connections
            # even if they're not in the required fields
            if supports_extra and explicit_connections:
                logger.debug(
                    f"Step '{step.name}' supports extra fields. Processing all explicit connections: {list(explicit_connections.keys())}"
                )
                for conn_field_name, _conn_value in explicit_connections.items():
                    if conn_field_name not in required_fields:
                        # Create a dummy field info for the connection
                        dummy_field = FieldInfo(default=None)
                        self._resolve_field_connection(
                            connection_map,
                            step,
                            conn_field_name,
                            dummy_field,
                            explicit_connections,
                            pipeline_definition,
                        )

            # Resolve connections for each required field
            for field_name, field in required_fields.items():
                self._resolve_field_connection(
                    connection_map,
                    step,
                    field_name,
                    field,
                    explicit_connections,
                    pipeline_definition,
                )

        return connection_map

    def _resolve_field_connection(
        self,
        connection_map: Dict[Tuple[str, str], Tuple[str, str]],
        step: StepConfig,
        field_name: str,
        field: FieldInfo,
        explicit_connections: Dict[str, Union[ConnectionInput, str]],
        pipeline_def: "PipelineDefinition",
    ) -> None:
        """Resolve connection for a single field.

        Args:
            connection_map: The connection map to update
            step: The step being processed
            field_name: The name of the input field
            field: The field definition
            explicit_connections: Dictionary of explicit connections
            pipeline_def: The pipeline definition

        Raises:
            ValueError: If the connection cannot be resolved
        """
        # 1. Check for explicit connection
        if field_name in explicit_connections:
            connection_value: Union[ConnectionInput, str] = explicit_connections[
                field_name
            ]
            try:
                source_step = None
                source_field = None

                if isinstance(connection_value, ConnectionInput):
                    # If already parsed by StepConnections
                    source_step = connection_value.source_step
                    source_field = connection_value.source_field
                    logger.debug(
                        f"Using pre-parsed explicit connection for {step.name}.{field_name}"
                    )
                else:
                    # connection_value must be a string - parse the string connection reference
                    logger.debug(
                        f"Parsing string explicit connection for {step.name}.{field_name}"
                    )
                    source_step, source_field = self._parse_connection_ref(
                        connection_value
                    )

                # Ensure we got step and field
                if not source_step or not source_field:
                    raise ValueError(
                        "Could not determine source step and field from connection value"
                    )

                # Validate the connection
                self._validate_connection(
                    step, field_name, field, source_step, source_field, pipeline_def
                )

                # Store the validated connection
                connection_map[(step.name, field_name)] = (source_step, source_field)
                logger.debug(
                    f"Explicit connection: {step.name}.{field_name} <- {source_step}.{source_field}"
                )
                return
            except ValueError as e:
                raise ValueError(
                    f"Invalid connection for {step.name}.{field_name}: {e}"
                ) from e

        # 2. Try to find implicit connection
        compatible_outputs = self._find_compatible_outputs(
            step, field_name, field, pipeline_def
        )

        if len(compatible_outputs) == 1:
            # Unambiguous case - use the only compatible output
            source_step, source_field = compatible_outputs[0]
            connection_map[(step.name, field_name)] = (source_step, source_field)
            logger.debug(
                f"Implicit connection (unambiguous): {step.name}.{field_name} <- {source_step}.{source_field}"
            )
            return

        if len(compatible_outputs) > 1:
            # Try to resolve by name matching
            name_matches = [
                (s, f) for s, f in compatible_outputs if f.lower() == field_name.lower()
            ]

            if len(name_matches) == 1:
                source_step, source_field = name_matches[0]
                connection_map[(step.name, field_name)] = (source_step, source_field)
                logger.debug(
                    f"Implicit connection (name match): {step.name}.{field_name} <- {source_step}.{source_field}"
                )
                return

            # Still ambiguous - raise error with suggestion
            options = ", ".join([f"{s}.{f}" for s, f in compatible_outputs])
            raise ValueError(
                f"Ambiguous connection for {step.name}.{field_name}. "
                f"Multiple compatible outputs found: {options}. "
                f"Please specify an explicit connection using:\n"
                f"  connections:\n"
                f"    inputs:\n"
                f"      {field_name}: ${{<step_name>.<field_name>}}"
            )

        # No compatible outputs found - this is an error
        raise ValueError(
            f"No compatible outputs found for {step.name}.{field_name} "
            f"from dependency steps {step.depends_on}. "
            f"Please ensure dependency steps produce compatible outputs."
        )

    def _parse_connection_ref(self, ref_str: str) -> Tuple[str, str]:
        """Parse a ${step.field} reference.

        Args:
            ref_str: The reference string

        Returns:
            Tuple of (step_name, field_name)

        Raises:
            ValueError: If the reference format is invalid
        """
        match = CONNECTION_REF_REGEX.match(ref_str)
        if not match:
            raise ValueError(
                f"Invalid connection reference format: {ref_str}. Expected format: ${{step_name.field_name}}"
            )

        step_name, field_name = match.groups()
        return (step_name, field_name)

    def _validate_connection(
        self,
        target_step: StepConfig,
        target_field: str,
        target_field_def: Any,
        source_step_name: str,
        source_field: str,
        pipeline_def: "PipelineDefinition",
    ) -> None:
        """Validate that a connection is valid.

        Args:
            target_step: The step with the input
            target_field: The input field name
            target_field_def: The input field definition
            source_step_name: The source step name (or '__CONTEXT_KEY__')
            source_field: The source field name (context key or output field)
            pipeline_def: The pipeline definition

        Raises:
            ValueError: If the connection is invalid
        """
        # If source_step_name is __CONTEXT_KEY__, it's a direct context lookup.
        # Validation is minimal here; we assume the key will exist at runtime.
        if source_step_name == "__CONTEXT_KEY__":
            logger.debug(
                f"Validating explicit connection from context: context['{source_field}'] -> {target_step.name}.{target_field}"
            )
            # No further validation needed for context keys at this stage.
            # We could potentially check if target_step is inside a loop and source_field
            # matches loop_config.item_name or index_name, but that adds complexity here.
            return

        # Check source step exists
        source_step = next(
            (s for s in pipeline_def.steps if s.name == source_step_name), None
        )
        if not source_step:
            raise ValueError(f"Source step '{source_step_name}' not found")

        # Check dependency relationship
        # --- Relaxed Check for Explicit Connections ---
        # Original check: Ensure source_step_name is in target_step.depends_on (directly or conditionally)
        # Relaxed check: Ensure source_step precedes target_step in the pipeline definition
        # This allows explicit connections to bypass the strict DAG dependency for data flow,
        # which might be needed for bridging older patterns or complex scenarios.
        # Implicit connections still rely on direct dependencies via _find_compatible_outputs.
        source_step_index = -1
        target_step_index = -1
        for i, s in enumerate(pipeline_def.steps):
            if s.name == source_step_name:
                source_step_index = i
            if s.name == target_step.name:
                target_step_index = i

        if not (
            source_step_index != -1
            and target_step_index != -1
            and source_step_index < target_step_index
        ):
            # We still need the source step to exist and come *before* the target step
            raise ValueError(
                f"Invalid explicit connection: Source step '{source_step_name}' does not precede target step '{target_step.name}' in the pipeline definition."
            )
        # logger.debug(f"Relaxed dependency check passed for explicit connection: {source_step_name} -> {target_step.name}")
        # --- End Relaxed Check ---

        # --- Added Loop Handling ---
        is_loop_step = (
            hasattr(source_step, "loop_config") and source_step.loop_config is not None
        )
        if is_loop_step:
            loop_config = source_step.loop_config
            assert loop_config is not None  # Already checked in is_loop_step condition
            if (
                isinstance(loop_config, LoopConfig)
                and loop_config.result_name == source_field
            ):
                # The source field matches the loop's result name.
                # Type checking is difficult here pre-execution. Assume compatibility for now.
                logger.debug(
                    f"Validated connection from loop step '{source_step_name}' result '{source_field}' to '{target_step.name}.{target_field}'"
                )
                return  # Valid loop connection
            if isinstance(loop_config, LoopConfig):
                raise ValueError(
                    f"Connection source field '{source_field}' does not match result_name ('{loop_config.result_name}') "
                    f"for loop step '{source_step_name}'."
                )
            raise ValueError(
                f"Connection source field '{source_field}' does not match result_name "
                f"for loop step '{source_step_name}'."
            )
        # --- End Loop Handling ---

        # Check source plugin has the output field via registry model (only for non-loop steps)
        # Special handling for pipeline plugins
        if source_step.plugin.startswith("pipeline_"):
            # Pipeline plugins don't have traditional output models, but they provide
            # field mappings during execution. Allow these connections.
            logger.debug(
                f"Allowing connection from pipeline plugin '{source_step.plugin}' to '{target_step.name}.{target_field}' - field validation deferred to runtime"
            )
            return

        output_model = self.step_registry.get_output_model(source_step.plugin)
        if not output_model:
            raise ValueError(
                f"Source plugin '{source_step.plugin}' has no resolved output model"
            )

        # Check field exists in output model
        try:
            if hasattr(output_model, "model_fields"):
                # Pydantic v2
                source_fields = getattr(output_model, "model_fields", {})
            elif hasattr(output_model, "__fields__"):
                # Pydantic v1
                source_fields = getattr(output_model, "__fields__", {})
            else:
                raise ValueError("Could not extract fields from output model")

            if source_field not in source_fields:
                raise ValueError(
                    f"Output field '{source_field}' not found in plugin '{source_step.plugin}'. "
                    f"Available fields: {', '.join(source_fields.keys())}"
                )

            # --- TODO: Type checking could be added here in the future ---
            # source_field_def = source_fields[source_field]
            # if not self._are_fields_compatible(target_field_def, target_field, source_field_def, source_field, ...):
            #    raise ValueError("Type mismatch...")

        except Exception as e:
            raise ValueError(f"Error validating connection: {e}") from e

    def _find_compatible_outputs(
        self,
        step: StepConfig,
        field_name: str,
        field_def: FieldInfo,
        pipeline_def: "PipelineDefinition",
    ) -> List[Tuple[str, str]]:
        """Find compatible outputs from dependency steps.

        Args:
            step: The step being processed
            field_name: The input field name
            field_def: The input field definition
            pipeline_def: The pipeline definition

        Returns:
            List of tuples (step_name, field_name) for compatible outputs
        """
        compatible_outputs: List[Tuple[str, str]] = []

        # Get field metadata for compatibility check
        self._get_field_type(field_def)
        compatible_types = self._get_compatible_types(field_def, field_name)

        # Check each dependency step
        for dep in step.depends_on:
            # Handle both string and ConditionalDependency types
            if isinstance(dep, str):
                dep_name = dep
            elif isinstance(dep, ConditionalDependency):
                # ConditionalDependency object
                dep_name = dep.step
            else:
                # Dict type - try to extract step field
                if "step" in dep:
                    dep_name = str(dep["step"])
                else:
                    dep_name = str(dep)

            # Find the dependency step definition
            dep_step = next((s for s in pipeline_def.steps if s.name == dep_name), None)
            if not dep_step:
                logger.warning(
                    f"Dependency step '{dep_name}' not found in pipeline definition while checking outputs for '{step.name}'."
                )
                continue

            # --- Added Loop Handling ---
            is_loop_step = (
                hasattr(dep_step, "loop_config") and dep_step.loop_config is not None
            )
            if is_loop_step:
                loop_config = dep_step.loop_config
                assert (
                    loop_config is not None
                )  # Already checked in is_loop_step condition
                if (
                    isinstance(loop_config, LoopConfig)
                    and loop_config.result_name
                    and loop_config.result_name == field_name
                ):
                    # Check if the loop's result_name is compatible with the target field
                    # Compatibility check here is basic: primarily name matching or semantic types if available.
                    # Exact type checking is hard pre-execution.
                    logger.debug(
                        f"Found compatible loop output by name: {dep_name}.{loop_config.result_name} -> {step.name}.{field_name}"
                    )
                    compatible_outputs.append((dep_name, loop_config.result_name))
                    continue  # Found compatible loop output, move to next dependency

                # Option 2: Check semantic type compatibility (if types are defined)
                # This requires more advanced type inference or declaration for loop results
                # For now, rely on direct name match or explicit connection.
                # if self._are_loop_result_compatible(field_def, field_name, loop_config, compatible_types):
                #    compatible_outputs.append((dep_name, loop_config.result_name))
                #    continue
                # If loop handling didn't find a match, continue to next dependency
                continue
            # --- End Loop Handling ---

            # --- Standard Plugin Output Handling (for non-loop steps) ---
            # Special handling for pipeline plugins
            if dep_step.plugin.startswith("pipeline_"):
                # Pipeline plugins provide common field mappings at runtime
                # Check for common field name compatibility
                pipeline_compatible_fields = (
                    self._get_pipeline_plugin_compatible_fields(
                        field_name, compatible_types
                    )
                )
                if pipeline_compatible_fields:
                    for compatible_field in pipeline_compatible_fields:
                        compatible_outputs.append((dep_name, compatible_field))
                        logger.debug(
                            f"Found pipeline plugin compatible output: {dep_name}.{compatible_field} -> {step.name}.{field_name}"
                        )
                continue

            output_model = self.step_registry.get_output_model(dep_step.plugin)
            if not output_model:
                logger.debug(
                    f"Dependency step '{dep_name}' plugin '{dep_step.plugin}' has no resolved output model."
                )
                continue

            # Check each output field
            try:
                if hasattr(output_model, "model_fields"):
                    # Pydantic v2
                    output_fields = getattr(output_model, "model_fields", {})
                elif hasattr(output_model, "__fields__"):
                    # Pydantic v1
                    output_fields = getattr(output_model, "__fields__", {})
                else:
                    continue

                for output_field_name, output_field_def in output_fields.items():
                    # Check if types are compatible
                    if self._are_fields_compatible(
                        field_def,
                        field_name,
                        output_field_def,
                        output_field_name,
                        compatible_types,
                    ):
                        compatible_outputs.append((dep_name, output_field_name))

            except Exception as e:
                logger.warning(
                    f"Error checking output fields for step '{dep_name}': {e}"
                )

        return compatible_outputs

    def _get_field_type(self, field_def: FieldInfo) -> str:
        """Get the type name of a field.

        Args:
            field_def: The field definition

        Returns:
            String representation of field type
        """
        try:
            # Pydantic v2 uses annotation
            if hasattr(field_def, "annotation"):
                return str(field_def.annotation)
            return "unknown"
        except Exception:
            return "unknown"

    def _get_compatible_types(self, field_def: FieldInfo, field_name: str) -> Set[str]:
        """Get compatible types for a field.

        Args:
            field_def: The field definition
            field_name: The field name

        Returns:
            Set of compatible type names
        """
        compatible_types = {field_name}

        # Try to get semantic type or compatible_with from field metadata
        try:
            # Get schema extra / json schema extra
            schema_extra = None

            # In Pydantic v2, json_schema_extra contains the extra metadata
            if hasattr(field_def, "json_schema_extra") and field_def.json_schema_extra:
                schema_extra = field_def.json_schema_extra

            # Look for compatible_with in schema extra
            if schema_extra and isinstance(schema_extra, dict):
                if "compatible_with" in schema_extra:
                    compat_value: Any = schema_extra["compatible_with"]
                    if isinstance(compat_value, list):
                        # Ensure all items are strings
                        str_values: List[str] = [
                            str(v) for v in compat_value if v is not None
                        ]
                        compatible_types.update(str_values)
                    elif isinstance(compat_value, str):
                        compatible_types.add(compat_value)

                # Look for semantic_type in schema extra
                if "semantic_type" in schema_extra:
                    sem_type = schema_extra["semantic_type"]
                    if isinstance(sem_type, str):
                        compatible_types.add(sem_type)

        except Exception as e:
            logger.debug(
                f"Error getting compatible types for field '{field_name}': {e}"
            )

        return compatible_types

    def _are_fields_compatible(
        self,
        input_field_def: FieldInfo,
        input_field_name: str,
        output_field_def: FieldInfo,
        output_field_name: str,
        input_compatible_types: Set[str],
    ) -> bool:
        """Check if input and output fields are compatible.

        Args:
            input_field_def: The input field definition
            input_field_name: The input field name
            output_field_def: The output field definition
            output_field_name: The output field name
            input_compatible_types: Set of types compatible with the input

        Returns:
            True if fields are compatible, False otherwise
        """
        # Direct name match is compatible
        if input_field_name == output_field_name:
            return True

        # Check field type compatibility
        input_type = self._get_field_type(input_field_def)
        output_type = self._get_field_type(output_field_def)

        # If types match exactly, they're compatible
        if input_type == output_type:
            return True

        # Check semantic type compatibility
        output_compatible_types = self._get_compatible_types(
            output_field_def, output_field_name
        )

        # Check if any output compatible type matches any input compatible type
        return bool(input_compatible_types.intersection(output_compatible_types))

    def _get_pipeline_plugin_compatible_fields(
        self, target_field_name: str, target_compatible_types: Set[str]
    ) -> List[str]:
        """Get compatible field names that pipeline plugins can provide.

        Pipeline plugins apply field mappings at runtime, so we need to predict
        what fields they can provide based on common mappings.

        Args:
            target_field_name: The field name the target plugin needs
            target_compatible_types: Set of types compatible with the target field

        Returns:
            List of field names that pipeline plugins can provide for this target
        """
        compatible_fields: List[str] = []

        # Define the same field mappings used in PipelinePlugin._apply_field_mappings
        # These map from common pipeline outputs to target field types
        reverse_field_mappings = {
            "text": ["transcript", "summary", "content"],
            "content": ["text", "transcript", "summary"],
            "transcript": ["text"],
        }

        # Check direct field name match
        compatible_fields.append(target_field_name)

        # Check reverse mappings - what fields can provide this target field
        if target_field_name in reverse_field_mappings:
            compatible_fields.extend(reverse_field_mappings[target_field_name])

        # Also check compatible types
        for compatible_type in target_compatible_types:
            if compatible_type in reverse_field_mappings:
                compatible_fields.extend(reverse_field_mappings[compatible_type])

        # Remove duplicates and return
        unique_fields: Set[str] = set(compatible_fields)
        return list(unique_fields)


class EnhancedContext(PipelineContext):
    """Enhanced context for pipeline execution with automatic connection resolution.

    This class extends PipelineContext to support automatic passing of data between
    steps based on resolved connections.
    """

    def __init__(
        self,
        task_id: str,
        connection_map: Dict[str, Dict[str, Tuple[str, str]]],
        artifact_manager: ArtifactManager,
        step_registry: Optional[
            "StepRegistry"
        ] = None,  # Added to access plugin information
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Initialize the enhanced context.

        Args:
            task_id: The ID of the task this context belongs to
            connection_map: Map of step_name -> input_field -> (source_step, source_field)
            artifact_manager: The artifact manager instance.
            step_registry: Optional step registry to access plugin information
            *args, **kwargs: Additional arguments passed to PipelineContext
        """
        # Pass arguments positionally to super().__init__(task_id, artifact_manager)
        super().__init__(task_id, artifact_manager)
        self.connection_map = connection_map
        self.step_registry = step_registry
        self.outputs: Dict[str, Dict[str, Any]] = {}  # Store step outputs
        # Track which step outputs have been accessed to catch any missed connections
        self.accessed_outputs: Dict[str, Set[str]] = {}

    def _is_pipeline_plugin_step(self, step_name: str) -> bool:
        """Check if a step uses a pipeline plugin.

        Args:
            step_name: Name of the step to check

        Returns:
            True if the step uses a pipeline plugin, False otherwise
        """
        # Check if the step output data has the characteristic structure of a pipeline plugin
        # Pipeline plugins typically have a single key with the pattern "{plugin_name}_result"
        # and contain extracted individual fields

        # Handle both PipelineContext (_data) and dict-like contexts
        if hasattr(self, "_data"):
            if step_name not in self._data:
                return False
            step_output = self._data[step_name]
        else:
            # For contexts without _data, use dict-like access
            if step_name not in self:
                return False
            step_output = self[step_name]
        if not isinstance(step_output, dict):
            return False

        # Look for pipeline plugin characteristic patterns:
        # 1. Has a key ending with "_result"
        # 2. The result contains multiple sub-fields that are typical pipeline outputs
        result_keys: List[str] = [
            str(k) for k in step_output if str(k).endswith("_result")
        ]
        if result_keys:
            # Check if this looks like a pipeline plugin by examining the result structure
            result_data: Any = step_output[result_keys[0]]
            if isinstance(result_data, dict):
                # Check for common pipeline output fields
                common_pipeline_fields = {
                    "transcript",
                    "text",
                    "content",
                    "download",
                    "segments",
                    "metadata",
                }
                if any(field in result_data for field in common_pipeline_fields):
                    return True

        return False

    def get_step_input(self, step_name: str) -> Dict[str, Any]:
        """Get input for a step, including resolved connections.

        This method overrides the parent method to inject values from connected steps.

        Args:
            step_name: Name of the step

        Returns:
            Dictionary of input values for the step
        """
        # DIAGNOSTIC LOGGING START for EnhancedContext.get_step_input instance
        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.get_step_input for {step_name}): ENTERING, self id = {id(self)}"
        )
        # DIAGNOSTIC LOGGING END

        base_data = self.get(step_name)
        step_input: Dict[str, Any]
        if isinstance(base_data, dict):
            step_input = base_data.copy()
        else:
            step_input = {}

        # DIAGNOSTIC LOGGING START for EnhancedContext.get_step_input
        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.get_step_input for {step_name}): self.connection_map.get(step_name) = {self.connection_map.get(step_name)}"
        )
        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.get_step_input for {step_name}): initial step_input = {step_input}"
        )
        # Handle both PipelineContext (_data) and dict-like contexts
        if hasattr(self, "_data"):
            data_keys = list(self._data.keys())
        else:
            # For ExecutionContext or other dict-like contexts
            # EnhancedContext inherits from PipelineContext which has __getitem__
            # but not keys() method, so we use _data instead
            data_keys = []

        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.get_step_input for {step_name}): data keys = {data_keys}"
        )
        # DIAGNOSTIC LOGGING END

        if step_name in self.connection_map:
            for input_field, (
                source_step_name,
                source_field_name,
            ) in self.connection_map[step_name].items():
                logger.debug(
                    f"DIAGNOSTIC (EnhancedContext.get_step_input loop for {step_name}): processing input_field='{input_field}', source_step='{source_step_name}', source_field='{source_field_name}'"
                )
                if source_step_name == "__CONTEXT_KEY__":
                    if source_field_name in self._data:
                        value_from_context = self._data[source_field_name]
                        step_input[input_field] = value_from_context
                        logger.debug(
                            f"DIAGNOSTIC (EnhancedContext.get_step_input loop for {step_name}): CONTEXT_KEY branch: set step_input['{input_field}'] = {value_from_context}"
                        )
                    else:
                        logger.warning(
                            f"Context key '{source_field_name}' not found for direct connection to {step_name}.{input_field}. Input will be missing."
                        )
                else:
                    # Revised logic: Look for source_step_name directly in self._data
                    if source_step_name in self._data:
                        source_step_output_data = self._data[source_step_name]

                        # Track that this step's output was attempted to be accessed (for connection validation)
                        # This tracking can be simplified as we are now directly looking at context data
                        if source_step_name not in self.accessed_outputs:
                            self.accessed_outputs[source_step_name] = set()
                        # We can't know for sure which fields of source_step_output_data are actual "output fields"
                        # vs other data. For now, just mark the source_field_name we are trying to access.
                        self.accessed_outputs[source_step_name].add(source_field_name)

                        if isinstance(source_step_output_data, dict):
                            if source_field_name in source_step_output_data:
                                step_input[input_field] = source_step_output_data[
                                    source_field_name
                                ]
                                logger.debug(
                                    f"DIAGNOSTIC (EnhancedContext.get_step_input loop for {step_name}): step-to-step branch (dict): set step_input['{input_field}'] from {source_step_name}['{source_field_name}']"
                                )
                            else:
                                # Check if source step is a pipeline plugin before generating warning
                                if self._is_pipeline_plugin_step(source_step_name):
                                    logger.debug(
                                        f"Source step '{source_step_name}' is a pipeline plugin. "
                                        f"Field '{source_field_name}' will be resolved through type compatibility system. "
                                        f"Connection to {step_name}.{input_field} deferred to plugin input resolver."
                                    )
                                else:
                                    logger.warning(
                                        f"Source field '{source_field_name}' not found in output dict of step '{source_step_name}'. "
                                        f"Available keys in '{source_step_name}' output: {[str(k) for k in source_step_output_data]}. "
                                        f"Connection to {step_name}.{input_field} will be missing."
                                    )
                        # If the output of the source step is not a dict, but the connection expects a specific field,
                        # this is usually an issue unless the source_field_name implies a direct use of the scalar value.
                        # A common convention could be connecting to `source_step_name.value` or `source_step_name.output`
                        # or if source_field_name matches source_step_name (implying direct use of scalar output)
                        elif (
                            source_field_name == source_step_name
                            or source_field_name == "output"
                            or source_field_name == "value"
                        ):
                            step_input[input_field] = source_step_output_data
                            logger.debug(
                                f"DIAGNOSTIC (EnhancedContext.get_step_input loop for {step_name}): step-to-step branch (scalar): set step_input['{input_field}'] directly from {source_step_name}'s scalar output (connected as {source_field_name})."
                            )
                        else:
                            logger.warning(
                                f"Output of step '{source_step_name}' is not a dictionary (type: {type(source_step_output_data)}), "
                                f"and connected field '{source_field_name}' is not a standard direct access keyword (e.g., 'value', 'output', or step name). "
                                f"Connection to {step_name}.{input_field} will be missing. Output: {str(source_step_output_data)[:100]}"
                            )
                    else:
                        logger.warning(
                            f"Source step '{source_step_name}' has no output data in context (_data). "
                            f"Connection to {step_name}.{input_field} will be missing."
                        )

        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.get_step_input for {step_name}): final step_input content = {step_input}"
        )
        final_val_to_return: Dict[str, Any] = (
            step_input.copy()
        )  # Explicitly copy before logging and returning
        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.get_step_input for {step_name}): final_val_to_return before return = {final_val_to_return}"
        )
        # DIAGNOSTIC LOGGING END

        return final_val_to_return  # Return the copy

    def get_step_output(self, step_name: str) -> Optional[Dict[str, Any]]:
        """DEPRECATED: Step outputs are now directly in context._data[step_name].
        This method might not reflect the true output structure anymore.

        Args:
            step_name: Name of the step

        Returns:
            Dictionary of output values from the step or None if not available
        """
        logger.warning(
            "EnhancedContext.get_step_output is DEPRECATED. Access context._data[step_name] directly."
        )
        # Retrieve step outputs from the outputs dictionary
        if not self.outputs or step_name not in self.outputs:
            return None

        return self.outputs.get(step_name)

    def set_step_output(self, step_name: str, output: Dict[str, Any]) -> None:
        """DEPRECATED: Step outputs are now set via PluginOutputHandler into context._data.
        This method should no longer be used by DAGExecutor.

        Args:
            step_name: Name of the step
            output: Dictionary of output values
        """
        logger.warning(
            "EnhancedContext.set_step_output is DEPRECATED. Outputs are managed in context._data by PluginOutputHandler."
        )
        self.outputs[step_name] = output

    def validate_all_connections_used(self) -> List[str]:
        """Validate that all connections defined in the pipeline were used.

        Returns:
            List of warnings about unused connections
        """
        warnings: List[str] = []

        # Check each step's outputs that were referenced in connections
        for step_name, field_set in self.accessed_outputs.items():
            step_output = self.get_step_output(step_name)
            if step_output is None:
                continue

            # Check which fields in the output weren't accessed
            output_fields = set(step_output.keys())
            unused_fields = output_fields - field_set

            if unused_fields:
                warnings.append(
                    f"Step {step_name} has unused output fields that weren't connected: "
                    f"{', '.join(unused_fields)}"
                )

        return warnings

    def prepare_context_for_plugin(self, step_name: str) -> PipelineContext:
        """Prepares a new PipelineContext instance with resolved inputs for a plugin run."""
        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): ENTERING, self id = {id(self)}"
        )

        # Get resolved inputs using the existing get_step_input method
        # self.get_step_input already logs its return value internally.
        resolved_inputs = self.get_step_input(step_name)
        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): resolved_inputs received = {resolved_inputs}"
        )

        # Create a new, plain PipelineContext. Copy base data from self (EnhancedContext).
        # This ensures loop variables like 'current_url' are present.
        plugin_run_ctx = PipelineContext(self.task_id, self.artifact_manager)
        plugin_run_ctx._data = deepcopy(
            self._data
        )  # Start with a deepcopy of EnhancedContext's data

        # Merge/overwrite with specifically resolved inputs for the step
        if resolved_inputs:  # Ensure resolved_inputs is not None and is a dict
            for key, value in resolved_inputs.items():
                plugin_run_ctx._data[key] = value
                logger.debug(
                    f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): Merged resolved_input: {key} = {value}"
                )

        # Ensure it has a clean _saved_artifacts list
        plugin_run_ctx._saved_artifacts = []

        # Copy container if present
        if hasattr(self, "_container"):
            plugin_run_ctx._container = self._container
            logger.debug(
                f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): Copied _container = {self._container}"
            )

        # Copy loop context if present
        if hasattr(self, "_loop_iteration_index"):
            plugin_run_ctx._loop_iteration_index = self._loop_iteration_index
            logger.debug(
                f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): Copied _loop_iteration_index = {self._loop_iteration_index}"
            )
        if hasattr(self, "_loop_step_name"):
            plugin_run_ctx._loop_step_name = self._loop_step_name
            logger.debug(
                f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): Copied _loop_step_name = {self._loop_step_name}"
            )

        logger.debug(
            f"DIAGNOSTIC (EnhancedContext.prepare_context_for_plugin for {step_name}): final plugin_run_ctx._data.keys() = {list(plugin_run_ctx._data.keys())}"
        )
        return plugin_run_ctx


def suggest_connections(
    plugin_registry: "StepRegistry", pipeline_def: "PipelineDefinition"
) -> "PipelineDefinition":
    """Analyze a pipeline and suggest explicit connections.

    Args:
        plugin_registry: Registry to lookup plugin classes
        pipeline_def: The pipeline definition object

    Returns:
        A new pipeline definition with explicit connections added
    """
    resolver = ConnectionResolver(plugin_registry)
    try:
        # Try to resolve connections automatically
        connection_map = resolver.resolve_connections(pipeline_def)

        # Convert to explicit connections
        updated_steps: List[StepConfig] = []
        for step in pipeline_def.steps:
            for target_key, source_key in connection_map.items():
                target_step, target_field = target_key
                source_step, source_field = source_key

                if target_step == step.name:
                    if not hasattr(step, "connections") or step.connections is None:
                        step.connections = StepConnections(inputs={})

                    if isinstance(step.connections, StepConnections):
                        step.connections.inputs[target_field] = (
                            f"${{{source_step}.{source_field}}}"
                        )

            updated_steps.append(step)

        # Create a new pipeline definition with updated steps
        from src.core.pipeline_definition import PipelineDefinition

        new_pipeline = PipelineDefinition(
            id=pipeline_def.id,
            name=pipeline_def.name,
            description=pipeline_def.description + " (with explicit connections)",
            params=pipeline_def.params,
            steps=updated_steps,
        )

        return new_pipeline
    except ValueError as e:
        # If automatic resolution fails, return original with a warning
        logging.warning(f"Could not suggest connections: {e}")
        return pipeline_def
