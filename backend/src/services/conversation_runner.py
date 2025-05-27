"""Conversation runner for executing agent conversations."""
import time
import json
import tempfile
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from agents import Agent, Runner, RunConfig, TResponseInputItem
from .mcp.mcp_server_manager import MCPServerManager
from .history.base import ConversationHistoryManager
import mlflow


class ConversationRunner:
    """Handles the execution of agent conversations."""
    
    def __init__(
        self,
        history_manager: ConversationHistoryManager,
        mcp_manager: MCPServerManager,
        enable_mlflow: bool = True
    ):
        """
        Initialize conversation runner.
        
        Args:
            history_manager: Manages conversation history
            mcp_manager: Manages MCP server connections
            enable_mlflow: Whether to enable MLflow tracking
        """
        self.history_manager = history_manager
        self.mcp_manager = mcp_manager
        self.enable_mlflow = enable_mlflow
        
        if self.enable_mlflow:
            try:
                from mlflow.openai import autolog
                autolog()
                mlflow.set_experiment("OpenAI Agent")
            except ImportError:
                print("MLflow not available, disabling tracking")
                self.enable_mlflow = False
    
    async def run_conversation(
        self,
        session_id: str,
        user_message: str,
        agent_map: Dict[str, Agent],
        default_agent_name: str,
        stream: bool = False
    ) -> Any:
        """
        Run a conversation turn.
        
        Args:
            session_id: Unique session identifier
            user_message: User's message
            agent_map: Map of agent names to Agent instances
            default_agent_name: Default agent to start with
            stream: Whether to stream responses
            
        Returns:
            Agent response (string or async generator if streaming)
        """
        print(f"\n--- Running conversation turn for session: {session_id} ---")
        
        # Load history
        full_history_items, last_agent_name, context_obj = await self.history_manager.load_history(session_id)
        print(f"Loaded history: {len(full_history_items)} items. Last agent: {last_agent_name}")
        
        # Determine current agent
        start_agent_name = default_agent_name
        if last_agent_name and last_agent_name in agent_map:
            start_agent_name = last_agent_name
        
        current_agent = agent_map.get(start_agent_name)
        if not current_agent:
            return "Error: Agent not found"
        
        print(f"Starting with agent: {current_agent.name}")
        
        # Connect MCP servers
        await self.mcp_manager.connect_all()
        
        # Update agent with connected MCP servers
        if hasattr(current_agent, "mcp_servers") and isinstance(current_agent.mcp_servers, list):
            connected_servers = self.mcp_manager.get_servers_for_agent(current_agent.mcp_servers)
            current_agent.mcp_servers = connected_servers
        
        # Prepare conversation input
        filtered_input_items = self._filter_history(full_history_items)
        current_input_items = list(filtered_input_items)
        current_input_items.append({"role": "user", "content": user_message})
        
        # Create run config
        run_config = RunConfig()
        run_kwargs = {
            "run_config": run_config,
            "context": context_obj
        }
        
        # Execute the conversation
        try:
            response = await self._execute_with_mlflow(
                current_agent,
                current_input_items,
                session_id,
                run_kwargs
            )
            
            # Save updated history
            updated_history_items = response.to_input_list()
            final_agent_name = response.last_agent.name
            await self.history_manager.save_history(
                session_id,
                updated_history_items,
                final_agent_name,
                context_obj
            )
            
            print(f"Saved history ({len(updated_history_items)} items) for session {session_id}")
            
            # Return response
            if stream:
                async def stream_generator():
                    yield response.final_output
                return stream_generator()
            else:
                return response.final_output
                
        except Exception as e:
            print(f"Error during conversation: {e}")
            import traceback
            traceback.print_exc()
            return "An error occurred while processing your request."
        finally:
            # Cleanup MCP connections
            await self.mcp_manager.disconnect_all()
    
    def _filter_history(self, full_history_items: List[Any]) -> List[TResponseInputItem]:
        """Filter out tool calls and outputs from history."""
        filtered_items = []
        for item in full_history_items:
            if isinstance(item, dict) and item.get("role") not in ["tool_call", "tool_output"]:
                filtered_items.append(item)
            elif not isinstance(item, dict):
                filtered_items.append(item)
        return filtered_items
    
    async def _execute_with_mlflow(
        self,
        agent: Agent,
        input_items: List[TResponseInputItem],
        session_id: str,
        run_kwargs: Dict[str, Any]
    ) -> Any:
        """Execute agent run with MLflow tracking."""
        if not self.enable_mlflow:
            return await Runner.run(agent, input_items, **run_kwargs)
        
        # Create MLflow run
        timestamp = int(time.time())
        formatted_time = datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')
        run_name = f"Agent: {agent.name} | Session: {session_id[:8]} | {formatted_time}"
        
        with mlflow.start_run(run_name=run_name) as run:
            # Log metadata
            mlflow.set_tag("session_id", session_id)
            mlflow.set_tag("agent_name", agent.name)
            mlflow.set_tag("model", agent.model)
            mlflow.set_tag("tools_count", len(agent.tools))
            
            # Execute
            start_time = time.time()
            response = await Runner.run(agent, input_items, **run_kwargs)
            execution_time = time.time() - start_time
            
            # Log metrics
            mlflow.log_metric("execution_time_seconds", execution_time)
            mlflow.log_metric("response_length", len(response.final_output))
            
            # Log conversation history as artifact
            with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".json") as f:
                json.dump(response.to_input_list(), f, indent=2)
                history_path = f.name
            
            mlflow.log_artifact(history_path, "conversation_history")
            os.unlink(history_path)
            
            print(f"MLflow run created: {run.info.run_id}")
            
            return response 