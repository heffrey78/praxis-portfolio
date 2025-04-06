from typing import Dict, Any, Optional, Type
import logging
import json
from pathlib import Path
import asyncio

from .context import PipelineContext
from .artifact_manager import ArtifactManager
from .plugin_discovery import PluginDiscovery
from .providers.base import ServiceRegistry
from ..plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)

class PluginExecutor:
    """Executes individual plugins with CLI parameters.
    
    This class leverages existing components:
    - PluginDiscovery for plugin management
    - PipelineContext for data and artifact handling
    - ArtifactManager for artifact storage
    - ServiceRegistry for AI providers
    
    It provides a simplified interface for running individual plugins
    from the CLI, handling parameter validation, file loading, and
    artifact management.
    """
    
    def __init__(self):
        """Initialize the executor with plugin discovery."""
        plugins_dir = Path(__file__).parent.parent / "plugins"
        self.discovery = PluginDiscovery(plugins_dir)
        self.plugins = self.discovery.discover_plugins()
        
        # Initialize service registry
        self.service_registry = ServiceRegistry()
        config_path = Path(__file__).parent.parent / "config" / "providers.yaml"
        if config_path.exists():
            self.service_registry.load_config(str(config_path))
    
    def get_plugin_info(self, plugin_name: str) -> Dict[str, Any]:
        """Get information about a plugin's requirements and outputs."""
        if plugin_name not in self.plugins:
            raise ValueError(f"Plugin '{plugin_name}' not found")
            
        plugin_class = self.plugins[plugin_name]
        return {
            "name": plugin_name,
            "requirements": plugin_class.requirements,
            "outputs": plugin_class.outputs,
            "input_types": list(plugin_class.INPUT_TYPES),
            "output_types": list(plugin_class.OUTPUT_TYPES),
            "type_descriptions": plugin_class.TYPE_DESCRIPTIONS
        }
    
    def _create_context(self, params: Dict[str, Any], artifacts_dir: str) -> PipelineContext:
        """Create a PipelineContext with the provided parameters."""
        # Create artifacts directory and convert to Path
        artifacts_dir_path = Path(artifacts_dir)
        artifacts_dir_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize context with artifact manager
        artifact_manager = ArtifactManager(artifacts_dir_path)
        context = PipelineContext(
            task_id="plugin_run",  # Use a fixed task_id for plugin runs
            artifact_manager=artifact_manager
        )
        
        # Update context with parameters
        context.update(params)
        
        # Configure AI provider if available
        try:
            provider = self.service_registry.get_chat_provider()
            context.set_provider(provider)
        except Exception as e:
            logger.warning(f"Failed to configure AI provider: {e}")
        
        return context
    
    def _load_file_content(self, file_path: str) -> str:
        """Load content from a file path."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            raise ValueError(f"Failed to read file {file_path}: {e}")
    
    def _process_parameters(self, plugin_class: Type[PluginBase], params: Dict[str, Any]) -> Dict[str, Any]:
        """Process and validate input parameters for the plugin."""
        processed = {}
        
        # Handle plugins with alternative input requirements
        self._handle_alternative_requirements(plugin_class, params)
        
        # Check all required parameters are present
        for req in plugin_class.requirements:
            if req not in params:
                raise ValueError(f"Missing required parameter: {req}")
            
            value = params[req]
            
            # Handle file loading for text-based inputs
            if isinstance(value, str):
                if value.startswith('@'):
                    file_path = value[1:]  # Remove @ prefix
                    if req in ('text', 'transcript', 'content'):  # Common text inputs
                        processed[req] = self._load_file_content(file_path)
                    else:
                        # Convert file paths to Path objects
                        processed[req] = Path(file_path)
                elif req.endswith('_path') or req.endswith('_dir'):
                    # Convert any parameter ending with _path or _dir to Path objects
                    processed[req] = Path(value)
                else:
                    processed[req] = value
            else:
                processed[req] = value
        
        return processed
    
    def _handle_alternative_requirements(self, plugin_class: Type[PluginBase], params: Dict[str, Any]) -> None:
        """Handle plugins that accept alternative input parameter names.
        
        This checks if a plugin has defined alternative input parameters through:
        1. A get_requirements() class method that returns all acceptable input fields
        2. An _accepted_inputs class attribute listing acceptable input fields
        
        If a match is found in the params that isn't in the primary requirements,
        it will be mapped to the primary requirement.
        
        Args:
            plugin_class: The plugin class to check
            params: Dictionary of input parameters
        """
        # Skip if all requirements are already present
        if all(req in params for req in plugin_class.requirements):
            return
            
        # Get alternative requirements through the get_requirements method
        if hasattr(plugin_class, 'get_requirements') and callable(getattr(plugin_class, 'get_requirements')):
            all_possible_reqs = set(plugin_class.get_requirements())
            primary_reqs = set(plugin_class.requirements)
            
            # Find parameters that match alternative requirements but not primary ones
            alt_params = all_possible_reqs.intersection(set(params.keys())) - primary_reqs
            
            # If we found alternative parameters, map them to primary requirements
            if alt_params:
                for primary_req in plugin_class.requirements:
                    if primary_req not in params:  # Only map if primary requirement is missing
                        alt_param = list(alt_params)[0]
                        params[primary_req] = params[alt_param]
                        logger.debug(f"Mapped alternative parameter '{alt_param}' to '{primary_req}'")
                        break
                        
        # Try checking _accepted_inputs attribute as fallback
        elif hasattr(plugin_class, '_accepted_inputs'):
            all_possible_reqs = set(plugin_class._accepted_inputs)
            primary_reqs = set(plugin_class.requirements)
            
            # Find parameters that match alternative requirements but not primary ones
            alt_params = all_possible_reqs.intersection(set(params.keys())) - primary_reqs
            
            # If we found alternative parameters, map them to primary requirements
            if alt_params:
                for primary_req in plugin_class.requirements:
                    if primary_req not in params:  # Only map if primary requirement is missing
                        alt_param = list(alt_params)[0]
                        params[primary_req] = params[alt_param]
                        logger.debug(f"Mapped alternative parameter '{alt_param}' to '{primary_req}'")
                        break
    
    async def execute_plugin(
        self,
        plugin_name: str,
        params: Dict[str, Any],
        artifacts_dir: str,
        config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Execute a single plugin with the provided parameters.
        
        Args:
            plugin_name: Name of the plugin to execute
            params: Dictionary of input parameters
            artifacts_dir: Directory for plugin artifacts
            config: Optional plugin configuration
            
        Returns:
            Dictionary containing plugin outputs
        """
        if plugin_name not in self.plugins:
            raise ValueError(f"Plugin '{plugin_name}' not found")
        
        plugin_class = self.plugins[plugin_name]
        
        try:
            # Process and validate parameters
            processed_params = self._process_parameters(plugin_class, params)
            
            # Create context
            context = self._create_context(processed_params, artifacts_dir)
            
            # Initialize and run plugin
            plugin = plugin_class(
                artifact_manager=context.artifact_manager,
                config=config
            )
            
            logger.info(f"Executing plugin {plugin_name}")
            await plugin.run(context)
            
            # Extract outputs
            outputs = {key: context[key] for key in plugin_class.outputs if key in context}
            
            # Save outputs summary
            await context.save_artifact(
                "outputs.json",
                json.dumps(outputs, indent=2)
            )
            
            return outputs
            
        except Exception as e:
            logger.error(f"Failed to execute plugin {plugin_name}: {e}")
            raise 