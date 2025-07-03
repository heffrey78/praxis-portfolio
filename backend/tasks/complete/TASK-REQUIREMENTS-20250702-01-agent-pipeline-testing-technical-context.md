# Technical Context: Agent Pipeline Automated Testing

## Architecture Analysis

### Agent Plugin Flow
The agent plugin (`src/plugins/core/agent/plugin.py`) operates in two modes:
- **Single-turn**: Executes immediately and returns
- **Interactive**: Raises `PluginSuspendedException` and stores executor in registry

Key classes:
- `AgentPlugin`: Main plugin class with suspension logic
- `AgentExecutor`: Core execution engine with `execute_turn(message)` method
- `ExecutorRegistry`: Stores suspended executors for resume

### Input Handling Chain
1. **CLI Level**: `pipeline run` command with `-p` parameters
2. **Pipeline Context**: Parameters stored in context
3. **PluginInputResolver**: Resolves parameters to plugin inputs
4. **InteractivePipelineExecutor**: Catches suspension, handles conversation loop
5. **PipelineEventHandler**: Manages user input via `SimpleMultilineInput`
6. **Input Collection**: Python's `input()` function

### Key Integration Points

#### 1. Agent Plugin Input Model
```python
class AgentInput(BaseModel):
    dialogue: Optional[Union[str, List[str]]] = None
    prompt: Optional[str] = None
    dialogue_mode: Optional[Literal["direct", "llm"]] = None
```

#### 2. Modified Input Handling
In `InteractivePipelineExecutor._handle_unified_executor_suspension()`:
- Check for dialogue parameter in context
- Create dialogue response provider
- Override input collection with automated responses

#### 3. LLM Plugin Pattern
Following `content_summarize` structure:
```python
class LLMPlugin(PluginBase):
    async def chat(self, context, messages, temperature, response_format, model_name=None):
        # Provider integration
        # Rate limiting
        # Error handling
```

### Parameter Flow Details

1. **CLI Parsing**
   - Pipeline CLI doesn't handle `@` syntax (only plugin run does)
   - Parameters passed as `-p key=value`
   - Stored directly in pipeline context

2. **PluginInputResolver**
   - Supports `extra="allow"` for additional fields
   - Resolution priority: connections → context → extras
   - Type compatibility checking

3. **Context Access**
   - Plugins access via Pydantic models
   - Extra parameters available through context

### Implementation Strategy

#### Phase 1: Core Dialogue Support
1. Extend AgentInput model with dialogue fields
2. Create DialogueProvider class for response management
3. Modify InteractivePipelineExecutor to use DialogueProvider
4. Add FIFO consumption logic

#### Phase 2: LLM Plugin
1. Create new `llm` plugin following content_summarize pattern
2. Implement chat() method with provider integration
3. Add system prompt support
4. Handle rate limiting and retries

#### Phase 3: Integration
1. Connect LLM plugin to dialogue mode
2. Add parameter validation
3. Implement error handling
4. Create comprehensive tests

### File Modifications Required

1. **New Files**
   - `src/plugins/core/llm/` (plugin package)
   - `src/cli/dialogue_provider.py`
   - Tests for both components

2. **Modified Files**
   - `src/plugins/core/agent/models.py` (add dialogue fields)
   - `src/cli/interactive_pipeline_executor.py` (dialogue integration)
   - `src/cli/pipeline_event_handler.py` (optional, for cleaner integration)

### Testing Considerations

1. **Unit Tests**
   - DialogueProvider FIFO behavior
   - LLM plugin chat functionality
   - Parameter parsing and validation

2. **Integration Tests**
   - Full pipeline execution with dialogue
   - Mode switching (direct/llm)
   - Error scenarios

3. **E2E Tests**
   - Real agent pipelines with test dialogues
   - Various response patterns
   - Edge cases

### Risk Analysis

1. **Interactive Mode Compatibility**
   - Risk: Breaking existing manual mode
   - Mitigation: Feature flag or careful conditional logic

2. **Parameter Conflicts**
   - Risk: Dialogue parameter conflicts with plugin inputs
   - Mitigation: Clear naming, documentation

3. **LLM Provider Issues**
   - Risk: Rate limits, errors
   - Mitigation: Robust error handling, fallbacks