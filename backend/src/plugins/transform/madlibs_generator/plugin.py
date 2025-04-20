import logging
from pathlib import Path
from typing import Dict, Any, Optional
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from .types import MadlibsGeneratorInput, MadlibsGeneratorOutput, MadlibsGeneratorConfig

logger = logging.getLogger(__name__)

class MadlibsGeneratorPlugin(PluginBase):
    """Plugin that generates the final Madlibs story."""
    
    name = "madlibs_generator"
    requirements = ["template", "answers"]
    outputs = ["story_text", "story_path"]
    
    def __init__(
        self,
        artifact_manager=None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        self.cfg = MadlibsGeneratorConfig(**config) if config else MadlibsGeneratorConfig()
    
    async def run(self, context: PipelineContext) -> None:
        """Generate the final Madlibs story."""
        try:
            # Create input model
            input_model = MadlibsGeneratorInput(
                template=context["template"],
                answers=context["answers"]
            )
            
            # Generate story by replacing placeholders
            story_text = input_model.template["story"]
            logger.info(f"Original story template: {story_text}")
            logger.info(f"Available answers: {input_model.answers}")
            
            # Replace each placeholder with its answer
            for question, answer in input_model.answers.items():
                placeholder = '{' + question + '}'
                logger.info(f"Replacing placeholder '{placeholder}' with '{answer}'")
                story_text = story_text.replace(placeholder, answer)
            
            # Log the story after replacement
            logger.info(f"Final story after replacements: {story_text}")
            
            # Save story to file
            story_path = Path(context.artifacts_dir) / self.cfg.output_filename
            with open(story_path, "w") as f:
                f.write(story_text)
            
            # Create output model
            output_model = MadlibsGeneratorOutput(
                story_text=story_text,
                story_path=str(story_path)
            )
            
            # Update context with output
            context.update({
                "story_text": output_model.story_text,
                "story_path": output_model.story_path
            })
            
            # Log success
            logger.info(f"Generated story and saved to {output_model.story_path}")
            
            # Display story
            print("\nYour Madlibs Story:")
            print("=" * 50)
            print(output_model.story_text)
            print("=" * 50)
            
        except Exception as e:
            logger.error(f"Error generating story: {str(e)}", exc_info=True)
            raise 