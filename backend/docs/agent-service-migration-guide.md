# Agent Service Migration Guide

This guide helps you migrate from the old monolithic `AssistantService` to the new modular, dependency-injected architecture.

## What Changed

### Old Architecture Problems
- **Single massive file** (635+ lines) handling everything
- **Hardcoded tool and guardrail registries** making extension difficult
- **Tightly coupled components** making testing hard
- **Mixed responsibilities** (DB, MCP, agents, conversation logic all in one class)
- **No dependency injection** making mocking and testing difficult

### New Architecture Benefits
- **Modular design** with single-responsibility components
- **Dependency injection** for better testability
- **Registry pattern** for dynamic tool/guardrail registration
- **Strategy pattern** for different history storage types
- **Factory pattern** for agent creation
- **Clear separation of concerns**

## Migration Steps

### 1. Update Your Imports

**Old:**
```python
from src.services.agent_service import AssistantService
```

**New:**
```python
from src.services.agent_service_refactored import AgentService
```

### 2. Update Service Instantiation

**Old:**
```python
# Agent config was hardcoded in a single file
service = AssistantService(
    db_path="conversation_history.db",
    agent_config_filename="agents_default.yaml"
)
```

**New:**
```python
# Each agent has its own directory and config
service = AgentService(
    agent_name="k0rdent",  # Name of the agent directory
    agents_base_path=Path("agents"),
    history_storage="file",  # or "sqlite"
    enable_mlflow=True
)
```

### 3. Agent Configuration Structure

**Old Structure:**
```
configs/
  agents_default.yaml
prompts/
  requirements_analysis_agent.yaml
  environment_validation_agent.yaml
```

**New Structure:**
```
agents/
  k0rdent/
    agent_config.yaml
    prompts/
      requirements_analysis_agent.yaml
      environment_validation_agent.yaml
    history/  # if using file storage
```

### 4. Tool and Guardrail Registration

**Old:** Tools and guardrails were hardcoded in the service file:
```python
AVAILABLE_TOOLS = {
    "parse_requirements": parse_requirements,
    "check_k0rdent_installation": check_k0rdent_installation,
    # ... more tools
}

AVAILABLE_GUARDRAILS = {
    "kubernetes_security_check": kubernetes_security_check,
    "deployment_validation_check": deployment_validation_check,
}
```

**New:** Use registries for dynamic registration:

**Option A: Register manually**
```python
from src.services.registries.auto_populate import create_populated_registries

# Create pre-populated registries
tool_registry, guardrail_registry = create_populated_registries()

service = AgentService(
    agent_name="k0rdent",
    tool_registry=tool_registry,
    guardrail_registry=guardrail_registry
)
```

**Option B: Register dynamically**
```python
service = AgentService(agent_name="k0rdent")

# Register tools after instantiation
service.register_tool("parse_requirements", parse_requirements)
service.register_guardrail("kubernetes_security_check", kubernetes_security_check)
```

### 5. History Storage Options

**File-based (default):**
```python
service = AgentService(
    agent_name="k0rdent",
    history_storage="file",  # Saves to agents/k0rdent/history/
)
```

**SQLite-based:**
```python
service = AgentService(
    agent_name="k0rdent",
    history_storage="sqlite",  # Saves to agents/k0rdent/conversation_history.db
)
```

**Custom path:**
```python
service = AgentService(
    agent_name="k0rdent",
    history_storage="file",
    history_path=Path("/custom/history/path")
)
```

### 6. Update Agent Configuration Files

**Old agent_config.yaml format** (still supported):
```yaml
default_agent_name: Requirements Analysis Agent
agents:
  - name: Requirements Analysis Agent
    # ... rest of config
```

**New format** (you'll need to create separate files):
```yaml
# agents/k0rdent/agent_config.yaml
default_agent_name: Requirements Analysis Agent
mcp_servers:
  k8s_cli_sse:
    type: sse
    url: http://host.docker.internal:8000/sse

agents:
  - name: Requirements Analysis Agent
    prompt: requirements_analysis_agent.yaml  # relative to prompts/ dir
    tools:
      - parse_requirements
    # ... rest of config
```

### 7. Usage Remains the Same

The public API hasn't changed:

```python
# This works the same in both versions
response = await service.run_conversation(
    session_id="session_123",
    user_message="Help me deploy a cluster",
    stream=False
)
```

## Testing Your Migration

### 1. Unit Testing (Now Possible!)

**Old:** Nearly impossible to unit test due to tight coupling.

**New:** Each component can be tested in isolation:

```python
# Test the tool registry
def test_tool_registry():
    registry = ToolRegistry()
    registry.register("test_tool", lambda x: x * 2)
    tool = registry.get("test_tool")
    assert tool(5) == 10

# Test history manager
@pytest.mark.asyncio
async def test_file_history():
    manager = FileHistoryManager(Path("/tmp/test"))
    await manager.save_history("session1", [], "agent1", {})
    history, agent, context = await manager.load_history("session1")
    assert agent == "agent1"
```

### 2. Integration Testing

```python
# Test the full service with mocked dependencies
def test_service_with_mocks():
    mock_tool_registry = Mock(spec=ToolRegistry)
    mock_history_manager = Mock(spec=ConversationHistoryManager)
    
    service = AgentService(
        agent_name="test_agent",
        tool_registry=mock_tool_registry,
        # ... other mocked dependencies
    )
    # Test service behavior
```

## Troubleshooting

### Common Issues

1. **"Agent config not found"**
   - Ensure your agent directory exists at `agents/{agent_name}/`
   - Ensure `agent_config.yaml` exists in that directory

2. **"Tool not found"**
   - Make sure tools are registered before agent creation
   - Check the tool names match exactly between config and registration

3. **"MCP server connection failed"**
   - Check MCP server URLs in your config
   - Ensure MCP servers are running and accessible

4. **Import errors**
   - Update your imports to use the new module path
   - Ensure all dependencies are installed

### Debug Mode

Enable debug logging to see what's happening:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

service = AgentService(agent_name="k0rdent")
```

## Benefits After Migration

1. **Testability**: Each component can be unit tested
2. **Modularity**: Easy to swap implementations (e.g., file vs SQLite history)
3. **Extensibility**: Easy to add new tools, guardrails, or history storage types
4. **Maintainability**: Code is organized into logical, single-purpose modules
5. **Configuration**: Each agent gets its own configuration space
6. **Debugging**: Better error messages and logging throughout

## Need Help?

- Check the `examples/agent_service_usage.py` for working examples
- Run the unit tests to see expected behavior: `pdm run pytest tests/services/`
- Look at the individual component documentation in each module 