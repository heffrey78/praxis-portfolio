# TASK-20250121-15 - Shell Command Interactive Support
Status: BACKLOG
Priority: MEDIUM
Assignee: TBD
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a developer using Praxis pipelines
I want to execute interactive shell commands that require user input
So that I can run commands like git commit, ssh-keygen, or npm init within my pipelines

## Acceptance Criteria
- [ ] Shell command plugin can detect when a command requires interactive input
- [ ] Pipeline suspends execution when interactive input is needed
- [ ] User can provide input through CLI or API
- [ ] Pipeline resumes after input is provided
- [ ] Support for multiple input prompts in sequence
- [ ] Timeout handling for abandoned interactive sessions
- [ ] Clear UI/UX for providing interactive input
- [ ] Maintains security controls from base shell command plugin

## Gherkin Scenarios
```gherkin
Feature: Interactive Shell Command Support

Scenario: Simple password prompt
  Given a pipeline with shell_command plugin
  When I execute "sudo apt-get update"
  Then the pipeline suspends with prompt "[sudo] password for user:"
  When I provide password input via CLI
  Then the pipeline resumes and completes the command

Scenario: Multi-prompt interaction
  Given a pipeline with shell_command plugin
  When I execute "ssh-keygen -t rsa"
  Then the pipeline suspends with prompt "Enter file in which to save the key"
  When I provide "/tmp/id_rsa"
  Then the pipeline shows next prompt "Enter passphrase"
  When I provide passphrase
  Then the pipeline completes key generation

Scenario: Interactive command with timeout
  Given a pipeline with interactive shell command
  When the command prompts for input
  And no input is provided within timeout period
  Then the pipeline fails with "Interactive session timeout"
  And the command process is properly cleaned up

Scenario: Git commit editor interaction
  Given a pipeline with shell_command plugin
  When I execute "git commit"
  Then the pipeline suspends with editor content
  When I provide commit message via API
  Then the pipeline resumes and creates commit
```

## Testing & Validation Steps

### Unit Tests
- [ ] Interactive prompt detection
- [ ] Suspend state serialization with PTY state
- [ ] Resume with input injection
- [ ] Multiple prompt handling
- [ ] Timeout and cleanup logic

### Integration Tests  
- [ ] Full suspend/resume cycle with real commands
- [ ] Multiple interactive commands in sequence
- [ ] Concurrent interactive sessions
- [ ] CLI and API input methods

### Manual Testing Checklist
- [ ] Test with common interactive commands (sudo, ssh-keygen, git)
- [ ] Verify prompt display in CLI and API
- [ ] Test timeout behavior
- [ ] Verify process cleanup after timeout/cancel
- [ ] Test with commands that open editors (git commit, crontab -e)

## Behavioral Contract

### Enhanced Plugin Interface
```python
class ShellCommandConfig(BaseModel):
    """Extended config for interactive support."""
    # ... existing fields ...
    
    interactive_mode: bool = Field(
        default=False,
        description="Enable interactive command support"
    )
    
    interactive_timeout: int = Field(
        default=300,  # 5 minutes
        description="Timeout for interactive input"
    )

class InteractivePrompt(BaseModel):
    """Interactive prompt information."""
    prompt_text: str
    prompt_type: Literal["password", "text", "editor", "choice"]
    choices: Optional[List[str]] = None
    default_value: Optional[str] = None

class ShellCommandSuspendData(BaseModel):
    """Data provided when suspending for interaction."""
    prompt: InteractivePrompt
    process_state: Dict[str, Any]  # PTY state, env, etc.
    partial_output: str
    
class ShellCommandResumeData(BaseModel):
    """Data required to resume interactive command."""
    user_input: str
    continue_session: bool = True  # False to abort
```

### Implementation Requirements

1. **PTY Handling**:
   - Use `pty.openpty()` for proper terminal emulation
   - Preserve terminal state across suspend/resume
   - Handle special characters and escape sequences

2. **Prompt Detection**:
   - Monitor output for common prompt patterns
   - Detect when process is waiting for input
   - Handle password prompts (no echo)

3. **Suspend/Resume**:
   - Serialize PTY file descriptors and process state
   - Restore terminal connections on resume
   - Inject user input into PTY

4. **Security**:
   - Never log password inputs
   - Sanitize prompts before display
   - Validate input before injection

## Parent/Sub Tasks
- Parent Task: TASK-20250121-14-shell_command-plugin
- Dependencies: 
  - TASK-20250121-XX-suspend-resume-implementation (MUST be completed first)

## Cross-Task Validation
- Verify suspend/resume integration works correctly
- Ensure checkpoint includes PTY state
- Validate security controls remain effective
- Test with pipeline orchestrator's suspend/resume flow

## Implementation Details

### PTY Management
```python
import pty
import select
import termios

class InteractiveCommandExecutor:
    async def execute_interactive(self, command: str) -> None:
        # Create pseudo-terminal
        master_fd, slave_fd = pty.openpty()
        
        # Launch process with PTY
        process = await asyncio.create_subprocess_exec(
            *command_parts,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            preexec_fn=os.setsid
        )
        
        # Monitor for prompts
        while True:
            ready, _, _ = select.select([master_fd], [], [], 0.1)
            if ready:
                output = os.read(master_fd, 1024)
                if self._detect_prompt(output):
                    raise PluginSuspendedException(
                        suspend_data={
                            "prompt": self._parse_prompt(output),
                            "master_fd": master_fd,
                            "process_pid": process.pid
                        }
                    )
```

### Prompt Detection Patterns
```python
PROMPT_PATTERNS = [
    (r'password:', 'password'),
    (r'\[sudo\].*:', 'password'),
    (r'Enter passphrase.*:', 'password'),
    (r'Continue \(y/n\)\?', 'choice'),
    (r'Enter.*:', 'text'),
]
```

## Notes
- Requires careful handling of terminal states
- Consider security implications of password handling
- May need different strategies for different types of interaction
- Editor-based interactions (vim, nano) are complex
- Consider offering "batch mode" alternatives documentation