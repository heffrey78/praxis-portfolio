"""Interactive pipeline executor that supports agent conversations."""

import asyncio
import json
import logging
import traceback
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from openai.types.beta.threads import TextContentBlock

from src.cli.pipeline_event_handler import CLIPipelineEventHandler
from src.core.async_context import async_context
from src.core.dependency_container import DependencyContainer
from src.core.errors import PipelineSuspendedException
from src.core.event_loop_manager import AsyncTaskManager
from src.core.execution_context import ExecutionContext, create_execution_context
from src.core.pipeline_definition import PipelineDefinition
from src.core.pipeline_events import (
    AgentInteractionEvent,
    EventType,
    PipelineEvent,
    PipelineEventBus,
)
from src.plugins.core.agent.conversation_state import ConversationManager
from src.services.agent_service import AgentService

if TYPE_CHECKING:
    from src.core.async_context import AsyncExecutionContext

logger = logging.getLogger(__name__)


def _configure_interactive_logging() -> None:
    """Configure logging for interactive pipeline execution."""
    # Suppress DAG executor warnings and errors
    dag_logger = logging.getLogger("src.core.dag_executor")
    dag_logger.setLevel(logging.CRITICAL)

    # Suppress orchestrator errors for suspended pipelines
    orch_logger = logging.getLogger("src.core.orchestrator")
    orch_logger.setLevel(logging.CRITICAL)

    # Suppress agent factory warnings about missing tools
    factory_logger = logging.getLogger("src.services.agent_factory")
    factory_logger.setLevel(logging.ERROR)


