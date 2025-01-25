import argparse
import asyncio
import sys
from typing import Dict, Any, List
from avct.core.orchestrator import PipelineOrchestrator
from avct.core.dependency_container import DependencyContainer
from avct.core.context import AVCTContext
from avct.core.pipeline_definition import PipelineDefinition
from avct.core.dag_executor import StepProgress
import logging

def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(description="AVCT CLI")
    subparsers = parser.add_subparsers(dest="subcommand")
    
    # Add 'pipeline' subcommand
    pipeline_parser = subparsers.add_parser("pipeline", help="Run a pipeline by name")
    pipeline_parser.add_argument("pipeline_name", help="Which pipeline to run (e.g. youtube_basic)")
    pipeline_parser.add_argument("--quiet", action="store_true", help="Suppress progress output")
    
    # Add 'list' subcommand
    list_parser = subparsers.add_parser("list", help="List available pipelines")
    list_parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    
    # Add 'show' subcommand
    show_parser = subparsers.add_parser("show", help="Show detailed information about a pipeline")
    show_parser.add_argument("pipeline_name", help="Name of the pipeline to show details for")
    show_parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    
    return parser

def create_pipeline_parser(pipeline_def: PipelineDefinition) -> argparse.ArgumentParser:
    """Create a parser for pipeline-specific parameters."""
    parser = argparse.ArgumentParser(description=f"Parameters for pipeline: {pipeline_def.name}")
    
    for param in pipeline_def.params:
        parser.add_argument(
            f"--{param.name}",
            required=param.required,
            help=param.description,
            type=str  # Keep as string for now, we'll handle type conversion later
        )
    
    return parser

def parse_param_value(value: str, param_type: str) -> Any:
    """Parse a parameter value according to its type."""
    if param_type == "string":
        return value
    elif param_type == "integer":
        return int(value)
    elif param_type == "boolean":
        return value.lower() in ("true", "1", "yes", "y")
    elif param_type == "list":
        # Handle comma-separated values
        return [item.strip() for item in value.split(",")]
    else:
        return value

def run_pipeline(pipeline_name: str, param_values: Dict[str, Any], container: DependencyContainer) -> None:
    """Run a pipeline with the given parameters."""
    # Get pipeline definition
    pipeline_registry = container.get_pipeline_registry()
    pipeline_def = pipeline_registry.get(pipeline_name)
    if not pipeline_def:
        raise ValueError(f"Pipeline '{pipeline_name}' not found")
    
    # Generate task ID using TaskManager
    task_manager = container.get_task_manager()
    task_id = task_manager.create_task(pipeline_name, param_values)
    
    # Print initial info
    print("\n" + "=" * 60)
    print(f"Starting Pipeline: {pipeline_def.name}")
    print(f"Description: {pipeline_def.description}")
    print("-" * 60)
    print("Configuration:")
    print(f"  Task ID: {task_id}")
    print(f"  Output Directory: {task_manager.get_task_dir(task_id)}")
    print("Parameters:")
    for name, value in param_values.items():
        print(f"  {name}: {value}")
    print("-" * 60)
    print(f"Steps to Execute: {len(pipeline_def.steps)}")
    for step in pipeline_def.steps:
        deps = f" (depends on: {', '.join(step.depends_on)})" if step.depends_on else ""
        critical = " (critical)" if step.fail_on_error else ""
        print(f"  • {step.name}{deps}{critical}")
    print("=" * 60 + "\n")
    
    # Create context with task ID and artifact manager
    context = AVCTContext(
        task_id=task_id,
        artifact_manager=container.get_artifact_manager()
    )
    
    # Add parameters to context
    for name, value in param_values.items():
        # Find the parameter definition
        param_def = next((p for p in pipeline_def.params if p.name == name), None)
        if param_def:
            # Parse the value according to its type
            context[name] = parse_param_value(value, param_def.type)
        else:
            context[name] = value
    
    # Create orchestrator and run pipeline
    orchestrator = PipelineOrchestrator(container)
    
    # Set up progress reporting
    orchestrator.set_progress_callback(print_step_progress)
    
    try:
        asyncio.run(orchestrator.runPipeline(context, pipeline_def))
        print(f"\nPipeline completed successfully!")
        print(f"Results are available in: {task_manager.get_task_dir(task_id)}")
    except Exception as e:
        print(f"\nPipeline failed: {str(e)}")
        raise

