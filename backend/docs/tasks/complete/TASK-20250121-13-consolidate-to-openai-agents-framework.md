# TASK-20250121-12 - Consolidate to OpenAI Agents Framework
Status: COMPLETE
Priority: HIGH
Assignee: LLM
Created: 2025-01-21
Updated: 2025-01-21
Completed: 2025-01-21

## User Story
As a developer and future users of Praxis
I want a single, consistent conversation framework throughout the codebase
So that there's no ambiguity or confusion about which system to use

## Acceptance Criteria
- [ ] Remove all Agno framework dependencies from pyproject.toml
- [ ] Remove all Agno imports and usage from the codebase
- [ ] Create default agent configuration in `agent_configs/default/`
- [ ] Modify CLI entry point to use OpenAI agents framework when no subcommand provided
- [ ] Preserve exact user experience - same commands, options, and behaviors
- [ ] Support provider selection (--provider openai/ollama)
- [ ] Support model selection (--model)
- [ ] Support one-shot mode (-p/--prompt)
- [ ] Support interactive mode with all chat commands (/help, /clear, /status, etc.)
- [ ] MCP server connection works identically to current implementation
- [ ] All existing CLI options continue to work (--mcp-url, --mcp-transport, etc.)
- [ ] No breaking changes to user interface or behavior
- [ ] Consolidate duplicate service implementations:
  - [ ] Merge AssistantService (Agno) functionality into AgentService
  - [ ] Remove redundant message conversion code
  - [ ] Simplify ChatService to avoid duplicate routing logic
  - [ ] Create shared utilities for common patterns (streaming, error handling)
  - [ ] Eliminate duplicate conversation management code

## Gherkin Scenarios
```gherkin
Feature: Unified Agent Framework

Scenario: Default interactive chat
  Given the MCP server is running at http://127.0.0.1:8081/mcp
  When I run "pdm run praxis"
  Then I see the welcome message for Praxis Chat
  And I can interact with the agent using MCP tools
  And all chat commands (/help, /clear, /status) work

Scenario: One-shot mode with prompt
  Given the MCP server is running
  When I run "pdm run praxis -p 'What pipelines are available?'"
  Then I receive a response using MCP tools to query pipelines
  And the process exits after the response

Scenario: Provider and model selection
  Given the MCP server is running
  When I run "pdm run praxis --provider ollama --model llama2"
  Then the system uses Ollama provider with llama2 model
  And connects to the MCP server normally

Scenario: Chat commands preserved
  Given I'm in an interactive chat session
  When I type "/help"
  Then I see the help menu with all available commands
  When I type "/clear"
  Then the conversation history is cleared
  When I type "/status"
  Then I see the current session status
```

## Testing & Validation Steps

### Unit Tests
- [ ] Test default agent configuration loading
- [ ] Test model/provider override mechanism
- [ ] Test chat command handling in agent context
- [ ] Test MCP server connection through agent framework
- [ ] Test session management compatibility

### Integration Tests
- [ ] Full interactive session with MCP server
- [ ] One-shot mode with various prompts
- [ ] Provider switching (OpenAI to Ollama)
- [ ] All chat commands functional
- [ ] Error handling for missing MCP server

### Manual Testing Checklist
- [ ] Run `pdm run praxis` - starts interactive chat
- [ ] Run `pdm run praxis -p "test prompt"` - one-shot works
- [ ] Run `pdm run praxis --provider ollama --model llama2` - provider selection works
- [ ] Test all chat commands: /help, /clear, /status, /bye, /exit
- [ ] Test Ctrl+C interruption handling
- [ ] Test Ctrl+D exit handling
- [ ] Verify MCP tool calls work correctly
- [ ] Test with MCP server not running - proper error message

## Behavioral Contract

### CLI Entry Point Changes
The main callback in `src/cli/main.py` must:
- When no subcommand is invoked, load and run the default agent
- Pass through all CLI options to the agent system
- Maintain backward compatibility with all existing options

### Default Agent Configuration
Create `agent_configs/default/agent_config.yaml`:
```yaml
name: "Praxis CLI Assistant"
description: "Default agent for Praxis CLI interactions"
default_agent_name: "Praxis CLI"
history_storage: "file"

mcp_servers:
  praxis:
    type: "sse"
    url: "http://127.0.0.1:8081/mcp"

agents:
  - name: "Praxis CLI"
    prompt: "You are a helpful Praxis CLI assistant. Use the available MCP tools to interact with the Praxis system when appropriate."
    model: "gpt-4o-mini"  # Default, can be overridden by CLI
    tools: []
    mcp_server_names: ["praxis"]
```

### Chat Command Integration
Implement chat commands as a wrapper around agent conversation:
- Commands processed before sending to agent
- `/clear` - clears conversation history
- `/help` - shows help (not sent to agent)
- `/status` - shows session info (not sent to agent)
- `/bye`, `/exit` - exits session
- All other input sent to agent

### Model/Provider Override
When CLI options provided:
- Load default agent configuration
- Override the model field if --model specified
- Handle provider-specific model instantiation
- Maintain all other agent settings

## Parent/Sub Tasks
- Parent Task: None (standalone consolidation task)
- Sub Tasks: None
- Dependencies: 
  - MCP server functionality must remain unchanged
  - Agent framework must support all required features

## Cross-Task Validation
- Verify MCP integration works identically after consolidation
- Ensure no other systems depend on Agno framework
- Validate all CLI commands continue to function
- Test with existing agent configurations to ensure compatibility

## Implementation Details

### Phase 1: Remove Agno Dependencies
1. Search entire codebase for Agno imports:
   ```bash
   grep -r "from agno" src/
   grep -r "import agno" src/
   grep -r "agno" pyproject.toml
   ```

2. Remove from pyproject.toml:
   - Line 61: `"agno>=1.2.10",`

3. Remove/refactor files using Agno:
   - `src/services/assistant_service.py` - Remove entirely or refactor
   - `src/cli/chat.py` - Major refactor to use agent framework
   - Any other files found in search

### Phase 2: Create Default Agent
1. Create directory: `agent_configs/default/`
2. Create `agent_config.yaml` with configuration above
3. Ensure prompt matches current Agno system message

### Phase 3: Refactor CLI Entry Point
1. Modify `src/cli/main.py`:
   - Import agent running functionality
   - When no subcommand, run default agent
   - Pass CLI options to agent system
   - Remove chat imports and functionality

2. Create new chat integration:
   - Wrap agent conversation with command handling
   - Implement streaming support
   - Handle session management

### Phase 4: Service Consolidation
1. Merge AssistantService into AgentService:
   - Migrate simple agent creation logic
   - Add support for inline agent creation without YAML
   - Preserve streaming response handling
   
2. Simplify ChatService:
   - Remove duplicate routing logic
   - Use AgentService directly for all chat completions
   - Keep only OpenAI API compatibility layer
   
3. Create shared utilities:
   - `src/utils/message_converter.py` - Unified message format conversion
   - `src/utils/streaming_response.py` - Common streaming utilities
   - `src/utils/error_responses.py` - Standard error response formatting

### Phase 5: Testing & Validation
1. Run all manual tests
2. Create automated tests for new functionality
3. Ensure zero behavior changes from user perspective
4. Performance testing to ensure no degradation

## Notes
- Priority is preserving exact user experience
- Code simplicity is the main goal
- No new features, just consolidation
- Default agent should be minimal - just MCP integration
- Session handling must work identically
- Error messages should remain consistent