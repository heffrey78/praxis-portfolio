"""Plugin testing framework for Praxis.

This module provides comprehensive testing utilities for plugin developers,
including test cases, fixtures, performance testing, and compatibility testing.
"""

from .plugin_test_framework import (
    PluginCompatibilityTester,
    PluginPerformanceTester,
    PluginTestCase,
    PluginTestFixtures,
    create_plugin_test_suite,
)
from .plugin_test_runner import PluginTestGenerator, PluginTestRunner

__all__ = [
    "PluginTestCase",
    "PluginTestFixtures",
    "PluginPerformanceTester",
    "PluginCompatibilityTester",
    "create_plugin_test_suite",
    "PluginTestRunner",
    "PluginTestGenerator",
]
