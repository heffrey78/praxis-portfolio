"""E2E tests for finally feature in pipelines.

NOTE: These tests are currently disabled as they require PipelineRunner
which doesn't exist. The finally feature is fully tested in
tests/unit/test_dag_executor_finally.py
"""

import pytest

pytest.skip(
    "E2E tests for finally feature need to be rewritten", allow_module_level=True
)
