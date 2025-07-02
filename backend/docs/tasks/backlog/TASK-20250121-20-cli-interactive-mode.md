# TASK-20250121-20 - CLI Interactive Mode for Suspended Pipelines
Status: BACKLOG
Priority: HIGH
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a pipeline user
I want an interactive CLI experience when my pipeline suspends for agent interaction
So that I can seamlessly provide input without leaving the terminal

## Acceptance Criteria
- [ ] Detect when pipeline suspends with agent plugin
- [ ] Switch from progress display to interactive prompt
- [ ] Stream agent responses in real-time
- [ ] Accept user input and send to agent
- [ ] Show conversation history context
- [ ] Handle special commands (/help, /status, /abort)
- [ ] Resume pipeline when agent calls resume tool
- [ ] Return to progress display after resume
- [ ] Support timeout for abandoned sessions
- [ ] Handle Ctrl+C gracefully with confirmation

## Gherkin Scenarios
```gherkin
Feature: CLI Interactive Mode

Scenario: Pipeline suspends for interaction
  Given a pipeline running with agent plugin
  When the agent requests user interaction
  Then the progress display stops
  And an interactive prompt appears
  And the agent's message is displayed
  And the user can type responses

Scenario: Streaming agent responses
  Given an interactive session is active
  When the agent generates a response
  Then the response streams character by character
  And formatting is preserved
  And the prompt returns after completion

Scenario: Resume after interaction
  Given an interactive session with agent
  When the agent calls resume_pipeline tool
  Then the interactive mode ends
  And progress display resumes
  And pipeline continues execution

Scenario: Abort suspended pipeline
  Given an interactive session is active
  When user types /abort command
  Then confirmation is requested
  And pipeline is marked as failed if confirmed
  And checkpoint is preserved for later
```

## Testing & Validation Steps

### Unit Tests
- [ ] Mode switching logic
- [ ] Command parsing
- [ ] Stream handling
- [ ] Timeout management
- [ ] State transitions
- [ ] Signal handling

### Integration Tests
- [ ] Full interactive session flow
- [ ] Agent response streaming
- [ ] Command execution
- [ ] Resume triggering
- [ ] Multiple suspension cycles

### Manual Testing Checklist
- [ ] Run pipeline with agent plugin
- [ ] Interact with agent naturally
- [ ] Test all special commands
- [ ] Test Ctrl+C handling
- [ ] Verify streaming works properly
- [ ] Test timeout behavior
- [ ] Verify resume transitions

## Behavioral Contract

### Interactive Session Manager
```python
class InteractiveSession:
    """Manages interactive CLI sessions during pipeline suspension."""
    
    def __init__(
        self,
        task_id: str,
        checkpoint_id: str,
        console: Console,
        timeout_minutes: int = 30
    ):
        self.task_id = task_id
        self.checkpoint_id = checkpoint_id
        self.console = console
        self.timeout = timeout_minutes * 60
        
    async def start(self) -> None:
        """Start interactive session."""
        
    async def handle_agent_message(self, message: str, streaming: bool = True) -> None:
        """Display agent message with optional streaming."""
        
    async def get_user_input(self) -> str:
        """Get input from user with command handling."""
        
    async def handle_command(self, command: str) -> bool:
        """Handle special commands, return True to continue."""
        
    def cleanup(self) -> None:
        """Clean up session resources."""
```

### CLI Mode Switching
```python
class PipelineExecutor:
    async def execute_with_interactive_support(
        self,
        pipeline_def: PipelineDefinition,
        context: PipelineContext
    ) -> None:
        """Execute pipeline with interactive suspension support."""
        
        try:
            await self._execute_pipeline(pipeline_def, context)
        except PipelineSuspendedException as e:
            if self._is_agent_suspension(e):
                await self._handle_interactive_suspension(e)
            else:
                # Non-interactive suspension
                self._display_suspension_info(e)
```

### Special Commands
```
/help     - Show available commands
/status   - Show pipeline and conversation status  
/history  - Show conversation history
/abort    - Abort pipeline (with confirmation)
/timeout  - Show/set session timeout
/context  - Show pipeline context data
```

### Display Formatting
```python
# Progress mode (normal execution)
┌─ Pipeline: example-pipeline ────────────────┐
│ ✓ fetch_data        [####····] 45% (2.3s)  │
│ ⟳ process_data      [##······] 20% (1.1s)  │
│ ⋯ generate_report   [········]  0%         │
└─────────────────────────────────────────────┘

# Interactive mode (suspended)
┌─ Interactive Mode ──────────────────────────┐
│ Pipeline: example-pipeline (suspended)       │
│ Task ID: task_123abc                        │
│ Agent: Interview Agent                      │
└─────────────────────────────────────────────┘

🤖 Agent: What specific requirements do you have for this feature?

You: I need it to support both REST and GraphQL APIs

🤖 Agent: Understood. Let me gather more details...
         What authentication methods should be supported?

You: _
```

## Parent/Sub Tasks
- Parent Task: TASK-20250121-18-agent-plugin
- Sub Tasks: None
- Dependencies:
  - TASK-20250121-17-dag-executor-suspend-resume
  - TASK-20250121-19-mcp-resume-tool

## Cross-Task Validation
- Must detect PipelineSuspendedException correctly
- Must coordinate with agent plugin for streaming
- Must handle resume when MCP tool is called
- Must maintain progress callback interface
- Should support non-interactive suspensions too

## Implementation Details

### File Modifications
```
src/cli/
├── pipeline_executor.py (MODIFY)
│   ├── Add interactive suspension handling
│   ├── Add mode switching logic
│   └── Handle streaming responses
├── interactive_session.py (NEW)
│   ├── InteractiveSession class
│   ├── Command handling
│   └── Display utilities
└── main.py (MODIFY)
    └── Add signal handlers for Ctrl+C
```

### Session Flow
```
1. Pipeline executes normally (progress mode)
   ↓
2. Agent plugin raises suspension
   ↓
3. CLI detects agent suspension
   ↓
4. Switch to interactive mode
   ↓
5. Stream agent messages
   ↓
6. Accept user input
   ↓
7. Send to agent via resume
   ↓
8. Agent calls resume_pipeline
   ↓
9. Switch back to progress mode
   ↓
10. Continue pipeline execution
```

### Timeout Handling
```python
async def _monitor_timeout(self):
    """Monitor session timeout."""
    start_time = time.time()
    while self.active:
        if time.time() - start_time > self.timeout:
            self.console.print("\n⏰ Session timeout reached.")
            await self._handle_timeout()
            break
        await asyncio.sleep(30)  # Check every 30 seconds
```

## Notes
- Consider using Rich library for better formatting
- Support copy/paste of multi-line inputs
- Consider session recording for debugging
- Future: Web UI for interactive sessions
- Consider voice input integration later