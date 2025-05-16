"""Pipeline-related tools for the MCP server."""

import asyncio
from typing import Any, Dict, List, Optional, Set

from mcp.server.fastmcp import FastMCP, Context

from src.core.dependency_container import DependencyContainer
from src.core.context import PipelineContext


def register_pipeline_tools(server: FastMCP) -> None:
    """Register all pipeline-related tools with the MCP server.
    
    Args:
        server: The MCP server instance
    """
    @server.tool()
    async def run_pipeline(ctx: Context, pipeline_id: str, params: Dict[str, Any]) -> str:
        """Run a pipeline with the specified parameters.
        
        Args:
            pipeline_id: ID of the pipeline to run
            params: Parameters for the pipeline
            
        Returns:
            str: Task ID of the pipeline execution
            
        Raises:
            ValueError: If the pipeline is not found or parameters are invalid
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get required services
        pipeline_registry = container.get_pipeline_registry()
        task_manager = container.get_task_manager()
        orchestrator = container.get_orchestrator()
        
        # Check if pipeline exists
        pipeline = pipeline_registry.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline '{pipeline_id}' not found")
        
        # Create a task ID
        task_id = task_manager.create_task(pipeline_id, params)
        
        # Create a context with the parameters
        context = PipelineContext(
            task_id=task_id,
            artifact_manager=container.get_artifact_manager()
        )
        context.update(params)
        
        # Add provider and model if specified
        if "provider" in params:
            provider_id = params["provider"]
            model = params.get("model")
            service_registry = container.get_service_registry()
            provider = service_registry.get_chat_provider(provider_id)
            context.set_provider(provider, model)
        
        # Update task status
        task_manager.update_task_status(task_id, "running")
        
        # Run the pipeline in the background
        async def _run_background():
            try:
                await orchestrator.run_pipeline(pipeline_id, context)
                task_manager.update_task_status(task_id, "completed")
            except Exception as e:
                task_manager.set_task_error(task_id, str(e))
                task_manager.update_task_status(task_id, "failed")
                
        # Schedule the background task
        await ctx.info("Starting pipeline execution...")
        # Using asyncio.create_task to run the background task
        asyncio.create_task(_run_background())
        
        return task_id
    
    @server.tool()
    async def get_pipeline_status(ctx: Context, task_id: str) -> Dict[str, Any]:
        """Get the status of a pipeline execution.
        
        Args:
            task_id: ID of the task to check
            
        Returns:
            Dict[str, Any]: Status information for the task
            
        Raises:
            ValueError: If the task is not found
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get task manager
        task_manager = container.get_task_manager()
        
        # Get task details
        details = task_manager.get_task_details(task_id)
        if not details:
            raise ValueError(f"Task '{task_id}' not found")
            
        return details
        
    @server.tool()
    async def generate_dynamic_pipeline(ctx: Context, input_type: str, output_types: List[str]) -> Dict[str, Any]:
        """Generate a dynamic pipeline connecting input to output types.
        
        Args:
            input_type: Input data type
            output_types: Desired output data types
            
        Returns:
            Dict[str, Any]: Generated pipeline definition
            
        Raises:
            ValueError: If no valid pipeline can be generated
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get core components
        pipeline_builder = container.get_instance(container.PipelineBuilder)
        if not pipeline_builder:
            raise ValueError("Pipeline builder not available in this Praxis instance")
        
        # Convert output types to a set
        output_types_set = set(output_types)
        
        # Build the plugin graph
        try:
            graph = pipeline_builder.build_plugin_graph(input_type, output_types_set)
        except Exception as e:
            raise ValueError(f"Failed to generate pipeline: {str(e)}")
            
        if not graph:
            raise ValueError(f"No valid pipeline found connecting '{input_type}' to {output_types}")
            
        # Convert the graph to a pipeline definition
        pipeline_id = f"dynamic_{input_type}_to_{'_'.join(sorted(output_types_set))}"
        
        pipeline = {
            "id": pipeline_id,
            "name": f"Dynamic Pipeline: {input_type} → {', '.join(sorted(output_types_set))}",
            "description": f"Dynamically generated pipeline connecting {input_type} to {', '.join(sorted(output_types_set))}",
            "params": [
                {
                    "name": input_type,
                    "required": True,
                    "description": f"Input {input_type}",
                    "type": "string"
                }
            ],
            "steps": graph.get("steps", [])
        }
        
        return pipeline 
    
    @server.tool()
    async def get_pipelines(ctx: Context) -> List[Dict[str, Any]]:
        """Get all available pipelines.
        
        Returns:
            List[Dict[str, Any]]: List of pipeline definitions
        """
        # Get the Praxis context from the server context
        praxis_ctx = ctx.request_context.lifespan_context
        container = praxis_ctx['container']
        
        # Get the pipeline registry
        pipeline_registry = container.get_pipeline_registry()
        
        # Get all pipelines
        pipelines = pipeline_registry.get_all()
        
        # Convert pipelines to a list of dictionaries
        pipeline_list = []
        for pipeline_id, pipeline in pipelines.items():
            pipeline_list.append({
                "id": pipeline_id,
                "name": pipeline.name,
                "description": pipeline.description,
                "params": [{"name": p.name, "required": p.required, "description": p.description, "type": p.type} 
                          for p in pipeline.params]
            })
            
        return pipeline_list

    @server.tool()
    async def get_pipeline_by_id(ctx: Context, pipeline_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed information for a specific pipeline by its ID.

        Args:
            pipeline_id: The ID of the pipeline to retrieve.

        Returns:
            A dictionary containing the pipeline's details (including steps),
            or None if not found.
        """
        praxis_ctx = ctx.request_context.lifespan_context
        container: DependencyContainer = praxis_ctx['container']
        pipeline_registry = container.get_pipeline_registry()

        pipeline = pipeline_registry.get(pipeline_id)

        if pipeline:
            # CorePipelineDefinition has a to_dict() method
            return pipeline.to_dict()
        return None 