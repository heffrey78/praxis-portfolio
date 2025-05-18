import inspect
import pytest
from typing import Dict, Any, Optional, List
from pydantic import BaseModel

from src.core.step_registry import StepRegistry
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.dependency_container import DependencyContainer
from src.core.legacy_plugin_adapter import LegacyPluginAdapter


@pytest.fixture
def step_registry():
    """Get the step registry with all plugins registered."""
    container = DependencyContainer()
    return container.get_step_registry()


def test_plugin_signatures(step_registry: StepRegistry):
    """
    Test that all plugins have correct signatures based on their type.
    
    Rules:
    1. Modern plugins with InputModel MUST use: run(inputs: InputModel, context: PipelineContext)
    2. Legacy plugins and LegacyPluginAdapter should use: run(context: PipelineContext)
    
    Legacy plugins with dynamically created InputModel attributes are considered special cases
    and are checked separately in test_plugin_signature_compatibility.
    """
    # Get all registered plugin IDs
    plugin_ids = list(step_registry._plugin_info.keys())
    
    # Track issues for reporting
    signature_issues = []
    
    # Identify modern plugins by examining their file structure
    # These plugins are expected to follow modern patterns
    known_modern_plugins = {
        'condition_if', 'interactive_prompt', 'web_scrape', 'audio_extract', 
        'audio_transcribe', 'code_structure', 'content_qa', 'content_summarize',
        'data_extractor', 'vector_store', 'log_view'
    }
    
    # Check each plugin
    for plugin_id in plugin_ids:
        # Get the plugin class
        plugin_class = step_registry.get_plugin_class(plugin_id)
        
        # Skip if None (shouldn't happen)
        if plugin_class is None:
            signature_issues.append(f"Plugin {plugin_id} not found in registry")
            continue
            
        # Check if plugin has InputModel or input attribute
        has_input_model = hasattr(plugin_class, 'InputModel') or hasattr(plugin_class, 'input')
        
        # Get the input model if it exists
        input_model = None
        if has_input_model:
            input_model = getattr(plugin_class, 'InputModel', None) or getattr(plugin_class, 'input', None)
        
        # Get the run method signature
        run_method = plugin_class.run
        run_signature = inspect.signature(run_method)
        parameters = list(run_signature.parameters.keys())
        
        # Remove 'self' from parameters if present (depends on how inspect.signature is implemented)
        if len(parameters) > 0 and parameters[0] == 'self':
            parameters = parameters[1:]
        
        # Check if it's a LegacyPluginAdapter
        is_legacy_adapter = hasattr(plugin_class, 'is_legacy_adapter') and getattr(plugin_class, 'is_legacy_adapter', False)
        
        # LegacyPluginAdapter should have run([self,] context) signature
        if is_legacy_adapter:
            if len(parameters) != 1 or parameters[0] != 'context':
                signature_issues.append(
                    f"LegacyPluginAdapter {plugin_id} has incorrect signature: {parameters}. "
                    f"Expected: ['context']"
                )
        
        # Modern plugins (identified by name) MUST use modern signature
        elif plugin_id in known_modern_plugins:
            if len(parameters) != 2 or parameters[0] != 'inputs' or parameters[1] != 'context':
                signature_issues.append(
                    f"Modern plugin {plugin_id} has incorrect signature: {parameters}. "
                    f"Must use: ['inputs', 'context']"
                )
        
        # All other plugins should use legacy signature
        else:
            # Legacy plugins should only have context parameter after self
            if len(parameters) != 1 or parameters[0] != 'context':
                signature_issues.append(
                    f"Legacy plugin {plugin_id} has incorrect signature: {parameters}. "
                    f"Expected: ['context']"
                )
    
    # Report all issues at once for better debugging
    if signature_issues:
        for issue in signature_issues:
            print(issue)
        
        # Fail the test if there are any issues
        assert not signature_issues, f"Found {len(signature_issues)} plugin signature issues"


def test_plugin_signature_recommendations(step_registry: StepRegistry):
    """
    This test identifies plugins that could be improved to follow best practices.
    It doesn't fail but prints recommendations for better code organization.
    
    - Plugins with InputModel should ideally use run(inputs, context) signature
    - Modern plugins should consistently use type annotations for parameters
    """
    # Get all registered plugin IDs
    plugin_ids = list(step_registry._plugin_info.keys())
    
    # Track recommendations
    recommendations = []
    
    # Check each plugin
    for plugin_id in plugin_ids:
        # Get the plugin class
        plugin_class = step_registry.get_plugin_class(plugin_id)
        
        # Skip if None (shouldn't happen)
        if plugin_class is None:
            continue
            
        # Skip LegacyPluginAdapter instances
        if hasattr(plugin_class, 'is_legacy_adapter') and getattr(plugin_class, 'is_legacy_adapter', False):
            continue
        
        # Check if plugin has InputModel or input attribute
        has_input_model = hasattr(plugin_class, 'InputModel') or hasattr(plugin_class, 'input')
        
        # Skip plugins without InputModel
        if not has_input_model:
            continue
        
        # Get the input model
        input_model = getattr(plugin_class, 'InputModel', None) or getattr(plugin_class, 'input', None)
        
        # Skip if input_model is None (shouldn't happen if has_input_model is True)
        if input_model is None:
            continue
        
        # Get the run method signature
        run_method = plugin_class.run
        run_signature = inspect.signature(run_method)
        parameters = list(run_signature.parameters.keys())
        
        # Remove 'self' from parameters if present
        if len(parameters) > 0 and parameters[0] == 'self':
            parameters = parameters[1:]
        
        # Check if the run method has 'inputs' parameter
        if 'inputs' not in parameters:
            recommendations.append(
                f"Plugin {plugin_id} has InputModel ({input_model.__name__}) but uses legacy signature. "
                f"Consider updating to run(inputs: {input_model.__name__}, context: PipelineContext) "
                f"for better type checking and code clarity."
            )
        
        # If it has 'inputs' parameter, check if annotations are proper
        elif 'inputs' in run_signature.parameters:
            inputs_param = run_signature.parameters['inputs']
            if inputs_param.annotation == inspect.Parameter.empty:
                recommendations.append(
                    f"Plugin {plugin_id} is missing type annotation for 'inputs' parameter. "
                    f"Consider adding: inputs: {input_model.__name__}"
                )
            elif inputs_param.annotation != input_model:
                recommendations.append(
                    f"Plugin {plugin_id} has mismatched InputModel ({input_model.__name__}) and "
                    f"run method inputs parameter annotation ({inputs_param.annotation.__name__}). "
                    f"These should match for type safety."
                )
    
    # Print recommendations but don't fail the test
    if recommendations:
        print("\nRECOMMENDATIONS FOR PLUGIN SIGNATURE IMPROVEMENTS:")
        for recommendation in recommendations:
            print(f"- {recommendation}")
        
        print(f"\nFound {len(recommendations)} plugins that could be improved.")
    else:
        print("\nGreat job! All plugins with InputModel use recommended modern signatures.")


