# Agent Plugin

The Agent plugin enables running OpenAI agents framework sessions within pipeline execution, with full support for MCP tools, conversation history, and suspend/resume capabilities.

## Features

- **OpenAI Agents Framework**: Full integration with the Praxis agent infrastructure
- **Interactive Sessions**: Agents can interact with users through pipeline suspension
- **MCP Tool Support**: Agents have access to configured MCP servers and tools
- **Conversation History**: Complete conversation history saved as artifacts
- **Suspend/Resume**: Pipeline suspends for agent interactions and resumes when complete
- **Single-Turn Mode**: Option for non-interactive agent execution
- **Custom Configurations**: Support for inline or file-based agent configurations

## Configuration

### Basic Interactive Agent

```yaml
steps:
  - name: interview_agent
    plugin: agent
    config:
      agent_config_file: "interview-agent.yaml"
      mode: interactive
      initial_message: "Let's begin the interview process."
```

### Single-Turn Agent

```yaml
steps:
  - name: analyze_data
    plugin: agent
    config:
      mode: single_turn
      agent_config:
        name: "Data Analyzer"
        agents:
          - name: "analyst"
            prompt: "You are a data analysis expert."
            model: "gpt-4o"
      initial_message: "Analyze the following data and provide insights."
```

### Agent with MCP Servers

```yaml
steps:
  - name: research_agent
    plugin: agent
    config:
      agent_config_file: "research-agent.yaml"
      mcp_servers:
        web_search:
          type: sse
          url: "http://localhost:8082/mcp"
```

## Configuration Options

- `agent_config`: Inline agent configuration (mutually exclusive with `agent_config_file`)
- `agent_config_file`: Path to agent configuration YAML file
- `mode`: Execution mode - `"interactive"` (default) or `"single_turn"`
- `initial_message`: Initial message to send to agent
- `system_prompt_postfix`: Additional instructions to append to agent prompts
- `session_id`: Session ID for conversation continuity
- `max_turns`: Maximum conversation turns before timeout (default: 50)
- `mcp_servers`: Additional MCP servers for this agent

## Inputs

The agent plugin accepts any inputs from previous pipeline steps:

- `topic`: Optional topic for the conversation
- `context`: Optional context dictionary with additional information

## Outputs

- `response`: The agent's last response
- `conversation_history`: Complete conversation history
- `session_id`: Session ID for resuming conversations
- `metadata`: Additional metadata including completion status

## Artifacts

- `conversation_state.json`: Internal state for resuming (checkpoint)
- `conversation_history.json`: Complete conversation history

## Usage Examples

### Interview Agent Pipeline

```yaml
# interview-pipeline.yaml
steps:
  - name: collect_requirements
    plugin: agent
    config:
      agent_config_file: "interview-agent.yaml"
      mode: interactive
      system_prompt_postfix: |
        
        When you have collected all necessary requirements,
        call the resume_pipeline tool with a structured summary.
        
  - name: generate_report
    plugin: template_render
    depends_on: [collect_requirements]
    config:
      template: "requirements_report.j2"
```

### Data Processing Agent

```yaml
steps:
  - name: fetch_data
    plugin: web_scraper
    config:
      url: "https://api.example.com/data"
      
  - name: analyze_data
    plugin: agent
    depends_on: [fetch_data]
    config:
      mode: single_turn
      agent_config:
        agents:
          - name: "analyst"
            prompt: |
              You are a data analyst. Analyze the provided data
              and extract key insights and patterns.
            model: "gpt-4o"
```

## Suspend/Resume Flow

1. Pipeline executes and reaches agent step
2. Agent starts conversation and responds
3. Plugin suspends pipeline with agent's response
4. User provides input via CLI resume command
5. Agent continues conversation
6. Process repeats until agent calls `resume_pipeline` tool
7. Pipeline continues with collected data

## Resume Data Format

When resuming, provide either a message to continue conversation:

```json
{
  "interview_agent": {
    "message": "My name is John and I need a web application"
  }
}
```

Or signal completion with collected data:

```json
{
  "interview_agent": {
    "complete": true,
    "collected_data": {
      "name": "John",
      "project_type": "web_application",
      "requirements": ["user auth", "database", "API"]
    }
  }
}
```

## CLI Usage

```bash
# Start pipeline with agent
pdm run praxis pipeline run interview-pipeline

# Resume with user input
pdm run praxis pipeline resume <task-id> \
  --data '{"interview_agent": {"message": "I need a web app"}}'

# Complete agent task
pdm run praxis pipeline resume <task-id> \
  --data '{"interview_agent": {"complete": true, "collected_data": {...}}}'
```

## Agent Configuration Files

Agent configuration files follow the Praxis agent framework format:

```yaml
# interview-agent.yaml
name: "Requirements Interview Agent"
description: "Collects project requirements through conversation"
default_agent_name: "interviewer"

agents:
  - name: "interviewer"
    prompt: |
      You are a helpful project requirements analyst.
      Your goal is to collect detailed requirements for a software project.
      Ask clarifying questions to understand:
      - Project type and scope
      - Technical requirements
      - Timeline and constraints
      - Success criteria
    model: "gpt-4o"
    tools: ["resume_pipeline"]

mcp_servers:
  praxis:
    type: sse
    url: "${MCP_URL:-http://localhost:8081/mcp}"
```

## Integration with Other Plugins

The agent plugin works seamlessly with other Praxis plugins:

```yaml
steps:
  - name: analyze_video
    plugin: youtube_transcript
    config:
      video_url: "https://youtube.com/watch?v=..."
      
  - name: discuss_content
    plugin: agent
    depends_on: [analyze_video]
    config:
      mode: interactive
      initial_message: |
        I've just watched a video. Let's discuss its key points
        and explore the topics in more depth.
```

## Advanced Features

### Custom Resume Instructions

```yaml
config:
  system_prompt_postfix: |
    
    IMPORTANT: When you have gathered all information:
    1. Summarize the key points
    2. Structure the data as JSON
    3. Call resume_pipeline with the structured data
    
    Required fields: name, email, project_description
```

### Session Management

```yaml
# Continue a previous conversation
config:
  session_id: "previous-session-id"
  initial_message: "Let's continue where we left off"
```

### Agent Handoffs

Configure multiple agents that can hand off conversations:

```yaml
agent_config:
  agents:
    - name: "screener"
      prompt: "Screen initial requirements"
      tools: ["handoff_to_specialist"]
      
    - name: "specialist"  
      prompt: "Deep dive into technical details"
      tools: ["resume_pipeline"]
```