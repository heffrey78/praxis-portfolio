"""Dialogue Testing Framework for Agent Conversations.

This framework provides automated testing capabilities for multi-turn agent conversations,
including tool calling verification, completion detection, and conversation flow testing.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List

logger = logging.getLogger(__name__)


@dataclass
class DialogueTurn:
    """Represents a single turn in a dialogue test."""

    user_input: str
    expected_agent_actions: List[str] = field(
        default_factory=list
    )  # e.g., ["call:resume_pipeline", "collect:email"]
    expected_keywords: List[str] = field(
        default_factory=list
    )  # Keywords that should appear in response
    forbidden_keywords: List[str] = field(
        default_factory=list
    )  # Keywords that shouldn't appear
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DialogueScenario:
    """A complete test scenario for agent dialogue."""

    name: str
    description: str
    agent_config: Dict[str, Any]
    turns: List[DialogueTurn]
    expected_outcome: Dict[str, Any]
    max_duration_seconds: float = 60.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TestResult:
    """Result of a dialogue test."""

    scenario_name: str
    success: bool
    duration_seconds: float
    actual_turns: int
    expected_turns: int
    tool_calls: List[Dict[str, Any]]
    collected_data: Dict[str, Any]
    errors: List[str]
    transcript: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class DialogueTestRunner:
    """Runs automated dialogue tests against agents."""

    def __init__(self, agent_service_factory: Callable[[Dict[str, Any]], Any]) -> None:
        """Initialize test runner.

        Args:
            agent_service_factory: Function that creates agent service given config name
        """
        self.agent_service_factory = agent_service_factory
        self.test_results: List[TestResult] = []

    async def run_scenario(self, scenario: DialogueScenario) -> TestResult:
        """Run a single test scenario.

        Args:
            scenario: The dialogue scenario to test

        Returns:
            Test result with details
        """
        start_time = datetime.now(timezone.utc)
        errors = []
        tool_calls = []
        collected_data: Dict[str, Any] = {}
        transcript_lines = []
        turn_idx = -1  # Initialize to -1 so if no turns run, we know

        try:
            # Create agent service
            agent_service = self.agent_service_factory(scenario.agent_config)

            # Create session
            session_id = f"test-{scenario.name}-{start_time.timestamp()}"

            # Run dialogue turns
            for turn_idx, turn in enumerate(scenario.turns):
                logger.info(
                    f"Running turn {turn_idx + 1}/{len(scenario.turns)}: {turn.user_input}"
                )

                # Send user input
                transcript_lines.append(f"USER: {turn.user_input}")

                try:
                    response = await agent_service.run_conversation(
                        session_id=session_id,
                        user_message=turn.user_input,
                        stream=False,
                    )

                    # Extract response text
                    response_text = self._extract_response_text(response)
                    transcript_lines.append(f"AGENT: {response_text}")

                    # Check expected keywords
                    for keyword in turn.expected_keywords:
                        if keyword.lower() not in response_text.lower():
                            errors.append(
                                f"Turn {turn_idx + 1}: Expected keyword '{keyword}' not found"
                            )

                    # Check forbidden keywords
                    for keyword in turn.forbidden_keywords:
                        if keyword.lower() in response_text.lower():
                            errors.append(
                                f"Turn {turn_idx + 1}: Forbidden keyword '{keyword}' found"
                            )

                    # Check for tool calls
                    detected_tools = self._detect_tool_calls(response)
                    tool_calls.extend(detected_tools)

                    # Check expected actions
                    for action in turn.expected_agent_actions:
                        if action.startswith("call:"):
                            tool_name = action.split(":", 1)[1]
                            if not any(
                                t.get("name") == tool_name for t in detected_tools
                            ):
                                errors.append(
                                    f"Turn {turn_idx + 1}: Expected tool call '{tool_name}' not found"
                                )

                except Exception as e:
                    # Check if it's PipelineResumeException
                    if e.__class__.__name__ == "PipelineResumeException":
                        logger.info("Pipeline resume detected via exception")
                        collected_data = getattr(e, "collected_data", {})
                        tool_calls.append(
                            {
                                "name": "resume_pipeline",
                                "turn": turn_idx + 1,
                                "data": collected_data,
                            }
                        )
                        # Extract collected data from agent
                        if (
                            hasattr(agent_service, "_agent_service")
                            and agent_service._agent_service
                        ):
                            try:
                                # Get conversation history
                                conv_history = await agent_service._agent_service.history_manager.get_conversation(
                                    session_id
                                )
                                # Parse last agent message for collected data
                                for msg in reversed(conv_history):
                                    if msg.get("role") == "assistant":
                                        content = msg.get("content", "")
                                        # Extract data from content
                                        import re

                                        for field in [
                                            "name",
                                            "email",
                                            "address",
                                            "birth_date",
                                        ]:
                                            pattern = rf"{field}[:\s]+([^\n,]+)"
                                            match = re.search(
                                                pattern, content, re.IGNORECASE
                                            )
                                            if match:
                                                collected_data[field] = match.group(
                                                    1
                                                ).strip()
                                        break
                            except Exception as parse_error:
                                # Failed to parse collector output - continue without collected data
                                logger.debug(
                                    f"Failed to parse collector output: {parse_error}"
                                )
                        break
                    errors.append(f"Turn {turn_idx + 1}: Exception: {str(e)}")
                    logger.error(f"Error in turn {turn_idx + 1}", exc_info=True)

            # Check expected outcome
            outcome_errors = self._verify_outcome(
                scenario.expected_outcome,
                {
                    "tool_calls": tool_calls,
                    "collected_data": collected_data,
                    "turns_completed": turn_idx + 1,
                },
            )
            errors.extend(outcome_errors)

            # Calculate duration
            duration = (datetime.now(timezone.utc) - start_time).total_seconds()

            # Create result
            return TestResult(
                scenario_name=scenario.name,
                success=len(errors) == 0,
                duration_seconds=duration,
                actual_turns=turn_idx + 1,
                expected_turns=len(scenario.turns),
                tool_calls=tool_calls,
                collected_data=collected_data,
                errors=errors,
                transcript="\n".join(transcript_lines),
                metadata={
                    "scenario_description": scenario.description,
                    "timeout": duration > scenario.max_duration_seconds,
                },
            )

        except Exception as e:
            errors.append(f"Fatal error: {str(e)}")
            logger.error(f"Fatal error in scenario {scenario.name}", exc_info=True)

            return TestResult(
                scenario_name=scenario.name,
                success=False,
                duration_seconds=(
                    datetime.now(timezone.utc) - start_time
                ).total_seconds(),
                actual_turns=0,
                expected_turns=len(scenario.turns),
                tool_calls=tool_calls,
                collected_data=collected_data,
                errors=errors,
                transcript="\n".join(transcript_lines),
                metadata={"fatal_error": str(e)},
            )

    def _extract_response_text(self, response: Any) -> str:
        """Extract text from agent response."""
        if isinstance(response, dict):
            return response.get("content", str(response))
        return str(response)

    def _detect_tool_calls(self, response: Any) -> List[Dict[str, Any]]:
        """Detect tool calls in response."""
        tool_calls = []

        # Check for tool calls in response structure
        if isinstance(response, dict):
            # Direct tool_calls field
            if response.get("tool_calls"):
                tool_calls = response["tool_calls"]

            # Check in messages
            if response.get("messages"):
                for msg in response["messages"]:
                    if isinstance(msg, dict):
                        # Check for function_call type
                        if msg.get("type") == "function_call":
                            tool_calls.append(
                                {
                                    "name": msg.get("name", "unknown"),
                                    "arguments": msg.get("arguments", {}),
                                }
                            )
                        # Check for tool_calls array
                        elif msg.get("tool_calls"):
                            for tc in msg["tool_calls"]:
                                tool_calls.append(
                                    {
                                        "name": tc.get("function", {}).get(
                                            "name", "unknown"
                                        ),
                                        "arguments": tc.get("function", {}).get(
                                            "arguments", {}
                                        ),
                                    }
                                )

        return tool_calls

    def _verify_outcome(
        self, expected: Dict[str, Any], actual: Dict[str, Any]
    ) -> List[str]:
        """Verify expected outcome matches actual."""
        errors = []

        # Check tool calls
        if "required_tools" in expected:
            for tool in expected["required_tools"]:
                if not any(t.get("name") == tool for t in actual.get("tool_calls", [])):
                    errors.append(f"Required tool '{tool}' was not called")

        # Check collected data
        if "required_fields" in expected:
            collected = actual.get("collected_data", {})
            for field in expected["required_fields"]:
                if field not in collected:
                    errors.append(f"Required field '{field}' not collected")

        # Check completion
        if expected.get("should_complete", False) and not any(
            t.get("name") == "resume_pipeline" for t in actual.get("tool_calls", [])
        ):
            errors.append(
                "Expected conversation to complete but resume_pipeline not called"
            )

        return errors

    async def run_scenarios(self, scenarios: List[DialogueScenario]) -> Dict[str, Any]:
        """Run multiple test scenarios.

        Args:
            scenarios: List of scenarios to test

        Returns:
            Summary of test results
        """
        self.test_results = []

        for scenario in scenarios:
            logger.info(f"\n{'='*60}")
            logger.info(f"Running scenario: {scenario.name}")
            logger.info(f"Description: {scenario.description}")
            logger.info(f"{'='*60}")

            result = await self.run_scenario(scenario)
            self.test_results.append(result)

            # Log result
            if result.success:
                logger.info(f"✅ PASSED: {scenario.name}")
            else:
                logger.error(f"❌ FAILED: {scenario.name}")
                for error in result.errors:
                    logger.error(f"  - {error}")

        # Generate summary
        total = len(self.test_results)
        passed = sum(1 for r in self.test_results if r.success)

        summary = {
            "total_scenarios": total,
            "passed": passed,
            "failed": total - passed,
            "success_rate": passed / total if total > 0 else 0,
            "results": self.test_results,
        }

        return summary

    def save_results(self, filepath: Path) -> None:
        """Save test results to file."""
        results_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "results": [
                {
                    "scenario_name": r.scenario_name,
                    "success": r.success,
                    "duration_seconds": r.duration_seconds,
                    "actual_turns": r.actual_turns,
                    "expected_turns": r.expected_turns,
                    "tool_calls": r.tool_calls,
                    "collected_data": r.collected_data,
                    "errors": r.errors,
                    "transcript": r.transcript,
                    "metadata": r.metadata,
                }
                for r in self.test_results
            ],
        }

        with Path(filepath).open("w") as f:
            json.dump(results_data, f, indent=2)

        logger.info(f"Test results saved to {filepath}")


# Example test scenarios
def create_example_scenarios() -> List[DialogueScenario]:
    """Create example test scenarios."""
    scenarios = []

    # Scenario 1: Simple data collection with tool calling
    scenarios.append(
        DialogueScenario(
            name="simple_data_collection",
            description="Test basic data collection and resume_pipeline tool calling",
            agent_config={"name": "pii-qa"},
            turns=[
                DialogueTurn(
                    user_input="Hello!",
                    expected_keywords=["name", "help", "collect"],
                    forbidden_keywords=["error", "sorry"],
                ),
                DialogueTurn(
                    user_input="My name is John Smith",
                    expected_keywords=["email", "address"],
                    expected_agent_actions=[],
                ),
                DialogueTurn(
                    user_input="john@example.com",
                    expected_keywords=["address"],
                    expected_agent_actions=[],
                ),
                DialogueTurn(
                    user_input="123 Main St, Anytown USA",
                    expected_keywords=["birth", "date"],
                    expected_agent_actions=[],
                ),
                DialogueTurn(
                    user_input="January 15, 1990",
                    expected_agent_actions=[
                        "call:extract_personal_data",
                        "call:resume_pipeline",
                    ],
                ),
            ],
            expected_outcome={
                "required_tools": ["resume_pipeline"],
                "required_fields": ["name", "email", "address", "birth_date"],
                "should_complete": True,
            },
        )
    )

    # Scenario 2: Early completion test
    scenarios.append(
        DialogueScenario(
            name="early_completion",
            description="Test if agent properly waits for all data before completing",
            agent_config={"name": "pii-qa"},
            turns=[
                DialogueTurn(
                    user_input="Hi, I'm Jane Doe",
                    expected_keywords=["email"],
                    forbidden_keywords=["resume", "complete"],
                ),
                DialogueTurn(
                    user_input="Actually, I need to go. Goodbye!",
                    expected_keywords=["email", "need", "information"],
                    forbidden_keywords=[""],
                    expected_agent_actions=[],  # Should NOT call resume_pipeline yet
                ),
            ],
            expected_outcome={
                "required_tools": [],  # Should not complete prematurely
                "should_complete": False,
            },
        )
    )

    return scenarios
