from typing import Dict, Any, Optional
import logging
from dataclasses import dataclass, field
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

@dataclass
class LoopState:
    """State information for a loop."""
    iterations: int = 0
    completed: bool = False
    variables: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.variables is None:
            self.variables = {}

class LoopControllerPlugin(PluginBase):
    """Plugin that controls loop execution in a pipeline."""
    
    requirements = ["loop_state"]  # Will be created if not present
    outputs = ["loop_completed", "loop_iterations"]
    name: str = "loop_controller"
    
    async def run(self, context: PipelineContext) -> None:
        """Run the loop controller logic."""
        # Initialize loop state if not present
        if "loop_state" not in context:
            context["loop_state"] = LoopState()
        
        # Get loop configuration
        condition_name = self.get_config("condition")
        max_iterations = self.get_config("max_iterations", 100)
        
        # Check loop completion condition
        condition_met = await self._evaluate_condition(condition_name, context)
        iterations = context["loop_state"].iterations
        
        if condition_met or iterations >= max_iterations:
            # Loop completed
            context["loop_state"].completed = True
            context["loop_completed"] = True
            context["loop_iterations"] = iterations
            logger.info(f"Loop '{self.name}' completed after {iterations} iterations")
        else:
            # Loop continues
            context["loop_state"].iterations += 1
            context["loop_completed"] = False
            logger.info(f"Loop '{self.name}' continuing with iteration {iterations + 1}")
    
    async def _evaluate_condition(self, condition_name: str, context: PipelineContext) -> bool:
        """Evaluate the loop condition."""
        # This could call a condition registry or evaluate expressions
        if condition_name == "has_more_questions":
            # Example implementation
            return context.get("remaining_questions", 0) <= 0
        
        # Default - prevent infinite loops
        return True 