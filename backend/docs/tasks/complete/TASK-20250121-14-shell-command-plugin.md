# TASK-20250121-14 - Shell Command Plugin
Status: COMPLETE
Priority: HIGH
Assignee: Claude
Created: 2025-01-21
Updated: 2025-01-21

## User Story
As a DevOps engineer using Praxis pipelines
I want to execute arbitrary shell commands as pipeline steps
So that I can integrate existing CLI tools and scripts without writing custom plugins

## Acceptance Criteria
- [x] Plugin executes shell commands with proper security controls
- [x] Commands are validated against a denylist of destructive patterns (rm -rf /, format, dd, etc.)
- [x] Command arguments are automatically escaped to prevent injection attacks
- [x] Supports configurable timeout (default 10 minutes)
- [x] Captures stdout, stderr, and exit code as separate outputs
- [x] Supports JSON parsing when output is valid JSON
- [x] Allows configurable success exit codes (defaults to [0])
- [x] Works seamlessly with other plugins via fixed output fields
- [x] Provides clear error messages for invalid commands or timeouts
- [x] Supports working directory configuration
- [x] Handles environment variables safely
- [x] Non-interactive commands only (v1 scope)

## Gherkin Scenarios
```gherkin
Feature: Shell Command Execution

Scenario: Execute simple command successfully
  Given a pipeline with shell_command plugin
  When I configure command "echo 'Hello, World!'"
  Then the plugin executes successfully
  And stdout contains "Hello, World!"
  And exit_code equals 0

Scenario: Parse JSON output
  Given a pipeline with shell_command plugin
  When I configure command "echo '{"status": "ok"}'" with parse_mode "json"
  Then parsed_data contains {"status": "ok"}
  And the data is available for downstream plugins

Scenario: Handle non-zero exit codes
  Given a pipeline with shell_command plugin
  When I configure command "grep pattern nonexistent.txt"
  And success_exit_codes is [0, 1]
  Then the plugin executes successfully when exit code is 1
  And stderr contains error message

Scenario: Block destructive commands
  Given a pipeline with shell_command plugin
  When I configure command "rm -rf /"
  Then the plugin fails immediately
  And error message indicates "Dangerous command blocked"

Scenario: Command timeout
  Given a pipeline with shell_command plugin
  When I configure command "sleep 60" with timeout 5
  Then the plugin fails after 5 seconds
  And error indicates timeout exceeded

Scenario: Environment variable handling
  Given a pipeline with shell_command plugin
  When I configure command "echo $MY_VAR" with env {"MY_VAR": "test123"}
  Then stdout contains "test123"
  And existing environment is preserved

Scenario: Connect to downstream plugin
  Given a pipeline with shell_command outputting JSON
  When the next plugin expects "pods" input
  And shell_command's parsed_data contains pod information
  Then the connection resolves automatically via parsed_data field
```

## Testing & Validation Steps

### Unit Tests
- [ ] Command validation against denylist
- [ ] Argument escaping for various injection attempts
- [ ] Timeout enforcement
- [ ] Exit code handling for different success_exit_codes
- [ ] JSON parsing with valid/invalid JSON
- [ ] Environment variable merging
- [ ] Working directory changes
- [ ] Large output handling (stdout/stderr > 1MB)

### Integration Tests
- [ ] Execute real commands (ls, echo, cat)
- [ ] Chain with other plugins (shell → summarize → slack)
- [ ] Concurrent command execution in parallel pipeline steps
- [ ] Resource usage with multiple commands
- [ ] Error propagation to pipeline

### Manual Testing Checklist
- [ ] Run kubectl command and verify JSON parsing
- [ ] Test git commands with proper exit code handling
- [ ] Verify timeout kills long-running processes
- [ ] Check that dangerous commands are blocked
- [ ] Test environment variable isolation
- [ ] Verify working directory configuration
- [ ] Test command with large output
- [ ] Verify stderr captured separately from stdout

## Behavioral Contract