def test_plugin_signature_compatibility(step_registry: StepRegistry):
    """
    Test that plugins with InputModel have compatible run methods.
    
    Rules:
    1. If a plugin has an InputModel defined, its run method must match one of the valid patterns:
       - Modern pattern: run(self, inputs: InputModel, context: PipelineContext)
       - Legacy pattern: run(self, context: PipelineContext)
    
    2. For plugins using the modern signature, the inputs parameter type annotation 
       must match the InputModel class.
    
    3. LegacyPluginAdapter instances are skipped from checking.
    """
    # Get all registered plugin IDs
    plugin_ids = list(step_registry._plugin_info.keys())
    
    # Lists to track different issues
    # 1. True legacy plugins that have InputModel=None but has_input_model=True
    dynamically_created_models = []
    
    # 2. Modern plugins with incorrect signatures (real issues we want to fix)
    modern_plugin_issues = []
    
    # Check each plugin
    for plugin_id in plugin_ids:
        # Get the plugin class
        plugin_class = step_registry.get_plugin_class(plugin_id)
        
        # Skip if None (shouldn't happen)
        if plugin_class is None:
            modern_plugin_issues.append(f"Plugin {plugin_id} not found in registry")
            continue
        
        # Skip LegacyPluginAdapter instances
        if hasattr(plugin_class, 'is_legacy_adapter') and getattr(plugin_class, 'is_legacy_adapter', False):
            continue
            
        # Check if plugin has InputModel or input attribute
        has_input_model = hasattr(plugin_class, 'InputModel') or hasattr(plugin_class, 'input')
        
        # Skip plugins without InputModel attribute
        if not has_input_model:
            continue
        
        # Get the input model
        input_model = getattr(plugin_class, 'InputModel', None) or getattr(plugin_class, 'input', None)
        
        # Check if this is a legacy plugin with dynamically created input model (usually None)
        if input_model is None:
            dynamically_created_models.append(
                f"Plugin {plugin_id} has has_input_model=True but input_model is None. This is usually a legacy plugin with dynamic model creation."
            )
            continue
        
        # Get the run method signature
        run_method = plugin_class.run
        run_signature = inspect.signature(run_method)
        parameters = list(run_signature.parameters.keys())
        
        # Remove 'self' from parameters if present
        if len(parameters) > 0 and parameters[0] == 'self':
            parameters = parameters[1:]
        
        # Check signature pattern
        if len(parameters) == 1 and parameters[0] == 'context':
            # Legacy signature pattern: This is allowed but not ideal
            continue
        elif len(parameters) == 2 and parameters[0] == 'inputs' and parameters[1] == 'context':
            # Modern signature pattern: Check type annotation matches
            inputs_param = run_signature.parameters['inputs']
            if inputs_param.annotation != inspect.Parameter.empty:
                if inputs_param.annotation != input_model:
                    modern_plugin_issues.append(
                        f"Plugin {plugin_id} has mismatched InputModel ({input_model.__name__}) and "
                        f"run method inputs parameter annotation ({inputs_param.annotation.__name__})"
                    )
            else:
                modern_plugin_issues.append(
                    f"Plugin {plugin_id} uses modern signature but is missing type annotation for 'inputs' parameter"
                )
        else:
            # Invalid signature pattern
            modern_plugin_issues.append(
                f"Plugin {plugin_id} with InputModel has invalid signature: {parameters}. "
                f"Expected either ['inputs', 'context'] or ['context']"
            )
    
    # Print diagnostics about dynamically created models (but don't fail for these)
    if dynamically_created_models:
        print("\nLEGACY PLUGINS WITH DYNAMIC MODEL CREATION (not errors):")
        for msg in dynamically_created_models:
            print(f"- {msg}")
    
    # Report actual issues and fail the test if there are any
    if modern_plugin_issues:
        print("\nMODERN PLUGIN SIGNATURE ISSUES:")
        for issue in modern_plugin_issues:
            print(f"- {issue}")
        
        # Fail the test if there are any issues with modern plugins
        assert not modern_plugin_issues, f"Found {len(modern_plugin_issues)} plugin signature issues that need to be fixed" 