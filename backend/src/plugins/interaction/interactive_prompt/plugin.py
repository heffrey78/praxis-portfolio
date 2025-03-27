import logging
from typing import Dict, Any, Optional, Type
from prompt_toolkit import PromptSession
from prompt_toolkit.styles import Style
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.shortcuts import message_dialog, yes_no_dialog
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.completion import WordCompleter
from src.plugins.plugin_base import PluginBase, BaseModel
from src.core.context import PipelineContext
from .types import InteractivePromptInput, InteractivePromptOutput, InteractivePromptConfig

logger = logging.getLogger(__name__)

class InteractivePromptPlugin(PluginBase):
    """Enhanced interactive prompt plugin with rich terminal features."""
    
    name = "interactive_prompt"
    requirements = ["current_question"]
    outputs = ["user_response"]
    
    # Pydantic models
    InputModel = InteractivePromptInput
    OutputModel = InteractivePromptOutput
    ConfigModel = InteractivePromptConfig
    
    def __init__(
        self,
        artifact_manager=None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        self.session = PromptSession()
        self.style = Style.from_dict({
            'prompt': 'ansicyan bold',
            'question': 'ansiyellow',
            'progress': 'ansigreen',
            'error': 'ansired',
            'help': 'ansiblue'
        })
        logger.info(f"Initialized InteractivePromptPlugin with config: {config}")
        
    async def run(self, context: PipelineContext) -> None:
        """Run the interactive prompt."""
        try:
            # Log context keys
            context_keys = list(context.__dict__.keys()) if hasattr(context, "__dict__") else ["<context keys not accessible>"]
            logger.info(f"InteractivePromptPlugin.run() started with context keys: {', '.join(context_keys)}")
            
            # Log important context values
            logger.info(f"Context values - current_question: {context.get('current_question')}, " +
                         f"question_index: {context.get('question_index')}, " +
                         f"total_questions: {context.get('total_questions')}")
            
            # Create input model
            input_model = InteractivePromptInput(
                current_question=context["current_question"],
                prompt=self.get_config("prompt", "Please enter a {current_question}: "),
                question_index=context.get("question_index", 0),
                total_questions=context.get("total_questions", 0),
                answers=context.get("answers", {})
            )
            
            # Format prompt with progress
            current_index = input_model.question_index + 1
            progress = f"[{current_index}/{input_model.total_questions}] " if input_model.total_questions > 0 else ""
            prompt = f"{progress}{input_model.prompt.format(current_question=input_model.current_question)}"
            
            logger.info(f"Formatted prompt: '{prompt}'")
            logger.info("About to request user input...")
            
            # Create key bindings
            kb = KeyBindings()
            kb.add('c-h')(lambda _: self._show_help_dialog())
            
            # Create word completer from previous answers
            completer = WordCompleter(list(input_model.answers.values()))
            
            # Get user input
            user_input = await self._get_user_input(
                prompt,
                completer=completer,
                key_bindings=kb
            )
            
            logger.info(f"Received user input: '{user_input}'")
            
            # Create output model
            output_model = InteractivePromptOutput(
                user_response=user_input
            )
            
            # Update context with response
            context["user_response"] = output_model.user_response
            logger.info(f"Updated context with user_response: '{output_model.user_response}'")
                
        except Exception as e:
            logger.error(f"Error in interactive prompt: {str(e)}", exc_info=True)
            raise
    
    async def _get_user_input(
        self,
        prompt: str,
        completer=None,
        key_bindings=None
    ) -> str:
        """Get user input with rich formatting."""
        try:
            logger.info("Starting prompt_async to get user input")
            result = await self.session.prompt_async(
                HTML(f'<prompt>{prompt}</prompt>'),
                style=self.style,
                completer=completer,
                key_bindings=key_bindings
            )
            logger.info(f"prompt_async completed with result: '{result}'")
            return result.strip()
        except KeyboardInterrupt:
            logger.info("Input cancelled by user via KeyboardInterrupt")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during prompt_async: {str(e)}", exc_info=True)
            raise
    
    async def _show_help_dialog(self) -> None:
        """Show help dialog with keyboard shortcuts."""
        help_text = """
Keyboard Shortcuts:
------------------
Ctrl+H: Show this help dialog
Ctrl+C: Cancel input
"""
        await message_dialog(
            title="Help",
            text=help_text,
            ok_text="OK"
        ).run_async() 