### Plugin Interface
```python
from pydantic import BaseModel, Field, validator
from typing import List, Dict, Any, Optional, Literal

class ShellCommandInput(BaseModel):
    """Input interface for shell command plugin."""
    # No required inputs - command comes from config
    
    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["*"],  # Accept any input type
            "input_descriptions": {
                "*": "Shell command plugin accepts any inputs for use in environment variables"
            },
        }
    )

class ShellCommandConfig(BaseModel):
    """Configuration for shell command execution."""
    
    command: str = Field(
        ...,
        description="Shell command to execute",
        example="kubectl get pods -n production -o json"
    )
    
    timeout: int = Field(
        default=600,  # 10 minutes
        ge=1,
        le=3600,  # 1 hour max
        description="Command timeout in seconds"
    )
    
    working_dir: Optional[str] = Field(
        default=None,
        description="Working directory for command execution"
    )
    
    env: Dict[str, str] = Field(
        default_factory=dict,
        description="Additional environment variables"
    )
    
    parse_mode: Literal["text", "json"] = Field(
        default="text",
        description="How to parse stdout"
    )
    
    success_exit_codes: List[int] = Field(
        default=[0],
        description="Exit codes that indicate success"
    )
    
    capture_stderr: bool = Field(
        default=True,
        description="Whether to capture stderr separately"
    )
    
    @validator('command')
    def validate_command_safety(cls, v):
        """Validate command against dangerous patterns."""
        dangerous_patterns = [
            r'rm\s+-rf\s+/',
            r'rm\s+-rf\s+\*',
            r'format\s+',
            r'dd\s+if=.*of=/dev/',
            r'mkfs',
            r':(){ :|:& };:',  # Fork bomb
        ]
        # Implementation will check against patterns
        return v

class ShellCommandOutput(BaseModel):
    """Output interface for shell command plugin."""
    
    stdout: str = Field(
        ...,
        description="Standard output from the command"
    )
    
    stderr: str = Field(
        default="",
        description="Standard error from the command"
    )
    
    exit_code: int = Field(
        ...,
        description="Command exit code"
    )
    
    parsed_data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Parsed JSON data if parse_mode is 'json'"
    )
    
    command_executed: str = Field(
        ...,
        description="The actual command that was executed"
    )
    
    execution_time: float = Field(
        ...,
        description="Time taken to execute command in seconds"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "output_types": ["stdout", "stderr", "exit_code", "parsed_data", "text", "data"],
            "output_descriptions": {
                "stdout": "Raw standard output",
                "stderr": "Raw standard error", 
                "exit_code": "Command exit code",
                "parsed_data": "Parsed JSON data (if applicable)",
                "text": "Alias for stdout for compatibility",
                "data": "Alias for parsed_data for compatibility"
            },
        }
    )
```

### Implementation Requirements

1. **Command Execution**:
   - Use `asyncio.create_subprocess_exec` for async execution
   - Properly quote/escape all arguments
   - Set up process group for proper cleanup
   - Kill process tree on timeout

2. **Security**:
   - Compile regex patterns for dangerous commands at startup
   - Never use `shell=True` in subprocess
   - Validate working directory exists and is accessible
   - Filter sensitive environment variables (API keys, tokens)

3. **Output Handling**:
   - Stream stdout/stderr to avoid memory issues
   - Limit captured output to reasonable size (10MB default)
   - Attempt JSON parsing only when configured
   - Set `text` = `stdout` and `data` = `parsed_data` for compatibility

4. **Error Handling**:
   - Clear error messages for each failure mode
   - Include command and working directory in error context
   - Log but don't expose full environment in errors

## Parent/Sub Tasks
- Parent Task: None (standalone feature)
- Sub Tasks: 
  - TASK-20250121-15-shell_command-interactive-support (requires suspend/resume)
- Dependencies:
  - TASK-20250121-XX-suspend-resume-implementation (for future interactive support)

## Cross-Task Validation
- Ensure shell command outputs connect properly to:
  - Summarize plugin (via stdout/text)
  - Slack plugin (via stdout/text) 
  - File writer plugins (via stdout)
  - JSON processing plugins (via parsed_data)
- Validate concurrent execution doesn't exhaust system resources
- Ensure artifact manager integration for output files

## Implementation Details

### Example Pipeline
```yaml
name: kubernetes-monitoring
steps:
  - name: get_pods
    plugin: shell_command
    config:
      command: "kubectl get pods -n production -o json"
      parse_mode: json
      timeout: 30
  
  - name: check_errors
    plugin: shell_command  
    config:
      command: "grep ERROR /var/log/app.log || true"
      success_exit_codes: [0, 1]
  
  - name: process_results
    plugin: inline
    config:
      expression: |
        f"{len(get_pods['parsed_data']['items'])} pods running. " +
        f"Errors found: {bool(check_errors['stdout'])}"
  
  - name: notify
    plugin: slack
    connections:
      inputs:
        message: ${process_results.result}
```

### Resource Management
```python
# Process group handling for cleanup
pgid = os.getpgid(process.pid)
os.killpg(pgid, signal.SIGTERM)

# Memory-efficient output streaming
async def stream_output(stream, max_size=10*1024*1024):
    output = []
    size = 0
    async for line in stream:
        if size + len(line) > max_size:
            output.append(b"... [truncated] ...")
            break
        output.append(line)
        size += len(line)
    return b''.join(output).decode('utf-8', errors='replace')
```

### Security Implementation
```python
class CommandValidator:
    DANGEROUS_PATTERNS = [
        (re.compile(r'rm\s+-rf\s+/'), "Destructive rm command"),
        (re.compile(r':(){ :|:& };:'), "Fork bomb detected"),
        # ... more patterns
    ]
    
    @classmethod
    def validate(cls, command: str) -> None:
        for pattern, message in cls.DANGEROUS_PATTERNS:
            if pattern.search(command):
                raise ValueError(f"Command blocked: {message}")
```

## Future Enhancements
- Interactive command support (requires suspend/resume)
- Command templates with variable substitution
- Built-in commands library (common DevOps tasks)
- Output transformation (regex extraction, jq-like processing)
- Retry logic for transient failures
- Command chaining with pipes (security implications)
- Docker/container execution environment
- SSH remote execution support

## Notes
- Start with common DevOps commands as primary use case
- No interactive support in v1 - fail with clear message
- Consider adding pre-built "command templates" for common tasks
- Document security best practices prominently
- Monitor resource usage carefully in production
- Consider rate limiting for expensive commands