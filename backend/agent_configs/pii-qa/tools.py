"""Tools for the PII QA agent."""

from typing import Any, Dict

from agents.run_context import RunContextWrapper
from agents.tool import function_tool


@function_tool
async def data_extractor(
    ctx: RunContextWrapper[Any],
    collected_data: Dict[str, Any],
) -> str:
    """Extract and format collected PII data.

    Args:
        ctx: The run context (provided by the agent framework)
        collected_data: Dictionary containing collected personal information
            Expected keys: name, email, address, birth_date, etc.

    Returns:
        Confirmation message with extracted data summary
    """
    # Format the collected data
    summary_parts = []

    if "name" in collected_data:
        summary_parts.append(f"Name: {collected_data['name']}")
    if "email" in collected_data:
        summary_parts.append(f"Email: {collected_data['email']}")
    if "address" in collected_data:
        summary_parts.append(f"Address: {collected_data['address']}")
    if "birth_date" in collected_data:
        summary_parts.append(f"Birth Date: {collected_data['birth_date']}")

    if summary_parts:
        summary = "\n".join(summary_parts)
        return f"Successfully extracted the following information:\n{summary}"
    return "No data was provided to extract."
