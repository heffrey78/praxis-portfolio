# TASK-20250121-18 - Agent Plugin Implementation
Status: COMPLETE
Priority: HIGH
Assignee: COMPLETED
Created: 2025-01-21
Updated: 2025-01-23
Completed: 2025-01-23

## User Story
As a pipeline developer
I want to use conversational AI agents as pipeline steps
So that I can combine interactive AI workflows with deterministic automation

## Acceptance Criteria
- [ ] Create agent plugin that supports both inline and file-based configs
- [ ] Support streaming agent responses in pipeline context
- [ ] Implement suspension when agent needs user interaction
- [ ] Inject pipeline task_id into agent context for resume capability
- [ ] Support single-turn and interactive conversation modes
- [ ] Enable agent access to configured MCP servers
- [ ] Handle conversation history persistence
- [ ] Support connections from previous pipeline steps
- [ ] Add prompt postfix for resume instruction injection
- [ ] Create comprehensive test suite

## Gherkin Scenarios
```gherkin
Feature: Agent Plugin in Pipelines

Scenario: Single-turn agent execution
  Given a pipeline with agent plugin configured for single turn
  When the pipeline runs with input data
  Then the agent processes the input
  And returns a response without suspension
  And the response is available to next steps

Scenario: Interactive agent with suspension
  Given a pipeline with interactive agent plugin
  When the agent needs user input
  Then the plugin raises PluginSuspendedException
  And conversation state is saved in checkpoint
  And the pipeline suspends for interaction

Scenario: Resume agent conversation
  Given a suspended pipeline with agent conversation
  When resume is called with user input
  Then the conversation continues from saved state
  And the agent can access previous context
  And eventually calls resume tool to continue pipeline

Scenario: Agent with MCP tools
  Given an agent configured with MCP server access
  When the agent executes in pipeline
  Then it can use configured MCP tools
  And the resume_pipeline tool is available
  And tool calls are properly handled
```

## Testing & Validation Steps

### Unit Tests
- [ ] Agent config parsing (inline and file)
- [ ] Conversation state serialization
- [ ] MCP tool integration
- [ ] Resume data handling
- [ ] Prompt injection for resume instructions
- [ ] Connection resolution from previous steps

### Integration Tests
- [ ] Full agent conversation flow
- [ ] Suspend/resume cycle with agent
- [ ] Multiple agent handoffs
- [ ] Tool usage within pipeline context
- [ ] Streaming response handling

### Manual Testing Checklist
- [ ] Configure agent with interview prompt
- [ ] Run pipeline and interact with agent
- [ ] Verify conversation history persistence
- [ ] Test resume tool functionality
- [ ] Verify connections from previous steps work
- [ ] Test with different agent providers

## Behavioral Contract

### Plugin Interface
```python
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List, Literal

class AgentInput(BaseModel):
    """Input from previous pipeline steps."""
    topic: Optional[str] = Field(None, description="Topic for agent conversation")
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context")
    
    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["*"],
            "input_descriptions": {
                "*": "Agent plugin accepts any inputs as conversation context"
            },
        }
    )

class AgentConfig(BaseModel):
    """Configuration for agent execution."""
    
    # Agent configuration (inline or file)
    agent_config: Optional[Dict[str, Any]] = Field(
        None,
        description="Inline agent configuration"
    )
    
    agent_config_file: Optional[str] = Field(
        None,
        description="Path to agent config YAML file"
    )
    
    # Conversation settings
    mode: Literal["single_turn", "interactive"] = Field(
        default="interactive",
        description="Execution mode"
    )
    
    initial_message: Optional[str] = Field(
        None,
        description="Initial message to send to agent"
    )
    
    system_prompt_postfix: Optional[str] = Field(
        None,
        description="Additional instructions to append to agent prompt"
    )
    
    # Session management
    session_id: Optional[str] = Field(
        None,
        description="Session ID for conversation continuity"
    )
    
    max_turns: int = Field(
        default=50,
        description="Maximum conversation turns before timeout"
    )
    
    # MCP configuration
    mcp_servers: Optional[Dict[str, Any]] = Field(
        None,
        description="Additional MCP servers for this agent"
    )

class AgentOutput(BaseModel):
    """Output from agent execution."""
    
    response: str = Field(
        ...,
        description="Agent's response"
    )
    
    conversation_history: List[Dict[str, Any]] = Field(
        ...,
        description="Full conversation history"
    )
    
    session_id: str = Field(
        ...,
        description="Session ID for resuming"
    )
    
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "output_types": ["response", "text", "conversation_history"],
            "output_descriptions": {
                "response": "Agent's response text",
                "text": "Alias for response",
                "conversation_history": "Full conversation history"
            },
        }
    )
```

### Implementation Requirements

1. **Agent Initialization**:
   - Load config from file or inline
   - Merge with default MCP servers
   - Add resume_pipeline tool
   - Initialize conversation session

2. **Execution Flow**:
   - Single-turn: Execute and return
   - Interactive: Stream responses, handle suspension
   - Inject task_id and resume instructions

3. **Suspension Handling**:
   - Save conversation state
   - Raise PluginSuspendedException
   - Include session_id in suspend_info

4. **Resume Handling**:
   - Restore conversation from session
   - Continue interaction
   - Wait for resume tool call

## Parent/Sub Tasks
- Parent Task: TASK-20250121-17-dag-executor-suspend-resume
- Sub Tasks:
  - TASK-20250121-19-mcp-resume-tool
  - TASK-20250121-20-cli-interactive-mode

## Cross-Task Validation
- Must work with DAGExecutor suspension mechanism
- Must integrate with CheckpointManager for state
- Must provide resume_pipeline MCP tool
- Must handle streaming in pipeline context
- Must support standard plugin connections

## Implementation Details

### File Structure
```
src/plugins/core/agent/
├── __init__.py
├── models.py (Pydantic models)
├── plugin.py (Main plugin class)
├── types.py (Internal types)
├── conversation_manager.py (Conversation state)
└── mcp_integration.py (MCP tool setup)
```

### Resume Tool Injection
```python
# Automatically inject resume instructions
RESUME_POSTFIX = """
When you have collected all necessary information, 
call the resume_pipeline tool with the collected data 
to continue the pipeline execution.

Task ID: {task_id}
"""

# Add resume_pipeline tool to agent's MCP tools
async def resume_pipeline(
    ctx: Context, 
    task_id: str, 
    collected_data: Dict[str, Any]
) -> str:
    """Resume pipeline with collected data."""
    # Implementation in MCP server
```

### Conversation State Management
```python
class ConversationState:
    session_id: str
    history: List[Dict[str, Any]]
    context: Dict[str, Any]
    turn_count: int
    
    def to_checkpoint(self) -> Dict[str, Any]:
        """Serialize for checkpoint."""
        
    @classmethod
    def from_checkpoint(cls, data: Dict[str, Any]) -> 'ConversationState':
        """Restore from checkpoint."""
```

## Notes
- Agent responses should stream to CLI when in interactive mode
- Consider token limits when injecting context
- Session cleanup needed for abandoned conversations
- Agent handoffs could be supported in future
- Consider rate limiting for API calls