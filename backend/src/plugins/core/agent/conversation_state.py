"""Conversation state tracking and completion detection for agent interactions."""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class ConversationState:
    """Tracks the state of an agent conversation."""

    turn_count: int = 0
    tool_call_attempts: int = 0
    start_time: datetime = field(default_factory=datetime.now)
    collected_info: Dict[str, Any] = field(default_factory=dict)
    last_user_message: Optional[str] = None
    last_agent_message: Optional[str] = None
    completion_criteria: Optional[Dict[str, Any]] = None

    def update_from_message(self, message: Dict[str, Any]) -> None:
        """Update state based on a conversation message."""
        role = message.get("role", "")
        content = message.get("content", "")

        if role == "user":
            self.turn_count += 1
            self.last_user_message = content
            logger.debug(f"Turn {self.turn_count}: User said: {content[:100]}...")

        elif role == "assistant":
            self.last_agent_message = content

        elif role == "tool_call":
            self.tool_call_attempts += 1
            tool_name = message.get("tool_name", "unknown")
            logger.info(f"🔧 Tool call attempt #{self.tool_call_attempts}: {tool_name}")

    def should_force_tool_choice(self, force_after_turns: int = 5) -> bool:
        """Determine if we should force the agent to use a tool."""
        should_force = (
            self.turn_count >= force_after_turns and self.tool_call_attempts == 0
        )
        if should_force:
            logger.warning(
                f"Forcing tool choice after {self.turn_count} turns with no tool calls"
            )
        return should_force

    def get_state_summary(self) -> str:
        """Get a summary of the current conversation state."""
        duration = (datetime.now(timezone.utc) - self.start_time).total_seconds()
        return (
            f"[Turn {self.turn_count} | "
            f"Duration: {duration:.1f}s | "
            f"Tool calls: {self.tool_call_attempts}]"
        )

    def inject_into_prompt(self, prompt: str) -> str:
        """Inject state awareness into the agent prompt."""
        state_injection = f"\n\n{self.get_state_summary()}"

        if self.should_force_tool_choice():
            state_injection += (
                "\n⚠️ IMPORTANT: You have been conversing for several turns. "
                "If you have collected the required information, you MUST call "
                "the resume_pipeline tool NOW to continue the workflow."
            )

        return prompt + state_injection


