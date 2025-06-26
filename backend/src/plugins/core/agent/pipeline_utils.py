"""Pipeline-specific utilities for agent plugin."""

from typing import Optional


def inject_resume_instructions(
    system_prompt: str, task_id: str, postfix: Optional[str] = None
) -> str:
    """Inject resume instructions into agent system prompt when running in pipeline context.

    Args:
        system_prompt: Original system prompt
        task_id: Current pipeline task ID
        postfix: Optional custom postfix

    Returns:
        Modified system prompt with resume instructions
    """
    default_postfix = f"""

IMPORTANT: You are running within a pipeline context (Task ID: {task_id}).

When you have collected ALL required information:
1. USE the data_extractor tool to process the data - do not just describe it
2. USE the resume_pipeline tool to continue the pipeline - do not just mention it

You MUST actually invoke these tools using function calling, not just write about them.

Example: After collecting all info, you should:
- Call data_extractor(text="collected information here")
- Call resume_pipeline(collected_data=extracted_data)

Do NOT wait for user confirmation. As soon as you have all required data, USE the tools.
"""

    # Use custom postfix if provided, otherwise use default
    instructions = postfix or default_postfix

    return system_prompt + instructions
