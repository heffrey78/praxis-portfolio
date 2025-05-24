"""Pipeline as Plugin implementation for the Praxis system."""

from typing import Dict, Any, Optional, Set, List, ClassVar
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.plugin_types import PluginType
from src.core.pipeline_definition import PipelineDefinition
import logging

logger = logging.getLogger(__name__)

class PipelinePlugin(PluginBase):
    """A plugin that executes another pipeline as a step.
    
    This enables reusing existing pipelines as steps in new pipelines,
    providing composability and modularity in pipeline design.
    """
    
    plugin_type: ClassVar[PluginType] = PluginType.PIPELINE
    
    def __init__(
        self,
        pipeline_definition: PipelineDefinition,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        """Initialize the pipeline plugin.
        
        Args:
            pipeline_definition: The pipeline definition to execute
            artifact_manager: Manager for saving/loading artifacts
            config: Configuration dictionary
            provider_manager: Optional provider manager for AI services
        """
        self.pipeline_definition = pipeline_definition
        self._dependency_container = None
        
        # Derive requirements and outputs from pipeline params and steps
        derived_requirements = [param.name for param in pipeline_definition.params if param.required]
        
        # For outputs, we'll use the pipeline ID as the main output type
        derived_outputs = [f"{pipeline_definition.id}_result"]
        
        # Set class-level attributes for this instance
        self.__class__.requirements = derived_requirements
        self.__class__.outputs = derived_outputs
        self.__class__.INPUT_TYPES = set(param.name for param in pipeline_definition.params)
        self.__class__.OUTPUT_TYPES = {f"{pipeline_definition.id}_result"}
        self.__class__.TYPE_DESCRIPTIONS = {
            param.name: param.description or f"Parameter {param.name} for pipeline {pipeline_definition.id}"
            for param in pipeline_definition.params
        }
        self.__class__.TYPE_DESCRIPTIONS[f"{pipeline_definition.id}_result"] = (
            f"Result from executing pipeline {pipeline_definition.id}: {pipeline_definition.description}"
        )
        
        super().__init__(artifact_manager, config, provider_manager)
        
        self.logger = logging.getLogger(f"praxis.pipeline_plugin.{pipeline_definition.id}")

    def set_dependency_container(self, container: Any) -> None:
        """Set the dependency container for pipeline execution.
        
        Args:
            container: The dependency container to use
        """
        self._dependency_container = container

    async def run(self, context: PipelineContext) -> None:
        """Execute the pipeline as a plugin step.
        
        Args:
            context: The shared context object containing input/output data
        """
        if not self._dependency_container:
            raise ValueError("Dependency container not set for pipeline plugin")
            
        self.logger.info(f"Executing pipeline {self.pipeline_definition.id} as plugin step")
        
        try:
            # Create a sub-context for the pipeline execution
            sub_context = self._create_sub_context(context)
            
            # Create a new orchestrator instance for the sub-pipeline
            from src.core.orchestrator import PipelineOrchestrator
            sub_orchestrator = PipelineOrchestrator(self._dependency_container)
            
            # Set up nested progress callback if parent has one
            parent_dag_executor = getattr(self._dependency_container.get_orchestrator(), '_dag_executor', None)
            if parent_dag_executor and hasattr(parent_dag_executor, '_progress_callback'):
                parent_callback = parent_dag_executor._progress_callback
                if parent_callback:
                    # Get the current step name from the parent context
                    parent_step_name = getattr(context, '_current_step', 'unknown')
                    
                    # Create a wrapper callback that prefixes sub-pipeline steps
                    def nested_progress_callback(pipeline_id: str, progress):
                        # Create a modified progress object with prefixed step name
                        from src.core.dag_executor import StepProgress
                        nested_progress = StepProgress(
                            step_name=f"{parent_step_name} → {progress.step_name}",
                            status=progress.status,
                            error=progress.error,
                            start_time=progress.start_time,
                            end_time=progress.end_time,
                            # Don't pass step numbers as they're relative to sub-pipeline
                            step_number=None,
                            total_steps=None,
                            group_name=progress.group_name,
                            task_id=progress.task_id
                        )
                        # Call the parent callback with nested progress
                        parent_callback(nested_progress)
                    
                    # Set the nested callback on the sub-orchestrator
                    sub_orchestrator.set_progress_callback(nested_progress_callback)
                    self.logger.debug(f"Set nested progress callback for sub-pipeline '{self.pipeline_definition.id}'")
            
            # Validate parameters
            sub_orchestrator.validate_params(sub_context, self.pipeline_definition)
            
            # Execute the pipeline using the isolated orchestrator
            await sub_orchestrator.runPipeline(sub_context, self.pipeline_definition)
            
            # Extract results back to parent context
            self._extract_results(context, sub_context)
            
            self.logger.info(f"Pipeline {self.pipeline_definition.id} executed successfully")
            
        except Exception as e:
            self.logger.error(f"Pipeline {self.pipeline_definition.id} execution failed: {e}")
            raise

    def _create_sub_context(self, parent_context: PipelineContext) -> PipelineContext:
        """Create a sub-context for pipeline execution.
        
        Args:
            parent_context: The parent pipeline context
            
        Returns:
            A new context for the sub-pipeline
        """
        # Create a new context with the same task ID and artifact manager
        sub_context = PipelineContext(
            parent_context.task_id, 
            parent_context.artifact_manager
        )
        
        # Copy required parameters from parent context
        for param in self.pipeline_definition.params:
            if param.name in parent_context:
                sub_context[param.name] = parent_context[param.name]
                
        # Copy provider configuration if available
        if hasattr(parent_context, '_provider') and parent_context._provider:
            sub_context._provider = parent_context._provider
            
        return sub_context

    def _extract_results(self, parent_context: PipelineContext, sub_context: PipelineContext) -> None:
        """Extract results from sub-context back to parent context.
        
        Args:
            parent_context: The parent pipeline context
            sub_context: The sub-pipeline context containing results
        """
        # Extract all outputs from the sub-pipeline
        pipeline_result = {}
        
        # Get all keys that were added by the sub-pipeline
        for key, value in sub_context._data.items():
            # Skip task_id and other internal keys
            if key not in ['task_id'] and not key.startswith('_'):
                pipeline_result[key] = value
        
        # Debug logging to see what was extracted
        self.logger.info(f"Extracted fields from sub-pipeline {self.pipeline_definition.id}: {list(pipeline_result.keys())}")
        self.logger.debug(f"Sub-pipeline result contents: {pipeline_result}")
        
        # Store the complete result in parent context
        result_key = f"{self.pipeline_definition.id}_result"
        parent_context[result_key] = pipeline_result
        
        # Copy individual outputs with prefixed names for explicit access
        for output_key, output_value in pipeline_result.items():
            parent_context[f"{self.pipeline_definition.id}_{output_key}"] = output_value
            
        # ALSO copy outputs with original names for automatic connection resolution
        # This allows automatic connection from pipeline plugins to regular plugins
        for output_key, output_value in pipeline_result.items():
            # Only set if the key doesn't already exist to avoid conflicts
            if output_key not in parent_context:
                parent_context[output_key] = output_value
                self.logger.debug(f"Copied field '{output_key}' to parent context for connection resolution")
            else:
                self.logger.debug(f"Output key '{output_key}' already exists in context, skipping unprefixed copy")
        
        # Apply common field mappings for better compatibility
        self._apply_field_mappings(parent_context, pipeline_result)
        
        # Debug logging to see final parent context keys
        parent_keys = [k for k in parent_context._data.keys() if not k.startswith('_') and k != 'task_id']
        self.logger.info(f"Parent context fields after extraction: {parent_keys}")

    def _apply_field_mappings(self, parent_context: PipelineContext, pipeline_result: Dict[str, Any]) -> None:
        """Apply common field mappings for better plugin compatibility.
        
        Args:
            parent_context: The parent pipeline context
            pipeline_result: The results from the sub-pipeline
        """
        # Common field mappings for better compatibility between plugins
        field_mappings = {
            'transcript': ['text'],  # transcript can be used as text
            'text': ['content'],     # text can be used as content
            'summary': ['text'],     # summary can be used as text
            'content': ['text'],     # content can be used as text
        }
        
        for source_field, target_fields in field_mappings.items():
            if source_field in pipeline_result:
                for target_field in target_fields:
                    # Only map if target doesn't already exist
                    if target_field not in parent_context:
                        parent_context[target_field] = pipeline_result[source_field]
                        self.logger.info(f"Applied field mapping: '{source_field}' → '{target_field}' for compatibility")
                    else:
                        self.logger.debug(f"Field mapping '{source_field}' → '{target_field}' skipped, target already exists")

    def get_plugin_info(self) -> Dict[str, Any]:
        """Get information about this pipeline plugin.
        
        Returns:
            Dictionary containing plugin information
        """
        return {
            "type": "pipeline",
            "pipeline_id": self.pipeline_definition.id,
            "pipeline_name": self.pipeline_definition.name,
            "pipeline_description": self.pipeline_definition.description,
            "parameters": [
                {
                    "name": param.name,
                    "type": param.type,
                    "required": param.required,
                    "description": param.description
                }
                for param in self.pipeline_definition.params
            ],
            "steps": [
                {
                    "name": step.name,
                    "plugin": step.plugin,
                    "depends_on": step.depends_on
                }
                for step in self.pipeline_definition.steps
            ]
        } 