def list_pipelines(container: DependencyContainer) -> List[Dict[str, Any]]:
    """Get a list of available pipelines with their details."""
    pipeline_registry = container.get_pipeline_registry()
    return [
        {
            "id": pipeline.id,
            "name": pipeline.name,
            "description": pipeline.description,
            "param_count": len(pipeline.params)
        }
        for pipeline in pipeline_registry.get_all().values()
    ]

def print_pipeline_list(pipelines: List[Dict[str, Any]], output_format: str = "text") -> None:
    """Print the list of pipelines in the specified format."""
    if output_format == "json":
        import json
        print(json.dumps(pipelines, indent=2))
    else:
        # Text format
        print("\nAvailable Pipelines:\n")
        for pipeline in pipelines:
            print(f"{pipeline['id']}:")
            print(f"  Name: {pipeline['name']}")
            print(f"  Description: {pipeline['description']}")
            print(f"  Parameters: {pipeline['param_count']}")
            print()

def get_pipeline_details(pipeline_name_or_def: str | PipelineDefinition, container: DependencyContainer | None = None) -> Dict[str, Any]:
    """Get detailed information about a pipeline."""
    if isinstance(pipeline_name_or_def, str):
        if not container:
            raise ValueError("Container required when looking up pipeline by name")
        orchestrator = PipelineOrchestrator(container)
        if pipeline_name_or_def not in orchestrator.pipeline_definitions:
            raise ValueError(f"Pipeline '{pipeline_name_or_def}' not found")
        pipeline_def = orchestrator.pipeline_definitions[pipeline_name_or_def]
    else:
        pipeline_def = pipeline_name_or_def

    return {
        "id": pipeline_def.id,
        "name": pipeline_def.name,
        "description": pipeline_def.description,
        "parameters": [
            {
                "name": param.name,
                "required": param.required,
                "description": param.description,
                "type": param.type
            }
            for param in pipeline_def.params
        ],
        "steps": [
            {
                "name": step.name,
                "plugin": step.plugin,
                "fail_on_error": step.fail_on_error,
                "depends_on": step.depends_on or []
            }
            for step in pipeline_def.steps
        ]
    }

def print_pipeline_details(details: Dict[str, Any], output_format: str = "text") -> None:
    """Print detailed pipeline information in the specified format."""
    if output_format == "json":
        import json
        print(json.dumps(details, indent=2))
    else:
        print(f"\nPipeline: {details['name']} ({details['id']})")
        print(f"Description: {details['description']}\n")
        
        print("Parameters:")
        if details['parameters']:
            for param in details['parameters']:
                print(f"  {param['name']}:")
                print(f"    Type: {param['type']}")
                print(f"    Required: {param['required']}")
                print(f"    Description: {param['description']}")
        else:
            print("  None")
        
        print("\nSteps:")
        for step in details['steps']:
            print(f"  {step['name']}:")
            print(f"    Plugin: {step['plugin']}")
            print(f"    Fail on error: {step['fail_on_error']}")
            if step['depends_on']:
                print(f"    Depends on: {', '.join(step['depends_on'])}")