class InteractivePipelineExecutor:
    """Pipeline executor with interactive agent support."""

    def __init__(self, container: DependencyContainer) -> None:
        self.container = container
        self.event_bus = PipelineEventBus()
        self.cli_handler = CLIPipelineEventHandler()
        self.event_bus.register_handler("cli", self.cli_handler)
        self._task_manager = AsyncTaskManager()
        self._async_context: Optional["AsyncExecutionContext"] = None

        # Configure logging for interactive execution
        _configure_interactive_logging()

    async def execute(
        self,
        pipeline: PipelineDefinition,
        params: Dict[str, str],
        quiet: bool = False,
        verbose: bool = False,
    ) -> Tuple[bool, str]:
        """Execute pipeline with interactive support."""
        async with async_context(f"Pipeline-{pipeline.id}") as ctx:
            self._async_context = ctx

            # Register error handler
            ctx.add_error_handler(self._handle_pipeline_error)

            orchestrator = self.container.get_orchestrator()
            task_manager = self.container.get_task_manager()
            artifact_manager = self.container.get_artifact_manager()

            # Register resources for cleanup
            await ctx.register_resource(orchestrator)
            await ctx.register_resource(artifact_manager)

            # Create task
            task_id = task_manager.create_task(pipeline.id, params)

            # Create context
            context = create_execution_context(
                task_id=task_id,
                container=self.container,
            )
            # Add params to extras
            for key, value in params.items():
                context[key] = value

            # Send pipeline started event
            await self.event_bus.publish(
                PipelineEvent(
                    type=EventType.PIPELINE_STARTED,
                    pipeline_id=pipeline.id,
                    task_id=task_id,
                    timestamp=datetime.now(timezone.utc).timestamp(),
                    data={"pipeline_name": pipeline.name},
                )
            )

            try:
                # Run pipeline with suspension handling
                await self._run_with_suspension_handling(
                    orchestrator, pipeline, context, task_id
                )

                # Success
                await self.event_bus.publish(
                    PipelineEvent(
                        type=EventType.PIPELINE_COMPLETED,
                        pipeline_id=pipeline.id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        data={"artifacts": []},  # TODO: collect artifacts
                    )
                )
                return True, ""

            except Exception as e:
                # Failure - include full traceback in debug mode
                error_message = str(e)
                error_data = {"error": error_message}

                # Add full traceback if debug logging is enabled
                if logger.isEnabledFor(logging.DEBUG):
                    tb = traceback.format_exc()
                    error_data["traceback"] = tb
                    logger.debug(f"Full traceback:\n{tb}")

                await self.event_bus.publish(
                    PipelineEvent(
                        type=EventType.PIPELINE_FAILED,
                        pipeline_id=pipeline.id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        data=error_data,
                    )
                )
                return False, error_message
            finally:
                self._async_context = None

    async def _handle_pipeline_error(self, error: Exception) -> None:
        """Handle pipeline errors with proper logging.

        Args:
            error: The exception that occurred
        """
        logger.error(f"Pipeline error: {error}", exc_info=error)

        # Additional error handling could go here
        # For example, sending error events, cleanup, etc.

    async def _run_with_suspension_handling(
        self,
        orchestrator: Any,
        pipeline: PipelineDefinition,
        context: ExecutionContext,
        task_id: str,
    ) -> None:
        """Run pipeline with suspension/resume handling."""
        while True:
            try:
                await orchestrator.run_pipeline(pipeline.id, context)
                break  # Pipeline completed

            except PipelineSuspendedException as e:
                logger.info(f"=== Caught PipelineSuspendedException: {e}")
                # Check if it's an interactive agent suspension
                if await self._is_interactive_agent_suspension(e):
                    logger.info("=== Identified as interactive agent suspension")
                    # Handle agent session
                    resume_data = await self._handle_agent_suspension(
                        e, task_id, context, pipeline.id
                    )
                    logger.info(
                        f"=== Handle agent suspension returned: {resume_data is not None}"
                    )

                    if resume_data:
                        logger.info(f"=== Got resume data: {list(resume_data.keys())}")
                        # Load checkpoint first
                        checkpoint_manager = self.container.get_checkpoint_manager()
                        logger.info(
                            f"Loading checkpoint for task {task_id}, checkpoint_id: {e.checkpoint_id}"
                        )
                        checkpoint = await checkpoint_manager.load_checkpoint(
                            task_id, e.checkpoint_id
                        )
                        if not checkpoint:
                            raise RuntimeError(
                                f"Checkpoint {e.checkpoint_id} not found"
                            ) from e
                        logger.info("Checkpoint loaded successfully")

                        # Resume pipeline with checkpoint object
                        logger.info("Calling orchestrator.resume_from_checkpoint")
                        await orchestrator.resume_from_checkpoint(
                            checkpoint, resume_data
                        )
                        logger.info("Resume from checkpoint completed")
                        continue  # Pipeline continues
                    # User cancelled
                    raise RuntimeError("Pipeline cancelled by user") from e
                # Non-interactive suspension
                raise

    async def _is_interactive_agent_suspension(
        self, suspension: PipelineSuspendedException
    ) -> bool:
        """Check if suspension is for interactive agent."""
        # Check if suspend_info indicates interactive mode
        if hasattr(suspension, "suspend_info") and suspension.suspend_info:
            # Check for any executor flags
            if suspension.suspend_info.get("use_unified_executor"):
                return True
            if suspension.suspend_info.get("use_pipeline_runner"):
                return True
            if suspension.suspend_info.get("executor"):
                return True

        # Fallback to simple check
        for step in suspension.suspended_steps:
            if "agent" in step.lower() or "collect" in step.lower():
                return True
        return False

    async def _run_pipeline_runner_conversation(
        self, session_id: str, user_message: str, stream: bool = False
    ) -> Any:
        """Run conversation using pipeline runner to maintain tool state.

        Args:
            session_id: Session ID
            user_message: User's message
            stream: Whether to stream response

        Returns:
            Agent response
        """
        # This method will be called on the SimpleNamespace wrapper
        # Get the pipeline runner from self
        pipeline_runner = getattr(self, "_pipeline_runner", None)
        if not pipeline_runner:
            raise RuntimeError("Pipeline runner not available")

        # Get the agent
        agents = pipeline_runner.agents
        if not agents:
            raise RuntimeError("No agents available in pipeline runner")

        # Get the first (and usually only) agent
        agent_name = list(agents.keys())[0]
        agent = agents[agent_name]

        logger.info(
            f"Running conversation with agent '{agent_name}' via pipeline runner"
        )
        logger.info(f"Agent has {len(getattr(agent, 'tools', []))} tools")

        # Import necessary modules
        from openai import AsyncOpenAI

        # Create client
        client = AsyncOpenAI()

        # Create or get thread
        thread_id = getattr(self, "_thread_id", None)
        if not thread_id:
            thread = await client.beta.threads.create()
            self._thread_id = thread.id
            thread_id = thread.id

        # Add user message
        await client.beta.threads.messages.create(
            thread_id=thread_id, role="user", content=user_message
        )

        # Run the agent
        run = await client.beta.threads.runs.create(
            thread_id=thread_id, assistant_id=agent.id
        )

        # Wait for completion
        while run.status in ["queued", "in_progress", "requires_action"]:
            await asyncio.sleep(0.5)
            run = await client.beta.threads.runs.retrieve(
                thread_id=thread_id, run_id=run.id
            )

            # Handle tool calls
            if run.status == "requires_action" and run.required_action is not None:
                tool_calls = run.required_action.submit_tool_outputs.tool_calls
                tool_outputs: List[Dict[str, Any]] = []

                for tool_call in tool_calls:
                    logger.info(f"Agent calling tool: {tool_call.function.name}")

                    # Check if it's the resume_pipeline tool
                    if tool_call.function.name == "resume_pipeline":
                        # Parse arguments
                        args = json.loads(tool_call.function.arguments)

                        # Raise the pipeline resume exception
                        from src.plugins.core.agent.pipeline_tools import (
                            PipelineResumeException,
                        )

                        raise PipelineResumeException(
                            collected_data=args.get("collected_data", {})
                        )

                    # For other tools, return empty output
                    tool_outputs.append(
                        {
                            "tool_call_id": tool_call.id,
                            "output": json.dumps({"status": "success"}),
                        }
                    )

                # Submit tool outputs if any
                if tool_outputs:
                    # Use the expected dict format for tool outputs
                    run = await client.beta.threads.runs.submit_tool_outputs(
                        thread_id=thread_id,
                        run_id=run.id,
                        tool_outputs=tool_outputs,  # type: ignore[arg-type]
                    )

        # Get the response
        messages = await client.beta.threads.messages.list(
            thread_id=thread_id, order="desc", limit=1
        )

        if messages.data:
            message = messages.data[0]
            if message.content:
                content_block = message.content[0]
                if isinstance(content_block, TextContentBlock) and hasattr(
                    content_block.text, "value"
                ):
                    return str(content_block.text.value)

        return "No response"

    async def _handle_agent_suspension(
        self,
        suspension: PipelineSuspendedException,
        task_id: str,
        context: ExecutionContext,
        pipeline_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Handle interactive agent suspension."""
        logger.info("=== _handle_agent_suspension called ===")
        # Load checkpoint to get session details
        checkpoint_manager = self.container.get_checkpoint_manager()

        # For now, hardcode values (in production, load from checkpoint)
        session_id = f"session-{task_id}"
        agent_name = "PII QA Agent"
        step_name = (
            suspension.suspended_steps[0] if suspension.suspended_steps else "agent"
        )

        # Get suspend info - first try from exception, then from checkpoint
        suspend_info = getattr(suspension, "suspend_info", {})
        logger.info(f"Initial suspend_info from exception: {suspend_info}")
        logger.info(
            f"Suspension has checkpoint_id: {hasattr(suspension, 'checkpoint_id')}"
        )
        if hasattr(suspension, "checkpoint_id"):
            logger.info(f"Checkpoint ID: {suspension.checkpoint_id}")

        # If no suspend_info on exception, retrieve from checkpoint
        if not suspend_info and hasattr(suspension, "checkpoint_id"):
            logger.info("No suspend_info on exception, retrieving from checkpoint")
            try:
                checkpoint = await checkpoint_manager.load_checkpoint(
                    task_id, suspension.checkpoint_id
                )
                if checkpoint and checkpoint.suspend_data:
                    # Get suspend data for the suspended steps
                    suspended_steps_data = checkpoint.suspend_data.get(
                        "suspended_steps", {}
                    )
                    # Get data for our step
                    if step_name in suspended_steps_data:
                        suspend_info = suspended_steps_data[step_name]
                        logger.info(
                            f"Retrieved suspend_info from checkpoint: {suspend_info}"
                        )
            except Exception as e:
                logger.warning(f"Failed to retrieve suspend_info from checkpoint: {e}")
        use_pipeline_runner = suspend_info.get("use_pipeline_runner", False)
        use_unified_executor = suspend_info.get("use_unified_executor", False)

        # NEW: Handle unified executor mode
        if use_unified_executor:
            return await self._handle_unified_executor_suspension(
                suspend_info, task_id, pipeline_id, step_name, context
            )

        # CRITICAL: For pipeline runner mode, we need to handle the conversation directly
        if use_pipeline_runner:
            logger.info(
                "Pipeline runner mode detected - handling conversation directly"
            )

            # Get the session details
            session_id = suspend_info.get("session_id", f"session-{task_id}")
            agent_name = suspend_info.get("agent_name", "assistant")

            # Start the conversation UI
            event = AgentInteractionEvent(
                type=EventType.STEP_SUSPENDED,
                pipeline_id=pipeline_id,
                task_id=task_id,
                timestamp=datetime.now(timezone.utc).timestamp(),
                session_id=session_id,
                agent_name=agent_name,
                step_name=step_name,
                data={"reason": "Interactive agent session"},
            )

            # Show the UI - create a minimal agent service for the UI
            from pathlib import Path

            minimal_agent_service = AgentService(
                agent_name=agent_name,
                agents_base_path=Path("./agent_configs"),
                history_storage="memory",
                enable_mlflow=False,
            )
            await self.cli_handler.start_interactive_session(
                event, minimal_agent_service
            )

            # Conversation loop - collect messages to send back to plugin
            try:
                while True:
                    input_event = AgentInteractionEvent(
                        type=EventType.USER_INPUT_REQUIRED,
                        pipeline_id=pipeline_id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        session_id=session_id,
                        agent_name=agent_name,
                        step_name=step_name,
                        data={"prompt": "User input"},
                    )

                    user_input = await self.cli_handler.wait_for_user_input(input_event)

                    if user_input == "/cancel":
                        return None

                    # Handle explicit exit commands
                    if user_input.lower() in ["/exit", "/bye"]:
                        logger.info(
                            "User requested pipeline resume with /exit or /bye command"
                        )
                        return {
                            step_name: {
                                "complete": True,
                                "message": "User exited session",
                                "session_id": session_id,
                            }
                        }

                    # For pipeline runner mode, we collect ONE message and resume
                    # The plugin will handle the actual agent execution
                    return {
                        step_name: {"message": user_input, "session_id": session_id}
                    }

            except KeyboardInterrupt:
                return None

        # For non-pipeline-runner mode, create agent service
        agent_service = None
        suspend_info.get("agent_config")

        # Get completion configuration from suspension info
        completion_config = {}
        if hasattr(suspension, "suspend_info") and suspension.suspend_info:
            completion_config = suspension.suspend_info.get("config", {}).get(
                "completion", {}
            )

        # Initialize conversation manager with LLM client for schema evaluation
        llm_client = None
        if completion_config.get("criteria_based", {}).get("use_llm_evaluation"):
            try:
                from openai import AsyncOpenAI

                llm_client = AsyncOpenAI()
            except Exception as e:
                logger.warning(f"Could not create LLM client for evaluation: {e}")

        conversation_config = {"completion": completion_config}
        conversation_manager = ConversationManager(conversation_config)

        # Set LLM client if we have one
        if llm_client and conversation_manager.evaluator:
            conversation_manager.evaluator.llm_client = llm_client

        # Start interactive session
        event = AgentInteractionEvent(
            type=EventType.STEP_SUSPENDED,
            pipeline_id=pipeline_id,
            task_id=task_id,
            timestamp=datetime.now(timezone.utc).timestamp(),
            session_id=session_id,
            agent_name=agent_name,
            step_name=step_name,
            data={"reason": "Interactive agent session required"},
        )

        # agent_service is always created above, so we can use it directly
        if agent_service is None:
            # Fallback to a default agent service if not created
            from pathlib import Path

            agent_service = AgentService(
                agent_name="pii-qa",
                agents_base_path=Path("./agent_configs"),
                history_storage="memory",
                enable_mlflow=False,
            )
        await self.cli_handler.start_interactive_session(event, agent_service)

        # Conversation loop
        conversation_history: List[Dict[str, str]] = []
        try:
            while True:
                # Request user input
                input_event = AgentInteractionEvent(
                    type=EventType.USER_INPUT_REQUIRED,
                    pipeline_id=pipeline_id,
                    task_id=task_id,
                    timestamp=datetime.now(timezone.utc).timestamp(),
                    session_id=session_id,
                    agent_name=agent_name,
                    step_name=step_name,
                    data={},
                )

                user_input = await self.cli_handler.wait_for_user_input(input_event)

                if user_input == "/cancel":
                    return None

                # Handle explicit exit commands
                if user_input.lower() in ["/exit", "/bye"]:
                    logger.info(
                        "User requested pipeline resume with /exit or /bye command"
                    )

                    # Send completion event
                    completion_event = PipelineEvent(
                        type=EventType.STEP_COMPLETED,
                        pipeline_id=pipeline_id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        data={
                            "message": "User exited interactive session - resuming pipeline",
                            "step_name": step_name,
                        },
                    )
                    await self.event_bus.publish(completion_event)

                    # Return resume data with conversation history
                    return {
                        step_name: {
                            "message": "User exited session",
                            "complete": True,
                            "conversation_history": conversation_history,
                            "collected_data": conversation_manager.state.collected_info
                            if conversation_manager
                            else {},
                        }
                    }

                # Send to agent
                response: Any = None
                try:
                    response = await agent_service.run_conversation(
                        session_id=session_id, user_message=user_input, stream=False
                    )
                except Exception as e:
                    # Check if it's a PipelineResumeException
                    if e.__class__.__name__ == "PipelineResumeException":
                        # Pipeline resume requested
                        logger.info("Agent called resume_pipeline tool")
                        # Extract collected data from exception
                        collected_data = getattr(e, "collected_data", {})

                        # Send completion event
                        completion_event = PipelineEvent(
                            type=EventType.STEP_COMPLETED,
                            pipeline_id=pipeline_id,
                            task_id=task_id,
                            timestamp=datetime.now(timezone.utc).timestamp(),
                            data={
                                "message": "Agent completed task and resumed pipeline",
                                "step_name": step_name,
                            },
                        )
                        await self.event_bus.publish(completion_event)

                        # Return resume data
                        return {
                            step_name: {
                                "message": user_input,
                                "complete": True,
                                "collected_data": collected_data,
                            }
                        }
                    # Re-raise other exceptions
                    raise

                # Extract response data
                if response and isinstance(response, dict):
                    message = response.get("content", str(response))
                    metadata = response.get("metadata", {})
                elif response:
                    message = str(response)
                    metadata = {}
                else:
                    message = "No response from agent"
                    metadata = {}

                # Update conversation state
                conversation_manager.update({"role": "assistant", "content": message})
                conversation_history.append({"role": "assistant", "content": message})

                # Send agent message event
                message_event = AgentInteractionEvent(
                    type=EventType.AGENT_MESSAGE,
                    pipeline_id=pipeline_id,
                    task_id=task_id,
                    timestamp=datetime.now(timezone.utc).timestamp(),
                    session_id=session_id,
                    agent_name=agent_name,
                    step_name=step_name,
                    message=message,
                    metadata=metadata,
                    data={},
                )
                await self.event_bus.publish(message_event)

                # Check if agent wants to resume
                if metadata.get("pipeline_resume_requested"):
                    logger.info("✅ Pipeline resume requested via metadata")
                    # Prepare resume data
                    return {
                        step_name: {
                            "message": user_input,
                            "complete": True,
                            "collected_data": metadata.get("collected_data", {}),
                        }
                    }

                # Fallback: Check completion criteria if enabled
                is_complete, reason = await conversation_manager.check_completion(
                    conversation_history
                )
                if is_complete:
                    logger.info(f"🎯 Completion criteria met: {reason}")
                    # Send completion event
                    completion_event = PipelineEvent(
                        type=EventType.STEP_COMPLETED,
                        pipeline_id=pipeline_id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        data={
                            "message": f"Conversation completed: {reason}",
                            "step_name": step_name,
                        },
                    )
                    await self.event_bus.publish(completion_event)

                    # Return resume data
                    return {
                        step_name: {
                            "message": "Conversation completed via criteria",
                            "complete": True,
                            "conversation_history": conversation_history,
                            "collected_data": conversation_manager.state.collected_info,
                        }
                    }

        finally:
            if agent_service:
                await agent_service.cleanup()

    async def _handle_unified_executor_suspension(
        self,
        suspend_info: Dict[str, Any],
        task_id: str,
        pipeline_id: str,
        step_name: str,
        context: ExecutionContext,
    ) -> Optional[Dict[str, Any]]:
        """Handle suspension with unified executor model.

        This is the PERMANENT SOLUTION that ensures agents and their
        tools are never lost during suspension/resume cycles.
        """
        from src.core.executor_registry import ExecutorRegistry
        from src.plugins.core.agent.pipeline_tools import PipelineResumeException

        # Get the executor from registry - it has EVERYTHING
        executor_id = suspend_info.get("executor_id")
        if not executor_id:
            raise RuntimeError("No executor_id in suspension info")

        executor = ExecutorRegistry.get(executor_id)
        if not executor:
            raise RuntimeError(f"Executor {executor_id} not found in registry")

        # Extract session details
        session_id = suspend_info.get("session_id", f"session-{task_id}")
        agent_name = suspend_info.get("agent_name", "assistant")
        agent_model = suspend_info.get("agent_model", "unknown")

        # Use factory to create dialogue provider for automated testing
        dialogue_provider: Optional[Any] = None
        if hasattr(context, "get"):
            from rich.console import Console

            from src.core.dialogue_factory import DialogueProviderFactory

            # Extract parameters based on context type
            params: Dict[str, Any] = {}
            if (
                hasattr(context, "pipeline_configuration")
                and context.pipeline_configuration
            ):
                # Use structured configuration if available
                params = context.pipeline_configuration.parameters
            elif hasattr(context, "__iter__") and not isinstance(context, str):
                # Regular dict context
                params = dict(context)  # type: ignore[arg-type]
            elif hasattr(context, "get"):
                # ExecutionContext with dict-like interface but no __iter__
                # Extract dialogue parameter manually
                params = (
                    {"dialogue": context.get("dialogue")}
                    if "dialogue" in context
                    else {}
                )

            try:
                # Get dependencies from container
                artifact_manager = self.container.get_artifact_manager()
                service_registry = self.container.get_service_registry()

                # Create dialogue provider using factory
                dialogue_provider = DialogueProviderFactory.create_from_parameters(
                    params,
                    console=Console(),
                    artifact_manager=artifact_manager,
                    provider_manager=service_registry,
                )

                if dialogue_provider:
                    logger.info(
                        f"Created dialogue provider with {dialogue_provider.total_count()} responses"
                    )
            except Exception as e:
                logger.warning(f"Failed to create dialogue provider: {e}")
                # Continue without dialogue provider on error

        logger.info(
            f"Resuming unified executor for agent '{agent_name}' "
            f"with {len(executor.context.tools)} tools"
        )

        # Start interactive session UI
        event = AgentInteractionEvent(
            type=EventType.STEP_SUSPENDED,
            pipeline_id=pipeline_id,
            task_id=task_id,
            timestamp=datetime.now(timezone.utc).timestamp(),
            session_id=session_id,
            agent_name=agent_name,
            step_name=step_name,
            data={"reason": "Interactive agent session (unified executor)"},
            agent_model=agent_model,
        )

        # Get initial greeting from suspend_info
        initial_greeting = suspend_info.get("initial_greeting")

        # Create a minimal agent service for the UI
        from pathlib import Path

        minimal_agent_service = AgentService(
            agent_name=agent_name,
            agents_base_path=Path("./agent_configs"),
            history_storage="memory",
            enable_mlflow=False,
        )
        # Set dialogue provider if available
        if dialogue_provider:
            self.cli_handler.set_dialogue_provider(dialogue_provider)

        await self.cli_handler.start_interactive_session(
            event, minimal_agent_service, initial_greeting
        )

        # Conversation loop
        try:
            while True:
                # Request user input
                input_event = AgentInteractionEvent(
                    type=EventType.USER_INPUT_REQUIRED,
                    pipeline_id=pipeline_id,
                    task_id=task_id,
                    timestamp=datetime.now(timezone.utc).timestamp(),
                    session_id=session_id,
                    agent_name=agent_name,
                    step_name=step_name,
                    data={},
                )

                user_input = await self.cli_handler.wait_for_user_input(input_event)

                if user_input == "/cancel":
                    ExecutorRegistry.remove(executor_id)
                    return None

                # Handle explicit exit commands
                if user_input.lower() in ["/exit", "/bye"]:
                    logger.info(
                        "User requested pipeline resume with /exit or /bye command"
                    )

                    # Clean up
                    ExecutorRegistry.remove(executor_id)

                    # Send completion event
                    completion_event = PipelineEvent(
                        type=EventType.STEP_COMPLETED,
                        pipeline_id=pipeline_id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        data={
                            "message": "User exited interactive session - resuming pipeline",
                            "step_name": step_name,
                        },
                    )
                    await self.event_bus.publish(completion_event)

                    # Get data before cleanup
                    conversation_history = (
                        executor.get_conversation_history()
                        if hasattr(executor, "get_conversation_history")
                        else []
                    )

                    # AgentExecutor doesn't have get_collected_data method
                    # The collected data is returned in the AgentResponse
                    collected_data: Dict[str, Any] = {}

                    # Save artifacts
                    await self._save_agent_artifacts(
                        context=context,
                        task_id=task_id,
                        step_name=step_name,
                        conversation_history=conversation_history,
                        collected_data=collected_data,
                    )

                    # Return resume data with conversation history
                    return {
                        step_name: {
                            "complete": True,
                            "collected_data": collected_data,
                            "conversation_history": conversation_history,
                        }
                    }

                # Execute turn with the SAME executor (tools preserved!)
                try:
                    response = await executor.execute_turn(user_input)

                    # Send agent message event
                    message_event = AgentInteractionEvent(
                        type=EventType.AGENT_MESSAGE,
                        pipeline_id=pipeline_id,
                        task_id=task_id,
                        timestamp=datetime.now(timezone.utc).timestamp(),
                        session_id=session_id,
                        agent_name=agent_name,
                        step_name=step_name,
                        message=response.content,
                        data={},
                        agent_model=agent_model,
                    )
                    await self.event_bus.publish(message_event)

                    # Check if pipeline was resumed
                    if response.pipeline_resumed:
                        logger.info("✅ Pipeline resumed via unified executor")

                        # Clean up
                        ExecutorRegistry.remove(executor_id)

                        # Send completion event
                        completion_event = PipelineEvent(
                            type=EventType.STEP_COMPLETED,
                            pipeline_id=pipeline_id,
                            task_id=task_id,
                            timestamp=datetime.now(timezone.utc).timestamp(),
                            data={
                                "message": "Agent completed task and resumed pipeline",
                                "step_name": step_name,
                            },
                        )
                        await self.event_bus.publish(completion_event)

                        # Get conversation history
                        conversation_history = executor.get_conversation_history()

                        # Save artifacts
                        await self._save_agent_artifacts(
                            context=context,
                            task_id=task_id,
                            step_name=step_name,
                            conversation_history=conversation_history,
                            collected_data=response.collected_data,
                        )

                        # Return resume data
                        return {
                            step_name: {
                                "complete": True,
                                "collected_data": response.collected_data,
                                "conversation_history": conversation_history,
                            }
                        }

                except PipelineResumeException as e:
                    # This should be handled by execute_turn, but just in case
                    logger.info("Pipeline resume exception caught")
                    ExecutorRegistry.remove(executor_id)

                    return {
                        step_name: {
                            "complete": True,
                            "collected_data": e.collected_data,
                        }
                    }

        except KeyboardInterrupt:
            ExecutorRegistry.remove(executor_id)
            return None
        except Exception as e:
            logger.error(f"Error in unified executor session: {e}")
            ExecutorRegistry.remove(executor_id)
            raise
        finally:
            # Always reset dialogue provider
            self.cli_handler.set_dialogue_provider(None)

    async def _save_agent_artifacts(
        self,
        context: ExecutionContext,
        task_id: str,
        step_name: str,
        conversation_history: List[Dict[str, str]],
        collected_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Save agent conversation artifacts.

        Args:
            context: Execution context
            task_id: Task ID
            step_name: Step name
            conversation_history: List of conversation messages
            collected_data: Any collected data from the conversation
        """
        try:
            import json

            # Format transcript
            transcript_lines = []
            for msg in conversation_history:
                role = "User" if msg["role"] == "user" else "Assistant"
                transcript_lines.append(f'{role}: {msg["content"]}')
            transcript = "\n\n".join(transcript_lines)

            # Save transcript
            if hasattr(context, "save_artifact"):
                await context.save_artifact(
                    "agent_transcript.txt", transcript, subdir="agent"
                )
                logger.info(f"Saved agent transcript for task {task_id}")

                # Save conversation history as JSON
                await context.save_artifact(
                    "conversation_history.json",
                    json.dumps(conversation_history, indent=2),
                    subdir="agent",
                )
                logger.info(f"Saved conversation history for task {task_id}")

                # Save collected data if any
                if collected_data:
                    await context.save_artifact(
                        "collected_data.json",
                        json.dumps(collected_data, indent=2),
                        subdir="agent",
                    )
                    logger.info(f"Saved collected data for task {task_id}")

        except Exception as e:
            logger.error(f"Failed to save agent artifacts: {e}")
            # Don't fail the pipeline if artifact saving fails
