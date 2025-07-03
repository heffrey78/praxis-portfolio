# Task Requirements: Agent Pipeline Automated Testing

## Problem Statement

Currently, testing agent-based pipelines requires manual interaction - typing responses one at a time for each agent question. This is time-consuming and makes it difficult to:
- Iterate quickly on agent behavior
- Test multiple scenarios consistently
- Validate edge cases and error handling
- Ensure reproducible test results

## User Story

As a developer working with agent pipelines, I want to provide pre-scripted dialogue responses from a file so that I can test pipelines faster and more consistently without manual input.

## Success Criteria

1. **Primary Goal**: Run agent pipelines with automated responses
   - Command: `pdm run praxis pipeline run data-collection-agent -p "dialogue=@path/to/dialogue.txt"`
   - Responses are consumed in FIFO order
   - No manual input required during execution

2. **Enhanced Mode**: Dynamic LLM-generated responses  
   - Optional: `pdm run praxis pipeline run data-collection-agent -p "dialogue=@dialogue.txt" -p "prompt=@prompt.txt"`
   - Or: `-p "dialogue_mode=llm"`
   - LLM generates contextually appropriate responses based on agent questions

3. **Developer Experience**
   - Responses displayed in terminal as if typed by user
   - Clear error when dialogue runs out
   - Support for both file paths and inline arrays
   - No changes to pipeline YAML required

## Technical Requirements

### 1. Dialogue Parameter Support
- Accept dialogue via pipeline parameters
- Support file syntax: `dialogue=@file.txt`
- Support inline syntax: `dialogue=["John", "john@example.com", "Python"]`
- Implicit activation when dialogue parameter present

### 2. Response Modes
- **Direct Mode** (default): Use dialogue responses verbatim
- **LLM Mode**: Generate natural responses using dialogue as context
- Activated by presence of `prompt` parameter or `dialogue_mode=llm`

### 3. Generic LLM Plugin
- Create reusable `llm` plugin for response generation
- Follow patterns from `content_summarize` plugin
- Support system prompts for different personas
- Use existing chat() method pattern

### 4. Integration Points
- Modify agent plugin's input handling (not ExecutorRegistry)
- Use PluginInputResolver for parameter flow
- Maintain separation of concerns
- Preserve existing suspension/resume mechanisms

## Constraints

1. **Technical**
   - Must work with existing agent suspension/resume
   - Cannot break current interactive mode
   - Use PluginExecutionError for errors
   - Follow existing plugin patterns

2. **Performance**
   - Responses should be instant (no delays)
   - Minimal overhead vs manual testing

3. **Compatibility**
   - Work with all agent-based pipelines
   - Support error testing scenarios
   - Maintain backwards compatibility

## Out of Scope

- Modifying core ExecutorRegistry behavior
- Creating new provider infrastructure
- Changing pipeline YAML format
- Adding delays or timing simulation

## Risk Assessment

- **Low Risk**: Parameter handling uses existing patterns
- **Medium Risk**: Modifying agent input flow could affect interactive mode
- **Mitigation**: Comprehensive test coverage for both modes

## Dependencies

- Agent plugin architecture understanding
- PluginInputResolver parameter flow
- LLM provider integration patterns

## Acceptance Tests

1. Basic dialogue file test with data-collection-agent
2. LLM mode test with custom persona
3. Error case: dialogue runs out mid-conversation
4. Inline array parameter test
5. Mixed mode: some direct, some LLM responses