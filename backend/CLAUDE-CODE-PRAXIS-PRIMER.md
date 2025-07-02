# Claude Code + Praxis Integration Primer

This primer helps Claude Code leverage Praxis's powerful pipeline and plugin system for enhanced content processing and analysis capabilities.

## Quick Start

### 1. Ensure MCP Server is Running
```bash
pdm run mcp-dev
```
The MCP server runs at `http://127.0.0.1:8081/mcp` and provides tools for Claude Code to interact with Praxis.

### 2. Available MCP Tools

**Pipeline Tools:**
- `run_pipeline` - Execute pre-built content processing workflows
- `get_pipeline_status` - Monitor pipeline execution progress  
- `get_pipelines` - List all available pipelines
- `get_pipeline_by_id` - Get detailed pipeline information

**Plugin Tools:**
- `run_plugin` - Execute individual processing steps
- `get_plugins` - List all available plugins
- `get_plugin_by_id` - Get detailed plugin information

**Task Tools:**
- `get_tasks` - View execution history
- `export_task_artifacts` - Retrieve processed outputs
- `clear_task_history` - Cleanup task history

## Common Use Cases for Claude Code

### Content Analysis & Processing


**Document Processing:**
```bash

# Web scraping and analysis
run_pipeline("web_scrape", {"url": "https://example.com"})
```

```

### Research & Information Gathering

**Web Search:**
```bash
# Search for information with summaries
run_plugin("web_search", {
    "query": "search terms",
    "max_results": 10,
    "include_summaries": true
})
```


## Key Pipelines Reference

| Pipeline | Purpose | Required Params | Use Case |
|----------|---------|-----------------|----------|
| `web_scrape` | Web content extraction & analysis | `url` | Information gathering |


## Key Plugins Reference

### Source Plugins (Data Input)
- `web_scrape` - Scrape web content

### Transform Plugins (Data Processing)
- `content_summarize` - Summarize text content


## Best Practices

### 1. Pipeline vs Plugin Choice
- **Use Pipelines** for complete workflows (e.g., video analysis, document processing)
- **Use Plugins** for specific single steps (e.g., transcription only, search only)

### 2. Managing Artifacts
- All outputs are stored in `backend/artifacts/<task_id>/`
- Use `export_task_artifacts` to retrieve results
- Artifacts include JSON data, text files, and media files

### 3. Parameter Handling
```bash
# File inputs use @ prefix
run_plugin("content_summarize", {"text": "@input.txt"})

# Complex configs as JSON strings
run_plugin("data_extractor", {
    "content": "text",
    "config": '{"extraction_schema": {...}}'
})
```

### 4. Error Handling
- Always check pipeline/plugin status with `get_pipeline_status`
- Review task history with `get_tasks` for debugging
- Common errors: missing parameters, file not found, rate limits

### 5. Performance Tips
- Monitor progress with status tools
- Clean up task history periodically

## Integration Workflow

1. **Discovery**: Use `get_pipelines` and `get_plugins` to explore capabilities
2. **Execution**: Run appropriate pipeline/plugin for the task
3. **Monitoring**: Check status and wait for completion
4. **Retrieval**: Export artifacts and analyze results
5. **Follow-up**: Chain additional processing if needed

## Example: Complete YouTube Analysis Workflow

```bash
# 1. Discover available pipelines
pipelines = get_pipelines()

# 2. Run full YouTube analysis
task_id = run_pipeline("web_scrape", {
    "url": "https://www.example.com"
})

# 3. Monitor progress
status = get_pipeline_status(task_id)

# 4. Export results when complete
artifacts = export_task_artifacts(task_id, "./analysis_results")

```

This integration transforms Claude Code into a powerful content analysis and processing tool, capable of handling complex multimedia workflows and research tasks that would otherwise require multiple specialized tools.