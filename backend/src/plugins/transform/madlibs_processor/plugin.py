import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from .types import MadlibsProcessorInput, MadlibsProcessorOutput, MadlibsProcessorConfig

logger = logging.getLogger(__name__)

class MadlibsProcessorPlugin(PluginBase):
    """Plugin that processes Madlibs templates and user responses."""
    
    name = "madlibs_processor"
    requirements = []
    outputs = ["template", "remaining_questions", "current_question", "answers", "question_index", "total_questions"]
    
    def __init__(
        self,
        artifact_manager=None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = MadlibsProcessorConfig(**config) if config else None
    
    async def run(self, context: PipelineContext) -> None:
        """Run the Madlibs processor."""
        try:
            # Create input model
            input_model = MadlibsProcessorInput(
                template_path=context["template_path"],
                current_question=context.get("current_question"),
                user_response=context.get("user_response"),
                answers=context.get("answers", {})
            )
            
            # Load template if not already loaded
            if "template" not in context:
                with open(input_model.template_path, "r") as f:
                    context["template"] = json.load(f)
            
            # Process based on whether we have a user response
            if input_model.user_response is not None and input_model.current_question:
                # Store the answer
                input_model.answers[input_model.current_question] = input_model.user_response
                
                # Update remaining questions
                template = context["template"]
                all_questions = set(template.get("questions", []))
                answered_questions = set(input_model.answers.keys())
                remaining = all_questions - answered_questions
                
                # Create output model
                output_model = MadlibsProcessorOutput(
                    remaining_questions=len(remaining),
                    current_question=next(iter(remaining)) if remaining else None,
                    answers=input_model.answers,
                    question_index=context.get("question_index", 0) + 1,
                    total_questions=context.get("total_questions", len(all_questions))
                )
                
                logger.info(f"Processed answer for '{input_model.current_question}': {input_model.user_response}")
                logger.info(f"Remaining questions: {output_model.remaining_questions}")
            else:
                # Initialize first question if not set
                if not input_model.current_question:
                    template = context["template"]
                    questions = template.get("questions", [])
                    if questions:
                        # Create output model for initialization
                        output_model = MadlibsProcessorOutput(
                            remaining_questions=len(questions),
                            current_question=questions[0],
                            answers=input_model.answers,
                            question_index=0,
                            total_questions=len(questions)
                        )
                        
                        logger.info(f"Initialized with first question: {output_model.current_question}")
                        logger.info(f"Total questions: {output_model.total_questions}")
                    else:
                        logger.warning("No questions found in template")
                        raise ValueError("No questions found in template")
                else:
                    # No user response but we have a current question
                    output_model = MadlibsProcessorOutput(
                        remaining_questions=context.get("remaining_questions", 0),
                        current_question=input_model.current_question,
                        answers=input_model.answers,
                        question_index=context.get("question_index", 0),
                        total_questions=context.get("total_questions", 0)
                    )
            
            # Update context with output
            context.update({
                "remaining_questions": output_model.remaining_questions,
                "current_question": output_model.current_question,
                "answers": output_model.answers,
                "question_index": output_model.question_index,
                "total_questions": output_model.total_questions
            })
            
            # --- Add: Explicitly set the loop condition key ---
            context["has_more_questions"] = output_model.remaining_questions > 0
            logger.info(f"Set context['has_more_questions'] = {context['has_more_questions']}")
            # --- End Add ---
            
        except Exception as e:
            logger.error(f"Error in Madlibs processor: {str(e)}", exc_info=True)
            raise 