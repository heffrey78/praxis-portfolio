"""Auto-population utilities for registries."""

import importlib
import inspect
import logging
from typing import Any, Callable, Dict

from .guardrail_registry import GuardrailRegistry
from .tool_registry import ToolRegistry

logger = logging.getLogger(__name__)


def populate_tool_registry_from_hardcoded() -> ToolRegistry:
    """
    Populate tool registry from the hardcoded AVAILABLE_TOOLS in the original service.

    This is a migration helper to bridge from the old hardcoded approach
    to the new registry system.
    """
    registry = ToolRegistry()

    # TODO: Import the actual tools from their modules
    # This is a stub - you'll need to import your actual tool functions

    try:
        # Example of how to import tools dynamically
        # Replace these with your actual tool imports

        # from src.services.tools.parse_requirements import parse_requirements
        # registry.register("parse_requirements", parse_requirements)

        # from src.services.tools.check_k0rdent_installation import check_k0rdent_installation
        # registry.register("check_k0rdent_installation", check_k0rdent_installation)

        # For now, we'll create a mapping that you can populate
        tool_mapping: dict[str, str] = {
            # "parse_requirements": "src.services.tools.parse_requirements.parse_requirements",
            # "check_k0rdent_installation": "src.services.tools.check_k0rdent_installation.check_k0rdent_installation",
            # Add more tool mappings here
        }

        for tool_name, module_path in tool_mapping.items():
            try:
                module_name, function_name = module_path.rsplit(".", 1)
                module = importlib.import_module(module_name)
                tool_function = getattr(module, function_name)
                registry.register(tool_name, tool_function)
                logger.info(f"Registered tool: {tool_name}")
            except (ImportError, AttributeError) as e:
                logger.error(f"Failed to register tool '{tool_name}': {e}")

    except Exception as e:
        logger.error(f"Error populating tool registry: {e}")

    return registry


def populate_guardrail_registry_from_hardcoded() -> GuardrailRegistry:
    """
    Populate guardrail registry from the hardcoded AVAILABLE_GUARDRAILS.
    """
    registry = GuardrailRegistry()

    try:
        # TODO: Import the actual guardrails from their modules
        guardrail_mapping: dict[str, str] = {
            # "kubernetes_security_check": "src.services.guardrails.kubernetes_security_check",
            # "deployment_validation_check": "src.services.guardrails.deployment_validation_check",
        }

        for guardrail_name, module_path in guardrail_mapping.items():
            try:
                module_name, function_name = module_path.rsplit(".", 1)
                module = importlib.import_module(module_name)
                guardrail_function = getattr(module, function_name)
                registry.register(guardrail_name, guardrail_function)
                logger.info(f"Registered guardrail: {guardrail_name}")
            except (ImportError, AttributeError) as e:
                logger.error(f"Failed to register guardrail '{guardrail_name}': {e}")

    except Exception as e:
        logger.error(f"Error populating guardrail registry: {e}")

    return registry


def auto_discover_tools(module_path: str) -> Dict[str, Callable[..., Any]]:
    """
    Auto-discover tool functions in a module.

    This looks for functions that could be tools based on naming conventions
    or decorators (to be implemented).
    """
    tools: Dict[str, Callable[..., Any]] = {}

    try:
        module = importlib.import_module(module_path)

        for name, obj in inspect.getmembers(module):
            if inspect.isfunction(obj) and not name.startswith("_") and callable(obj):
                # Simple heuristic: functions not starting with _ could be tools
                tools[name] = obj

    except ImportError as e:
        logger.error(f"Could not import module {module_path}: {e}")

    return tools


def create_populated_registries() -> tuple[ToolRegistry, GuardrailRegistry]:
    """
    Create and return populated registries.

    This is the main function to call when you want pre-populated registries.
    """
    tool_registry = populate_tool_registry_from_hardcoded()
    guardrail_registry = populate_guardrail_registry_from_hardcoded()

    return tool_registry, guardrail_registry


# Migration helper function
def get_legacy_tool_mapping() -> Dict[str, str]:
    """
    Returns the mapping from the original AVAILABLE_TOOLS.

    Use this to see what tools need to be migrated.
    """
    return {
        "parse_requirements": "src.services.tools.parse_requirements.parse_requirements",
        "check_k0rdent_installation": "src.services.tools.check_k0rdent_installation.check_k0rdent_installation",
        "verify_cluster_templates": "src.services.tools.verify_cluster_templates.verify_cluster_templates",
        "validate_credentials": "src.services.tools.validate_credentials.validate_credentials",
        "complete_validation": "src.services.tools.complete_validation.complete_validation",
        "get_provider_options": "src.services.tools.get_provider_options.get_provider_options",
        "set_cluster_name": "src.services.tools.set_cluster_name.set_cluster_name",
        "generate_cluster_config": "src.services.tools.generate_cluster_config.generate_cluster_config",
        "complete_configuration": "src.services.tools.complete_configuration.complete_configuration",
        "get_configuration_summary": "src.services.tools.get_configuration_summary.get_configuration_summary",
        "confirm_deployment": "src.services.tools.confirm_deployment.confirm_deployment",
        "deploy_cluster": "src.services.tools.deploy_cluster.deploy_cluster",
        "check_deployment_status": "src.services.tools.check_deployment_status.check_deployment_status",
        "get_cluster_access": "src.services.tools.get_cluster_access.get_cluster_access",
        "generate_deployment_report": "src.services.tools.generate_deployment_report.generate_deployment_report",
    }


def get_legacy_guardrail_mapping() -> Dict[str, str]:
    """
    Returns the mapping from the original AVAILABLE_GUARDRAILS.
    """
    return {
        "kubernetes_security_check": "src.services.guardrails.kubernetes_security_check",
        "deployment_validation_check": "src.services.guardrails.deployment_validation_check",
    }
