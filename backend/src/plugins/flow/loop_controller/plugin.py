import logging
from typing import Dict, Any, Optional
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from .types import LoopControllerInput, LoopControllerOutput, LoopControllerConfig

logger = logging.getLogger(__name__)

class LoopControllerPlugin(PluginBase):
    """Plugin for controlling loop execution in pipelines."""
    
    name = "loop_controller"
    requirements = []  # No strict requirements to allow initialization
    outputs = ["loop_completed", "loop_iterations"]
    
    def __init__(
        self,
        artifact_manager=None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = LoopControllerConfig(**config) if config else LoopControllerConfig(
            condition="has_more_questions",  # Default condition
            max_iterations=100  # Default max iterations
        )
        logger.info(f"Initialized LoopControllerPlugin with condition: {self.cfg.condition}, max_iterations: {self.cfg.max_iterations}")
    
    async def run(self, context: PipelineContext) -> None:
        """Run the loop controller plugin.
        
        This plugin manages loop execution by:
        1. Evaluating the loop condition
        2. Tracking iteration count
        3. Managing loop variables
        4. Determining when to exit the loop
        """
        try:
            # Log available context keys
            context_keys = list(context.__dict__.keys()) if hasattr(context, "__dict__") else ["<context keys not accessible>"]
            logger.info(f"LoopControllerPlugin.run() started with context keys: {', '.join(context_keys)}")
            
            # Get or initialize loop state
            loop_state = context.get("loop_state", {})
            iterations = loop_state.get("iterations", 0)
            variables = loop_state.get("variables", {})
            
            # Check if there are more questions
            remaining = context.get("remaining_questions", 0)
            current_question = context.get("current_question")
            has_more_questions = remaining > 0 and current_question is not None
            
            logger.info(f"Loop state - iterations: {iterations}, remaining: {remaining}, current_question: {current_question}")
            logger.info(f"Has more questions: {has_more_questions}")
            
            # Check if we're running as part of a loop_config
            # This helps with debugging
            if context.get("_current_step") == "question_loop":
                logger.info("Running as part of loop_config in DAG executor")
            
            # Create input model
            input_model = LoopControllerInput(
                condition=self.cfg.condition,
                max_iterations=self.cfg.max_iterations,
                variables=variables,
                current_question=current_question,
                remaining_questions=remaining,
                has_more_questions=has_more_questions
            )
            
            # Evaluate condition
            loop_completed = self._evaluate_condition(input_model)
            logger.info(f"Evaluated condition '{input_model.condition}': loop_completed={loop_completed}")
            
            # Create output model
            output_model = LoopControllerOutput(
                loop_completed=loop_completed,
                loop_iterations=iterations + 1,
                variables=input_model.variables
            )
            
            # Update context with output
            context.update({
                "loop_completed": output_model.loop_completed,
                "loop_iterations": output_model.loop_iterations,
                "loop_state": {
                    "iterations": output_model.loop_iterations,
                    "variables": output_model.variables
                }
            })
            
            logger.info(
                f"Loop iteration {output_model.loop_iterations} - "
                f"has_more_questions: {has_more_questions}, "
                f"completed: {output_model.loop_completed}, "
                f"remaining: {remaining}"
            )
            
        except Exception as e:
            logger.error(f"Error in loop controller: {str(e)}", exc_info=True)
            raise
    
    def _evaluate_condition(self, input_model: LoopControllerInput) -> bool:
        """Evaluate the loop condition.
        
        Args:
            input_model: The input model containing condition and variables
            
        Returns:
            bool: True if the loop should STOP, False to continue
        """
        # Simple condition evaluation for now
        # Could be extended to support more complex conditions
        if input_model.condition == "has_more_questions":
            # Return True (completed) when we have no more questions
            # This means the loop should stop when we have no more questions
            result = not input_model.has_more_questions
            logger.info(f"Evaluating 'has_more_questions' condition: has_more_questions={input_model.has_more_questions}, result={result}")
            return result
        elif input_model.condition == "not_completed":
            result = input_model.variables.get("loop_completed", False)
            logger.info(f"Evaluating 'not_completed' condition: loop_completed={input_model.variables.get('loop_completed', False)}, result={result}")
            return result
        else:
            # Default to stopping the loop for unknown conditions
            logger.warning(f"Unknown loop condition: {input_model.condition}")
            return True 