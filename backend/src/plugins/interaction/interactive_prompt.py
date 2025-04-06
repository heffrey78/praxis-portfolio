from typing import Dict, Any, Optional
import logging
import asyncio
from prompt_toolkit.shortcuts import prompt
from prompt_toolkit.patch_stdout import patch_stdout
from prompt_toolkit import PromptSession
from prompt_toolkit.styles import Style
from prompt_toolkit.formatted_text import HTML
from prompt_toolkit.shortcuts import message_dialog, yes_no_dialog
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.completion import WordCompleter
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext

logger = logging.getLogger(__name__)

class InteractivePromptPlugin(PluginBase):
    """Enhanced interactive prompt plugin with rich terminal features."""
    
    name = "interactive_prompt"
    requirements = ["current_question"]
    outputs = ["user_response"]
    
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
        
    async def run(self, context: PipelineContext) -> None:
        """Run the interactive prompt."""
        try:
            # Get configuration
            prompt_template = self.get_config("prompt", "Please enter a {current_question}: ")
            current_question = context["current_question"]
            total_questions = context.get("total_questions", 0)
            current_index = context.get("question_index", 0) + 1
            
            # Format prompt with progress
            progress = f"[{current_index}/{total_questions}] " if total_questions > 0 else ""
            prompt = f"{progress}{prompt_template.format(current_question=current_question)}"
            
            # Get previous answers for review
            answers = context.get("answers", {})
            
            # Create key bindings
            kb = KeyBindings()
            kb.add('c-r')(lambda _: self._show_review_dialog(answers))
            kb.add('c-h')(lambda _: self._show_help_dialog())
            
            # Create word completer from previous answers
            completer = WordCompleter(list(answers.values()))
            
            # Get user input
            user_input = await self._get_user_input(
                prompt,
                completer=completer,
                key_bindings=kb
            )
            
            # Update context with response
            context["user_response"] = user_input
            
            # Show review dialog
            if await self._show_review_dialog(answers):
                # Allow editing previous answers
                await self._handle_answer_editing(context)
                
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
            result = await self.session.prompt_async(
                HTML(f'<prompt>{prompt}</prompt>'),
                style=self.style,
                completer=completer,
                key_bindings=key_bindings
            )
            return result.strip()
        except KeyboardInterrupt:
            logger.info("Input cancelled by user")
            raise
    
    async def _show_review_dialog(self, answers: Dict[str, str]) -> bool:
        """Show dialog to review answers."""
        if not answers:
            return False
            
        # Format answers for display
        answer_text = "\n".join(
            f"{i+1}. {q}: {a}"
            for i, (q, a) in enumerate(answers.items())
        )
        
        return await yes_no_dialog(
            title="Review Answers",
            text=f"Current answers:\n\n{answer_text}\n\nWould you like to edit any answers?",
            yes_text="Yes",
            no_text="No"
        ).run_async()
    
    async def _show_help_dialog(self) -> None:
        """Show help dialog with keyboard shortcuts."""
        help_text = """
Keyboard Shortcuts:
------------------
Ctrl+R: Review current answers
Ctrl+H: Show this help dialog
Ctrl+C: Cancel input
"""
        await message_dialog(
            title="Help",
            text=help_text,
            ok_text="OK"
        ).run_async()
    
    async def _handle_answer_editing(self, context: PipelineContext) -> None:
        """Handle editing of previous answers."""
        answers = context.get("answers", {})
        if not answers:
            return
            
        # Show answer selection dialog
        answer_list = list(answers.items())
        answer_text = "\n".join(
            f"{i+1}. {q}: {a}"
            for i, (q, a) in enumerate(answer_list)
        )
        
        # Get answer to edit
        while True:
            try:
                index = int(await self.session.prompt_async(
                    HTML(f"<prompt>Enter the number of the answer to edit (1-{len(answers)}): </prompt>"),
                    style=self.style
                )) - 1
                
                if 0 <= index < len(answers):
                    question, old_answer = answer_list[index]
                    new_answer = await self.session.prompt_async(
                        HTML(f"<prompt>Enter new answer for '{question}': </prompt>"),
                        style=self.style,
                        default=old_answer
                    )
                    
                    # Update answer
                    answers[question] = new_answer.strip()
                    context["answers"] = answers
                    
                    # Ask if user wants to edit another answer
                    if not await yes_no_dialog(
                        title="Edit Another?",
                        text="Would you like to edit another answer?",
                        yes_text="Yes",
                        no_text="No"
                    ).run_async():
                        break
                else:
                    logger.warning("Invalid answer number")
            except ValueError:
                logger.warning("Please enter a valid number")
            except KeyboardInterrupt:
                break 