def print_step_progress(pipeline_id: str, progress: StepProgress) -> None:
    """Print step progress in a user-friendly format."""
    status_colors = {
        "pending": "\033[90m",  # Gray
        "running": "\033[93m",  # Yellow
        "completed": "\033[92m",  # Green
        "failed": "\033[91m",   # Red
        "summary": "\033[94m",  # Blue
    }
    group_color = "\033[96m"  # Cyan for group info
    reset_color = "\033[0m"
    
    # Track parallel group state using a class variable
    if not hasattr(print_step_progress, "_current_group"):
        print_step_progress._current_group = None
    if not hasattr(print_step_progress, "_group_started"):
        print_step_progress._group_started = False
    
    # Handle summary separately
    if progress.status == "summary":
        # If we were in a parallel group, close it
        if print_step_progress._group_started:
            print(f"{group_color}{'=' * 40}{reset_color}")
            print_step_progress._group_started = False
            print_step_progress._current_group = None
        
        # Print the timing report from the logger
        for handler in logging.getLogger().handlers:
            if isinstance(handler, logging.StreamHandler):
                handler.flush()
        return
    
    status = progress.status.upper()
    color = status_colors.get(progress.status, "")
    
    # Handle parallel group headers/footers
    if progress.status in ["running", "completed", "failed"]:
        if progress.group_name and progress.group_name.startswith("parallel"):
            # Start new group if needed
            if progress.group_name != print_step_progress._current_group:
                # If we were in a different group, close it
                if print_step_progress._group_started:
                    print(f"{group_color}{'=' * 40}{reset_color}")
                
                print_step_progress._current_group = progress.group_name
                if not print_step_progress._group_started:
                    print(f"{group_color}{'=' * 40}")
                    print(f"PARALLEL EXECUTION - {progress.group_name}")
                    print(f"{'=' * 40}{reset_color}")
                    print_step_progress._group_started = True
    
    # Clear line and print progress
    print(f"\r\033[K", end="")  # Clear current line
    
    # Show step count and status
    if progress.step_number is not None and progress.total_steps is not None:
        print(f"[{progress.step_number}/{progress.total_steps}] ", end="")
    
    # Show spinner/status icon
    if progress.status == "running":
        print(f"⚡ ", end="")
    elif progress.status == "completed":
        print(f"✓ ", end="")
    elif progress.status == "failed":
        print(f"✗ ", end="")
    else:
        print(f"• ", end="")
    
    # Print step name and status
    print(f"{progress.step_name}: {color}{status}{reset_color}", end="")
    
    # Show duration for completed/failed steps
    if progress.status in ["completed", "failed"] and progress.start_time and progress.end_time:
        duration = progress.end_time - progress.start_time
        print(f" ({duration:.2f}s)", end="")
    
    if progress.status in ["completed", "failed"]:
        print()  # New line for completed or failed steps
        if progress.error:
            print(f"  Error: {progress.error}")
            print(f"  This error is non-critical, continuing with pipeline...")

def main() -> None:
    """Main entry point for the CLI."""
    # First parse just the pipeline name
    parser = create_parser()
    args, remaining = parser.parse_known_args()
    
    try:
        container = DependencyContainer()
        
        if args.subcommand == "pipeline":
            orchestrator = PipelineOrchestrator(container)
            
            # Check pipeline exists
            if args.pipeline_name not in orchestrator.pipeline_definitions:
                raise ValueError(f"Pipeline '{args.pipeline_name}' not found")
                
            pipeline_def = orchestrator.pipeline_definitions[args.pipeline_name]
            
            # Create parser for pipeline parameters
            param_parser = create_pipeline_parser(pipeline_def)
            param_args = param_parser.parse_args(remaining)
            
            # Convert args to dictionary, excluding None values
            param_values = {
                k: v for k, v in vars(param_args).items()
                if v is not None and k != "quiet"  # Exclude quiet flag
            }
            
            # Set up progress reporting unless quiet mode is enabled
            if not getattr(args, "quiet", False):
                orchestrator.set_progress_callback(print_step_progress)
            
            run_pipeline(args.pipeline_name, param_values, container)
        elif args.subcommand == "list":
            pipelines = list_pipelines(container)
            print_pipeline_list(pipelines, args.format)
        elif args.subcommand == "show":
            details = get_pipeline_details(args.pipeline_name, container)
            print_pipeline_details(details, args.format)
        else:
            parser.print_help()
            sys.exit(1)
    except Exception as e:
        print(f"\nError: {str(e)}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main() 