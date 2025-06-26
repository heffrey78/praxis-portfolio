# TASK-20250122-01 - Minimal Agent Plugin for Suspend/Resume
Status: COMPLETE
Priority: HIGH
Assignee: Claude
Created: 2025-01-22
Updated: 2025-06-23
Completed: 2025-06-23

## User Story
As a pipeline developer
I want to use a simple agent plugin that can suspend for user input
So that I can test the suspend/resume functionality with interactive dialogues

## Acceptance Criteria
- [x] Create minimal agent plugin in src/plugins/core/agent/
- [x] Support synchronous execution (no streaming initially)
- [x] Implement suspension when agent needs input
- [x] Save conversation state as artifact
- [x] Handle resume with user-provided data
- [x] Support simple Q&A dialogue pattern
- [x] Work with existing AgentService infrastructure
- [x] Create unit tests with 90%+ coverage

## Gherkin Scenarios
```gherkin
Feature: Minimal Agent Plugin

Scenario: Agent asks question and suspends
  Given a pipeline with agent plugin
  And agent configured with "Ask for user's name"
  When the pipeline executes
  Then the agent outputs the question
  And raises PluginSuspendedException
  And includes suspend_info with question context
  And saves partial conversation as artifact

Scenario: Resume agent with answer
  Given a suspended agent conversation
  When resume is called with user input "John Doe"
  Then the agent receives the input
  And continues the conversation
  And can ask another question or complete

Scenario: Complete dialogue saves artifact
  Given an agent conversation with multiple Q&A
  When the agent completes all questions
  Then the full dialogue is saved as artifact
  And the artifact is accessible to next steps
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test agent initialization with config
- [ ] Test suspension with proper exception
- [ ] Test resume data injection
- [ ] Test artifact saving
- [ ] Test conversation state serialization
- [ ] Test error handling

### Integration Tests
- [ ] Full suspend/resume cycle
- [ ] Multiple question dialogue
- [ ] Artifact accessibility by next steps
- [ ] Integration with CheckpointManager

### Manual Testing Checklist
- [ ] Run pipeline with agent step
- [ ] Verify suspension message shows
- [ ] Resume with user input
- [ ] Verify dialogue artifact created
- [ ] Check artifact content is correct

## Behavioral Contract

### Simplified Plugin Interface
```python
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List

class AgentInput(BaseModel):
    """Input model - initially empty for MVP."""
    pass

class AgentConfig(BaseModel):
    """Minimal configuration."""
    questions: List[str] = Field(
        ...,
        description="List of questions to ask user"
    )
    
    agent_name: str = Field(
        default="default",
        description="Agent configuration to use"
    )

class AgentOutput(BaseModel):
    """Output with dialogue."""
    dialogue: List[Dict[str, str]] = Field(
        ...,
        description="Q&A dialogue history"
    )
    
    completed: bool = Field(
        ...,
        description="Whether all questions answered"
    )

class AgentPlugin(PluginBase):
    """Minimal agent implementation."""
    
    async def run(self, inputs: AgentInput, context: PipelineContext) -> AgentOutput:
        """Execute agent dialogue."""
        # Load conversation state if resuming
        conversation_state = self._load_state(context)
        
        # Check if we're resuming with user input
        resume_data = context.get("agent_resume_data", {})
        if resume_data and conversation_state.waiting_for_answer:
            # Add answer to dialogue
            conversation_state.add_answer(resume_data.get("answer"))
        
        # Check if more questions to ask
        if conversation_state.has_more_questions():
            # Ask next question
            question = conversation_state.get_next_question()
            
            # Save state before suspending
            self._save_state(context, conversation_state)
            
            # Suspend for user input
            raise PluginSuspendedException(
                message=f"Agent question: {question}",
                suspend_info={
                    "question": question,
                    "question_index": conversation_state.current_index
                },
                resume_schema={
                    "answer": {"type": "string", "description": "User's answer"}
                }
            )
        
        # All questions answered, save dialogue
        dialogue_artifact = conversation_state.to_dialogue()
        context.save_artifact("dialogue.json", json.dumps(dialogue_artifact))
        
        return AgentOutput(
            dialogue=dialogue_artifact,
            completed=True
        )
```

### Conversation State Management
```python
@dataclass
class ConversationState:
    """Tracks dialogue progress."""
    questions: List[str]
    dialogue: List[Dict[str, str]]
    current_index: int
    waiting_for_answer: bool
    
    def add_answer(self, answer: str):
        """Add user's answer to current question."""
        
    def has_more_questions(self) -> bool:
        """Check if more questions remain."""
        
    def get_next_question(self) -> str:
        """Get next question to ask."""
        
    def to_dialogue(self) -> List[Dict[str, str]]:
        """Export as Q&A pairs."""
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-17-dag-executor-suspend-resume
- Sub Tasks: None (this is the minimal implementation)

## Cross-Task Validation
- Must work with PluginSuspendedException from DAGExecutor
- Must integrate with CheckpointManager for state
- Must save artifacts using context.save_artifact
- Resume data must be injected as context["agent_resume_data"]

## Implementation Details

### File Structure
```
src/plugins/core/agent/
├── __init__.py
├── models.py (Input/Output/Config models)
├── plugin.py (Main plugin implementation)
└── types.py (ConversationState dataclass)
```

### State Persistence
- Use context.save_artifact for conversation state
- State file: `conversation_state.json`
- Dialogue file: `dialogue.json`

### Error Handling
- Handle missing resume data gracefully
- Validate question list not empty
- Handle state corruption with reset

## Notes
- This is MVP - no streaming, no MCP tools, no agent handoffs
- Focus on suspend/resume mechanics working correctly
- Agent just collects Q&A pairs, no AI processing
- Next iteration can add real AgentService integration

## Completion Notes
- Implemented in commit: (part of suspend/resume implementation series)
- All files created: plugin.py, models.py, types.py, __init__.py
- Unit tests created and passing
- Integration tests for suspend/resume cycle implemented
- Known issues documented in TASK-20250623-01 through TASK-20250623-04 for fixes needed 