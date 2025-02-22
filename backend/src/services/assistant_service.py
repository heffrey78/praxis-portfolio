from typing import Iterator, List, Literal
from agno.agent.agent import Agent
from agno.run.response import RunResponse
from agno.models.message import Message
from agno.models.openai.chat import OpenAIChat
from src.models.chat import Message

system_message = """
You are a helpful assistant.
"""


class AssistantService:
    def __init__(self):
        self.agent = Agent(
            model=OpenAIChat(id="gpt-4o-mini"),
            markdown=False,
            debug_mode=True,
            telemetry=False,
            tools=[],
            system_message=system_message,
            add_datetime_to_instructions=True,
        )

    def run_conversation(
        self,
        messages: List[Message] = [],
        stream: Literal[True] | Literal[False] = False,
    ) -> RunResponse | Iterator[RunResponse]:
        # convert our messages to phi messages
        messages = [
            Message(role=msg.role, content=msg.content) for msg in messages
        ]

        return self.agent.run(messages=messages, stream=stream)