class CompletionEvaluator:
    """Evaluates whether a conversation meets completion criteria."""

    def __init__(
        self, criteria: Dict[str, Any], llm_client: Optional[Any] = None
    ) -> None:
        """Initialize the evaluator.

        Args:
            criteria: Completion criteria configuration
            llm_client: Optional LLM client for complex evaluations
        """
        self.criteria = criteria
        self.llm_client = llm_client
        self.enabled = criteria.get("enabled", True)
        self.check_after_turn = criteria.get("check_after_turn", 3)

    async def should_check(self, state: ConversationState) -> bool:
        """Determine if we should check completion criteria."""
        return (
            self.enabled
            and state.turn_count >= self.check_after_turn
            and state.tool_call_attempts == 0  # Only check if no tools called
        )

    async def is_complete(
        self, conversation_history: List[Dict[str, Any]], state: ConversationState
    ) -> Tuple[bool, str]:
        """Evaluate if the conversation meets completion criteria.

        Returns:
            Tuple of (is_complete, reason)
        """
        if not await self.should_check(state):
            return False, "Not ready to check"

        logger.info("🔍 Evaluating completion criteria...")

        # Simple pattern-based checks first
        if self._check_patterns(conversation_history, state):
            return True, "Pattern-based criteria met"

        # LLM-based evaluation if configured
        if self.llm_client and self.criteria.get("use_llm_evaluation", False):
            return await self._llm_evaluation(conversation_history, state)

        return False, "Criteria not met"

    def _check_patterns(
        self, history: List[Dict[str, Any]], state: ConversationState
    ) -> bool:
        """Check for simple completion patterns."""
        patterns = self.criteria.get("patterns", [])

        for pattern in patterns:
            if pattern["type"] == "keywords_in_last_message":
                keywords = pattern["keywords"]
                if state.last_agent_message and any(
                    kw.lower() in state.last_agent_message.lower() for kw in keywords
                ):
                    logger.info("✓ Found completion keyword in agent message")
                    return True

            elif pattern["type"] == "conversation_stalled":
                max_stall_turns = pattern.get("max_turns", 2)
                # Check if last N messages are very short or repetitive
                recent_messages = [
                    m
                    for m in history[-max_stall_turns * 2 :]
                    if m.get("role") in ["user", "assistant"]
                ]
                if len(recent_messages) >= max_stall_turns * 2:
                    avg_length = sum(
                        len(m.get("content", "")) for m in recent_messages
                    ) / len(recent_messages)
                    if avg_length < 20:  # Very short messages
                        logger.info("✓ Conversation appears stalled")
                        return True

        return False

    async def _llm_evaluation(
        self, history: List[Dict[str, Any]], state: ConversationState
    ) -> Tuple[bool, str]:
        """Use LLM to evaluate completion based on required schema."""
        if not self.llm_client:
            return False, "No LLM client configured"

        required_schema = self.criteria.get("required_fields_schema", {})
        if not required_schema:
            return False, "No required fields schema defined"

        # Build conversation transcript
        transcript = self._build_transcript(history)

        # Create evaluation prompt
        eval_prompt = f"""Analyze the following conversation to determine if all required information has been collected.

Required fields:
{json.dumps(required_schema, indent=2)}

Conversation:
{transcript}

For each required field, determine if the user has provided that information anywhere in the conversation.
Respond with a JSON object containing:
- "complete": boolean indicating if ALL required fields have been provided
- "missing_fields": array of field names that are still missing
- "collected_data": object containing the actual values extracted from the conversation

Be lenient in your interpretation - if the user has provided information that satisfies the requirement,
even if not in the exact format, consider it complete."""

        try:
            # Make LLM call for evaluation
            response = await self.llm_client.chat.completions.create(
                model="gpt-4.1-nano",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a conversation analyzer that extracts information based on schemas.",
                    },
                    {"role": "user", "content": eval_prompt},
                ],
                response_format={"type": "json_object"},
            )

            result = json.loads(response.choices[0].message.content)
            is_complete = result.get("complete", False)
            missing_fields = result.get("missing_fields", [])

            if is_complete:
                # Store collected data in state
                state.collected_info = result.get("collected_data", {})
                return True, "All required fields collected"
            return False, f"Missing fields: {', '.join(missing_fields)}"

        except Exception as e:
            logger.error(f"LLM evaluation failed: {e}")
            return False, f"Evaluation error: {str(e)}"

    def _build_transcript(self, history: List[Dict[str, Any]]) -> str:
        """Build a readable transcript from conversation history."""
        lines = []
        for msg in history:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if role in ["user", "assistant"]:
                lines.append(f"{role.upper()}: {content}")
        return "\n".join(lines)


class ConversationManager:
    """Manages conversation state and completion detection."""

    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the conversation manager."""
        self.config = config
        self.state = ConversationState(completion_criteria=config.get("completion", {}))

        # Initialize completion evaluator if configured
        criteria = config.get("completion", {}).get("criteria_based", {})
        self.evaluator = CompletionEvaluator(criteria) if criteria else None

        # Tool-based completion config
        self.tool_config = config.get("completion", {}).get(
            "tool_based",
            {"enabled": True, "force_after_turns": 5, "hints_enabled": True},
        )

    def update(self, message: Dict[str, Any]) -> None:
        """Update conversation state with new message."""
        self.state.update_from_message(message)

    def should_inject_hints(self) -> bool:
        """Check if we should inject hints into the conversation."""
        return self.tool_config.get(
            "hints_enabled", True
        ) and self.state.should_force_tool_choice(
            self.tool_config.get("force_after_turns", 5)
        )

    async def check_completion(self, history: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """Check if conversation should be completed."""
        if not self.evaluator:
            return False, "No evaluator configured"

        return await self.evaluator.is_complete(history, self.state)

    def get_enhanced_prompt(self, base_prompt: str) -> str:
        """Enhance prompt with state information if needed."""
        if self.should_inject_hints():
            return self.state.inject_into_prompt(base_prompt)
        return base_prompt
