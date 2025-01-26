from typing import Dict, Set, List, Optional, Any
from dataclasses import dataclass
import networkx as nx
import yaml
import logging
from pathlib import Path

from avct.plugins.plugin_base import PluginBase
from avct.core.pipeline_definition import PipelineDefinition, StepConfig

logger = logging.getLogger(__name__)

@dataclass
class PluginNode:
    """Represents a plugin node in the capability graph."""
    name: str
    plugin_class: type[PluginBase]
    input_types: Set[str]
    output_types: Set[str]

class PipelineBuilder:
    """Builds pipelines by finding paths between input and output types."""
    
    def __init__(self):
        self.plugins: Dict[str, PluginNode] = {}
        self.graph = nx.DiGraph()
        
    def register_plugin(self, name: str, plugin_class: type[PluginBase]) -> None:
        """Register a plugin with its input and output types."""
        input_types = getattr(plugin_class, 'INPUT_TYPES', set())
        output_types = getattr(plugin_class, 'OUTPUT_TYPES', set())
        
        node = PluginNode(
            name=name,
            plugin_class=plugin_class,
            input_types=input_types,
            output_types=output_types
        )
        self.plugins[name] = node
        
        # Add edges from input types to plugin and plugin to output types
        for input_type in node.input_types:
            self.graph.add_edge(input_type, name, weight=1)
        for output_type in node.output_types:
            self.graph.add_edge(name, output_type, weight=1)
        
        logger.debug(f"Registered plugin {name} with inputs {input_types} and outputs {output_types}")
    
    def find_source_plugins(self) -> Set[str]:
        """Find plugins that don't require any input."""
        return {name for name, node in self.plugins.items() 
                if not node.input_types}
    
    def find_sink_plugins(self) -> Set[str]:
        """Find plugins that don't produce any output."""
        return {name for name, node in self.plugins.items() 
                if not node.output_types}
    
    def get_all_input_types(self) -> Set[str]:
        """Get all input types from registered plugins."""
        return {t for node in self.plugins.values() for t in node.input_types}
    
    def get_all_output_types(self) -> Set[str]:
        """Get all output types from registered plugins."""
        return {t for node in self.plugins.values() for t in node.output_types}
    
    def find_path(self, input_type: str, output_types: Set[str]) -> Optional[List[str]]:
        """Find a path of plugins that can convert from input_type to all output_types."""
        try:
            paths = []
            for output_type in output_types:
                # Check if types exist in graph
                if input_type not in self.graph or output_type not in self.graph:
                    return None
                    
                # Use shortest path to minimize number of transformations
                path = nx.shortest_path(self.graph, input_type, output_type)
                # Filter out the type nodes, keeping only plugin names
                plugin_path = [node for node in path if node in self.plugins]
                paths.append(plugin_path)
            
            # Merge paths to ensure all outputs are produced
            merged_path = []
            for path in paths:
                for plugin in path:
                    if plugin not in merged_path:
                        merged_path.append(plugin)
            return merged_path
        except nx.NetworkXNoPath:
            return None
    
    def build_pipeline(self, input_type: str, output_types: Set[str], pipeline_id: str = "dynamic_pipeline") -> Optional[PipelineDefinition]:
        """Build a pipeline definition that converts from input_type to output_types."""
        path = self.find_path(input_type, output_types)
        if not path:
            return None
        
        # Create pipeline steps
        steps = []
        for i, plugin_name in enumerate(path):
            step = StepConfig(
                name=f"step_{i+1}_{plugin_name}",
                plugin=plugin_name,
                depends_on=[] if i == 0 else [f"step_{i}_{path[i-1]}"],
                fail_on_error=True
            )
            steps.append(step)
        
        # Create pipeline definition
        pipeline = PipelineDefinition(
            id=pipeline_id,
            name=f"Convert {input_type} to {', '.join(output_types)}",
            description=f"Dynamically generated pipeline to convert {input_type} to {', '.join(output_types)}",
            params=[],
            steps=steps
        )
        
        return pipeline
    
    def generate_pipeline_yaml(
        self,
        input_type: str,
        output_types: Set[str],
        pipeline_id: str = "dynamic_pipeline"
    ) -> Optional[str]:
        """Generate a pipeline YAML definition that satisfies the type requirements."""
        path = self.find_path(input_type, output_types)
        if not path:
            return None
            
        # Create pipeline definition
        pipeline = {
            "id": pipeline_id,
            "name": f"Dynamic Pipeline: {input_type} → {', '.join(output_types)}",
            "description": f"Dynamically generated pipeline to transform {input_type} into {', '.join(output_types)}",
            "steps": []
        }
        
        # Add steps in order
        for i, plugin_name in enumerate(path):
            step = {
                "name": f"step_{i+1}_{plugin_name}",
                "plugin": plugin_name,
                "depends_on": []
            }
            
            # Add dependencies based on input requirements
            plugin = self.plugins[plugin_name]
            for prev_plugin_name in path[:i]:
                prev_plugin = self.plugins[prev_plugin_name]
                if prev_plugin.output_types & plugin.input_types:
                    step["depends_on"].append(f"step_{path.index(prev_plugin_name)+1}_{prev_plugin_name}")
            
            pipeline["steps"].append(step)
        
        return yaml.dump(pipeline, sort_keys=False)
    
    def build_plugin_graph(self, input_type: str, target_outputs: Set[str]) -> Optional[Dict[str, Dict[str, type]]]:
        """Build a graph of plugins required to convert from input_type to target_outputs.
        Uses shortest path to find optimal plugin chain."""
        if not target_outputs:
            return None
            
        # Track visited plugins to avoid cycles
        visited = set()
        # Track the graph of required plugins and their dependencies
        graph = {}
        
        def find_shortest_path(current_type: str, target_type: str, path: set = None) -> Optional[List[str]]:
            """Find shortest path of plugins from current_type to target_type."""
            if path is None:
                path = set()
            
            if current_type == target_type:
                return []
            
            shortest = None
            
            # Try each plugin that can take current_type as input
            for plugin_name, plugin_node in self.plugins.items():
                if plugin_name in path:  # Avoid cycles
                    continue
                
                if current_type in plugin_node.input_types:
                    # Try each output type from this plugin
                    for output_type in plugin_node.output_types:
                        new_path = path | {plugin_name}
                        result = find_shortest_path(output_type, target_type, new_path)
                        
                        if result is not None:
                            current_path = [plugin_name] + result
                            if shortest is None or len(current_path) < len(shortest):
                                shortest = current_path
            
            return shortest
        
        # For each target output, find the shortest path from input_type
        all_plugins = set()
        for target in target_outputs:
            path = find_shortest_path(input_type, target)
            if path is None:
                return None  # Can't reach this output
            
            # Build dependencies graph
            for i, plugin_name in enumerate(path):
                if plugin_name not in graph:
                    graph[plugin_name] = {}
                
                # Add dependency to previous plugin in path
                if i > 0:
                    prev_plugin = path[i-1]
                    graph[plugin_name][prev_plugin] = self.plugins[prev_plugin].plugin_class
                
                all_plugins.add(plugin_name)
        
        # Only return plugins that are part of the shortest paths
        return {name: deps for name, deps in graph.items() if name in all_plugins} 