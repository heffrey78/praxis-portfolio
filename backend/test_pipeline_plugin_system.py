#!/usr/bin/env python3
"""Test script for the pipeline plugin system."""

import sys
import os
import logging
from pathlib import Path

# Add the src directory to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_plugin_type_system():
    """Test the plugin type system functionality."""
    try:
        # Test import of plugin types
        from src.core.plugin_types import PluginType
        logger.info(f"✓ Successfully imported PluginType enum: {list(PluginType)}")
        
        # Test import of pipeline plugin
        from src.core.pipeline_plugin import PipelinePlugin
        logger.info("✓ Successfully imported PipelinePlugin class")
        
        # Test import of pipeline plugin factory
        from src.core.pipeline_plugin_factory import PipelinePluginFactory
        logger.info("✓ Successfully imported PipelinePluginFactory class")
        
        return True
        
    except Exception as e:
        logger.error(f"✗ Failed to import plugin type system components: {e}")
        return False

def test_dependency_container_initialization():
    """Test that the dependency container initializes with pipeline plugins."""
    try:
        from src.core.dependency_container import DependencyContainer
        
        logger.info("Initializing dependency container...")
        container = DependencyContainer()
        
        # Check that pipeline plugin factory was created
        factory = container.get_pipeline_plugin_factory()
        logger.info("✓ Pipeline plugin factory initialized successfully")
        
        # Check that step registry exists
        step_registry = container.get_step_registry()
        logger.info("✓ Step registry initialized successfully")
        
        # Check pipeline registry
        pipeline_registry = container.get_pipeline_registry()
        all_pipelines = pipeline_registry.get_all()
        logger.info(f"✓ Found {len(all_pipelines)} pipeline definitions")
        
        for pipeline_id in all_pipelines.keys():
            logger.info(f"  - {pipeline_id}")
        
        # Check for pipeline plugins in step registry
        registered_pipeline_plugins = factory.get_registered_pipeline_plugins()
        logger.info(f"✓ Found {len(registered_pipeline_plugins)} registered pipeline plugins")
        
        for plugin_name in registered_pipeline_plugins.keys():
            logger.info(f"  - {plugin_name}")
            
        return True
        
    except Exception as e:
        logger.error(f"✗ Failed to initialize dependency container: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_pipeline_plugin_functionality():
    """Test creating and using a pipeline plugin."""
    try:
        from src.core.dependency_container import DependencyContainer
        from src.core.context import PipelineContext
        
        container = DependencyContainer()
        factory = container.get_pipeline_plugin_factory()
        step_registry = container.get_step_registry()
        
        # Get a pipeline plugin if any exist
        registered_plugins = factory.get_registered_pipeline_plugins()
        if not registered_plugins:
            logger.warning("No pipeline plugins found to test")
            return True
            
        # Test the first available pipeline plugin
        plugin_name = list(registered_plugins.keys())[0]
        logger.info(f"Testing pipeline plugin: {plugin_name}")
        
        # Check if the plugin is properly registered
        if step_registry.hasPlugin(plugin_name):
            logger.info(f"✓ Plugin {plugin_name} is properly registered in step registry")
            
            # Get plugin info
            pipeline_def = factory.get_pipeline_definition_for_plugin(plugin_name)
            if pipeline_def:
                logger.info(f"✓ Retrieved pipeline definition for {plugin_name}: {pipeline_def.name}")
                logger.info(f"  Description: {pipeline_def.description}")
                logger.info(f"  Parameters: {[p.name for p in pipeline_def.params]}")
                logger.info(f"  Steps: {[s.name for s in pipeline_def.steps]}")
        else:
            logger.error(f"✗ Plugin {plugin_name} not found in step registry")
            return False
            
        return True
        
    except Exception as e:
        logger.error(f"✗ Failed to test pipeline plugin functionality: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests."""
    logger.info("=" * 60)
    logger.info("Testing Pipeline Plugin System")
    logger.info("=" * 60)
    
    tests = [
        ("Plugin Type System Imports", test_plugin_type_system),
        ("Dependency Container Initialization", test_dependency_container_initialization),
        ("Pipeline Plugin Functionality", test_pipeline_plugin_functionality),
    ]
    
    results = []
    for test_name, test_func in tests:
        logger.info(f"\n--- Running: {test_name} ---")
        success = test_func()
        results.append((test_name, success))
        logger.info(f"Result: {'PASS' if success else 'FAIL'}")
    
    logger.info("\n" + "=" * 60)
    logger.info("Test Summary")
    logger.info("=" * 60)
    
    all_passed = True
    for test_name, success in results:
        status = "PASS" if success else "FAIL"
        logger.info(f"{test_name}: {status}")
        if not success:
            all_passed = False
    
    logger.info("=" * 60)
    if all_passed:
        logger.info("🎉 All tests passed!")
        return 0
    else:
        logger.error("❌ Some tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 