"""Connection resolution for pipeline steps.

This module handles the resolution of connections between steps in a pipeline,
determining how outputs from one step connect to inputs of subsequent steps.
"""
from typing import Dict, Any, List, Tuple, Optional, Set, Union, cast
import re
import logging
from pathlib import Path

from src.core.step_config import StepConfig, ConnectionInput
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

# Regular expression to parse ${step.field} references
CONNECTION_REF_REGEX = re.compile(r"\${([a-zA-Z0-9_-]+)\.([a-zA-Z0-9_-]+)}")
# --- Added: Regex to parse conditional dependencies (copied from dag_executor.py) ---
CONDITIONAL_DEP_REGEX = re.compile(r"^([a-zA-Z0-9_\-]+)\.(true|false)$", re.IGNORECASE)
# --- End Added ---

logger = logging.getLogger(__name__)

class ConnectionResolver:
    """Resolves connections between pipeline steps.
    
    This class analyzes the input and output models of pipeline steps,
    determines compatibility, and creates a connection map that defines
    how data flows between steps.
    """
    
    def __init__(self, step_registry):
        """Initialize the connection resolver.
        
        Args:
            step_registry: Registry to lookup plugin classes
        """
        self.step_registry = step_registry
        
    def resolve_connections(self, pipeline_definition) -> Dict[Tuple[str, str], Tuple[str, str]]:
        """Analyze steps and create a validated connection map.
        
        Args:
            pipeline_definition: The pipeline definition object
            
        Returns:
            A dictionary mapping (target_step, target_field) -> (source_step, source_field)
            
        Raises:
            ValueError: If connections cannot be resolved
        """
        connection_map = {}
        
        # Process each step in the pipeline
        for step in pipeline_definition.steps:
            if not step.depends_on:
                continue  # Skip steps with no dependencies
                
            # Get plugin class and input model
            plugin_class = self.step_registry.get_plugin_class(step.plugin)
            input_model = self.step_registry.get_input_model(step.plugin)
            if not input_model:
                logger.debug(f"Step '{step.name}' plugin '{step.plugin}' has no resolved input model according to registry")
                continue
                
            # Get model fields
            try:
                if hasattr(input_model, "model_fields"):
                    # Pydantic v2
                    model_fields = input_model.model_fields
                elif hasattr(input_model, "__fields__"):
                    # Pydantic v1
                    model_fields = input_model.__fields__
                else:
                    logger.warning(f"Could not extract fields from input model for step '{step.name}'")
                    continue
            except Exception as e:
                logger.warning(f"Error accessing model fields for step '{step.name}': {e}")
                continue
            
            # Get required fields from input model
            required_fields = {}
            for name, field in model_fields.items():
                # Check if field is required based on Pydantic version
                is_required = False
                if hasattr(field, 'is_required') and callable(field.is_required):
                    # Pydantic v2 method
                    is_required = field.is_required()
                elif hasattr(field, 'required'):
                    # Pydantic v1 attribute (True if default is Undefined)
                    # This correctly handles Optional[X] = Field(None) as not required
                    is_required = field.required
                    
                if is_required:
                    required_fields[name] = field
            
            # --- Add Debug Logging ---
            logger.debug(f"Step '{step.name}' (Plugin: '{step.plugin}'): Identified required fields for connection resolution: {list(required_fields.keys())}")
            # --- End Debug Logging ---

            # Process explicit connections first
            explicit_connections = {}
            if hasattr(step, 'connections') and step.connections is not None:
                inputs_dict = getattr(step.connections, 'inputs', {})
                if isinstance(inputs_dict, dict):
                    explicit_connections = inputs_dict
            
            # Resolve connections for each required field
            for field_name, field in required_fields.items():
                self._resolve_field_connection(
                    connection_map,
                    step,
                    field_name,
                    field,
                    explicit_connections,
                    pipeline_definition
                )
                
        return connection_map
        
    def _resolve_field_connection(
        self, 
        connection_map: Dict[Tuple[str, str], Tuple[str, str]], 
        step: StepConfig, 
        field_name: str, 
        field: Any, 
        explicit_connections: Dict[str, str], 
        pipeline_def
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
            connection_value = explicit_connections[field_name]
            try:
                source_step = None
                source_field = None
                
                if isinstance(connection_value, ConnectionInput):
                    # If already parsed by StepConnections
                    source_step = connection_value.source_step
                    source_field = connection_value.source_field
                    logger.debug(f"Using pre-parsed explicit connection for {step.name}.{field_name}")
                elif isinstance(connection_value, str):
                    # If it's still a string, parse it (fallback)
                    logger.debug(f"Parsing string explicit connection for {step.name}.{field_name}")
                    source_step, source_field = self._parse_connection_ref(connection_value)
                else:
                    # Unexpected type
                    raise ValueError(f"Unexpected type for explicit connection value: {type(connection_value)}")

                # Ensure we got step and field
                if not source_step or not source_field:
                     raise ValueError("Could not determine source step and field from connection value")

                # Validate the connection
                self._validate_connection(step, field_name, field, source_step, source_field, pipeline_def)
                
                # Store the validated connection
                connection_map[(step.name, field_name)] = (source_step, source_field)
                logger.debug(f"Explicit connection: {step.name}.{field_name} <- {source_step}.{source_field}")
                return
            except ValueError as e:
                raise ValueError(f"Invalid connection for {step.name}.{field_name}: {e}")
        
        # 2. Try to find implicit connection
        compatible_outputs = self._find_compatible_outputs(step, field_name, field, pipeline_def)
        
        if len(compatible_outputs) == 1:
            # Unambiguous case - use the only compatible output
            source_step, source_field = compatible_outputs[0]
            connection_map[(step.name, field_name)] = (source_step, source_field)
            logger.debug(f"Implicit connection (unambiguous): {step.name}.{field_name} <- {source_step}.{source_field}")
            return
            
        if len(compatible_outputs) > 1:
            # Try to resolve by name matching
            name_matches = [
                (s, f) for s, f in compatible_outputs 
                if f.lower() == field_name.lower()
            ]
            
            if len(name_matches) == 1:
                source_step, source_field = name_matches[0]
                connection_map[(step.name, field_name)] = (source_step, source_field)
                logger.debug(f"Implicit connection (name match): {step.name}.{field_name} <- {source_step}.{source_field}")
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
            raise ValueError(f"Invalid connection reference format: {ref_str}. Expected format: ${{step_name.field_name}}")
            
        step_name, field_name = match.groups()
        return (step_name, field_name)
    
    def _validate_connection(
        self, 
        target_step: StepConfig, 
        target_field: str, 
        target_field_def: Any, 
        source_step_name: str, 
        source_field: str, 
        pipeline_def
    ) -> None:
        """Validate that a connection is valid.
        
        Args:
            target_step: The step with the input
            target_field: The input field name
            target_field_def: The input field definition
            source_step_name: The source step name
            source_field: The source field name
            pipeline_def: The pipeline definition
            
        Raises:
            ValueError: If the connection is invalid
        """
        # Check source step exists
        source_step = next((s for s in pipeline_def.steps if s.name == source_step_name), None)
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
        
        if not (source_step_index != -1 and target_step_index != -1 and source_step_index < target_step_index):
             # We still need the source step to exist and come *before* the target step
             raise ValueError(
                 f"Invalid explicit connection: Source step '{source_step_name}' does not precede target step '{target_step.name}' in the pipeline definition."
             )
        # logger.debug(f"Relaxed dependency check passed for explicit connection: {source_step_name} -> {target_step.name}")
        # --- End Relaxed Check ---

        # --- Added Loop Handling ---
        is_loop_step = hasattr(source_step, 'loop_config') and source_step.loop_config is not None
        if is_loop_step:
            loop_config = source_step.loop_config
            if loop_config.result_name == source_field:
                 # The source field matches the loop's result name.
                 # Type checking is difficult here pre-execution. Assume compatibility for now.
                 logger.debug(f"Validated connection from loop step '{source_step_name}' result '{source_field}' to '{target_step.name}.{target_field}'")
                 return # Valid loop connection
            else:
                 raise ValueError(
                     f"Connection source field '{source_field}' does not match result_name ('{loop_config.result_name}') "
                     f"for loop step '{source_step_name}'."
                 )
        # --- End Loop Handling ---
            
        # Check source plugin has the output field via registry model (only for non-loop steps)
        output_model = self.step_registry.get_output_model(source_step.plugin)
        if not output_model:
            raise ValueError(f"Source plugin '{source_step.plugin}' has no resolved output model")
            
        # Check field exists in output model
        try:
            if hasattr(output_model, "model_fields"):
                # Pydantic v2
                source_fields = output_model.model_fields
            elif hasattr(output_model, "__fields__"):
                # Pydantic v1
                source_fields = output_model.__fields__
            else:
                raise ValueError(f"Could not extract fields from output model")
                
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
            raise ValueError(f"Error validating connection: {e}")
    
    def _find_compatible_outputs(
        self, 
        step: StepConfig, 
        field_name: str, 
        field_def: Any, 
        pipeline_def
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
        compatible_outputs = []
        
        # Get field metadata for compatibility check
        field_type = self._get_field_type(field_def)
        compatible_types = self._get_compatible_types(field_def, field_name)
        
        # Check each dependency step
        for dep_name in step.depends_on:
            base_dep_name = dep_name
            is_conditional_dep = False
            match = CONDITIONAL_DEP_REGEX.match(dep_name)
            if match:
                base_dep_name = match.group(1)
                is_conditional_dep = True
                logger.debug(f"Resolving implicit connection for '{step.name}.{field_name}' past conditional dependency '{dep_name}'. Looking at base step '{base_dep_name}'.")

            # Find the dependency step definition using the base name
            dep_step = next((s for s in pipeline_def.steps if s.name == base_dep_name), None)
            if not dep_step:
                # Log original dep_name in warning if conditional
                log_dep_name = dep_name if is_conditional_dep else base_dep_name
                logger.warning(f"Dependency step '{log_dep_name}' (base: '{base_dep_name}') not found in pipeline definition while checking outputs for '{step.name}'.")
                continue

            # --- Added Loop Handling ---
            is_loop_step = hasattr(dep_step, 'loop_config') and dep_step.loop_config is not None
            if is_loop_step:
                loop_config = dep_step.loop_config
                if loop_config.result_name:
                     # Check if the loop's result_name is compatible with the target field
                     # Compatibility check here is basic: primarily name matching or semantic types if available.
                     # Exact type checking is hard pre-execution.
                     
                     # Option 1: Check if loop result_name matches target field_name directly
                     if loop_config.result_name == field_name:
                          logger.debug(f"Found compatible loop output by name: {dep_name}.{loop_config.result_name} -> {step.name}.{field_name}")
                          compatible_outputs.append((dep_name, loop_config.result_name))
                          continue # Found compatible loop output, move to next dependency
                     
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
            output_model = self.step_registry.get_output_model(dep_step.plugin)
            if not output_model:
                logger.debug(f"Dependency step '{dep_name}' plugin '{dep_step.plugin}' has no resolved output model.")
                continue
                
            # Check each output field
            try:
                if hasattr(output_model, "model_fields"):
                    # Pydantic v2
                    output_fields = output_model.model_fields
                elif hasattr(output_model, "__fields__"):
                    # Pydantic v1
                    output_fields = output_model.__fields__
                else:
                    continue
                    
                for output_field_name, output_field_def in output_fields.items():
                    # Check if types are compatible
                    if self._are_fields_compatible(field_def, field_name, output_field_def, output_field_name, compatible_types):
                        compatible_outputs.append((dep_name, output_field_name))
                        
            except Exception as e:
                logger.warning(f"Error checking output fields for step '{dep_name}': {e}")
                
        return compatible_outputs
    
    def _get_field_type(self, field_def: Any) -> str:
        """Get the type name of a field.
        
        Args:
            field_def: The field definition
            
        Returns:
            String representation of field type
        """
        try:
            # Try different ways to get type based on Pydantic version
            if hasattr(field_def, "annotation"):
                return str(field_def.annotation)
            elif hasattr(field_def, "type_"):
                return str(field_def.type_)
            elif hasattr(field_def, "outer_type_"):
                return str(field_def.outer_type_)
            else:
                return "unknown"
        except Exception:
            return "unknown"
    
    def _get_compatible_types(self, field_def: Any, field_name: str) -> Set[str]:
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
            
            # Try different ways based on Pydantic version
            if hasattr(field_def, "json_schema_extra") and field_def.json_schema_extra:
                schema_extra = field_def.json_schema_extra
            elif hasattr(field_def, "field_info") and hasattr(field_def.field_info, "extra"):
                schema_extra = field_def.field_info.extra
                
            # Look for compatible_with in schema extra
            if schema_extra and "compatible_with" in schema_extra:
                compatible_types.update(schema_extra["compatible_with"])
                
            # Look for semantic_type in schema extra
            if schema_extra and "semantic_type" in schema_extra:
                compatible_types.add(schema_extra["semantic_type"])
                
        except Exception as e:
            logger.debug(f"Error getting compatible types for field '{field_name}': {e}")
            
        return compatible_types
    
    def _are_fields_compatible(
        self, 
        input_field_def: Any, 
        input_field_name: str, 
        output_field_def: Any, 
        output_field_name: str,
        input_compatible_types: Set[str]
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
        output_compatible_types = self._get_compatible_types(output_field_def, output_field_name)
        
        # Check if any output compatible type matches any input compatible type
        return bool(input_compatible_types.intersection(output_compatible_types))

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
        *args, 
        **kwargs
    ):
        """Initialize the enhanced context.
        
        Args:
            task_id: The ID of the task this context belongs to
            connection_map: Map of step_name -> input_field -> (source_step, source_field)
            artifact_manager: The artifact manager instance.
            *args, **kwargs: Additional arguments passed to PipelineContext
        """
        # Pass arguments positionally to super().__init__(task_id, artifact_manager)
        super().__init__(task_id, artifact_manager)
        self.connection_map = connection_map
        self.outputs: Dict[str, Dict[str, Any]] = {}  # Store step outputs
        # Track which step outputs have been accessed to catch any missed connections
        self.accessed_outputs: Dict[str, Set[str]] = {}
        
    def get_step_input(self, step_name: str) -> Dict[str, Any]:
        """Get input for a step, including resolved connections.
        
        This method overrides the parent method to inject values from connected steps.
        
        Args:
            step_name: Name of the step
            
        Returns:
            Dictionary of input values for the step
        """
        # Get base input from context data
        step_input = self.get(step_name, {})
        if not isinstance(step_input, dict):
            step_input = {}
        
        # If this step has connections, resolve them
        if step_name in self.connection_map:
            for input_field, (source_step, source_field) in self.connection_map[step_name].items():
                # Get the value from the source step's output
                source_output = self.get_step_output(source_step)
                
                # Track that this output was accessed
                if source_step not in self.accessed_outputs:
                    self.accessed_outputs[source_step] = set()
                self.accessed_outputs[source_step].add(source_field)
                
                if source_output is None:
                    logger.warning(f"Source step {source_step} has no output, but is connected to {step_name}.{input_field}")
                    continue
                    
                if source_field not in source_output:
                    logger.warning(
                        f"Source field {source_field} not found in output of step {source_step}. "
                        f"Available fields: {', '.join(source_output.keys())}"
                    )
                    continue
                
                # Set the value in the input
                step_input[input_field] = source_output[source_field]
                
        return step_input
        
    def get_step_output(self, step_name: str) -> Optional[Dict[str, Any]]:
        """Get output from a completed step.
        
        Args:
            step_name: Name of the step
            
        Returns:
            Dictionary of output values from the step or None if not available
        """
        # Retrieve step outputs from the outputs dictionary
        if not self.outputs or step_name not in self.outputs:
            return None
        
        return self.outputs.get(step_name)
    
    def set_step_output(self, step_name: str, output: Dict[str, Any]) -> None:
        """Set the output for a step.
        
        Args:
            step_name: Name of the step
            output: Dictionary of output values
        """
        self.outputs[step_name] = output
        
    def validate_all_connections_used(self) -> List[str]:
        """Validate that all connections defined in the pipeline were used.
        
        Returns:
            List of warnings about unused connections
        """
        warnings = []
        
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

def suggest_connections(plugin_registry, pipeline_def):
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
        updated_steps = []
        for step in pipeline_def.steps:
            step_connections = {}
            for target_key, source_key in connection_map.items():
                target_step, target_field = target_key
                source_step, source_field = source_key
                
                if target_step == step.name:
                    if not hasattr(step, 'connections') or step.connections is None:
                        from src.core.step_config import StepConnections
                        step.connections = StepConnections(inputs={})
                    
                    step.connections.inputs[target_field] = f"${{{source_step}.{source_field}}}"
            
            updated_steps.append(step)
                
        # Create a new pipeline definition with updated steps
        from src.core.pipeline_definition import PipelineDefinition
        new_pipeline = PipelineDefinition(
            id=pipeline_def.id,
            name=pipeline_def.name,
            description=pipeline_def.description + " (with explicit connections)",
            params=pipeline_def.params,
            steps=updated_steps
        )
        
        return new_pipeline
    except ValueError as e:
        # If automatic resolution fails, return original with a warning
        logging.warning(f"Could not suggest connections: {e}")
        return pipeline_def 