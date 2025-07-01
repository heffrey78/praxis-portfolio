"""Agent conversation simulator for testing."""

from typing import List, Optional


class AgentConversationSimulator:
    """Simulates user inputs for testing agent conversations."""

    def __init__(self, responses: List[str]) -> None:
        """Initialize with list of responses.

        Args:
            responses: List of user responses to provide in order
        """
        self.responses = responses
        self.current_index = 0

    def get_next_input(self, prompt: str = "") -> Optional[str]:
        """Get the next simulated user input.

        Args:
            prompt: The prompt to display (ignored in simulation)

        Returns:
            Next response or None if exhausted
        """
        if self.current_index < len(self.responses):
            response = self.responses[self.current_index]
            self.current_index += 1
            print(f"[Simulated User]: {response}")
            return response
        return None

    def reset(self) -> None:
        """Reset to beginning of responses."""
        self.current_index = 0
