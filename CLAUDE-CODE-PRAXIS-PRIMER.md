# Claude Code + Praxis Integration Primer

This primer helps Claude Code leverage Praxis's powerful pipeline and plugin system for enhanced content processing and analysis capabilities.

## Quick Start

### 1. Ensure MCP Server is Running
```bash
cd backend && pdm run mcp-dev
```
The MCP server runs at `http://127.0.0.1:8081/mcp` and provides tools for Claude Code to interact with Praxis.

### 2. Available MCP Tools

**Pipeline Tools:**
- `run_pipeline` - Execute pre-built content processing workflows
- `get_pipeline_status` - Monitor pipeline execution progress  
- `get_pipelines` - List all available pipelines
- `get_pipeline_by_id` - Get detailed pipeline information
- `generate_dynamic_pipeline` - Auto-generate workflows from input/output types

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

**YouTube Video Analysis:**
```bash
# Full analysis including transcription, summary, Q&A generation
run_pipeline("youtube_full_analysis", {"video_url": "https://youtube.com/watch?v=..."})

# Just transcription
run_pipeline("youtube_transcribe", {"video_url": "https://youtube.com/watch?v=..."})
```

**Document Processing:**
```bash
# PDF to markdown with full analysis
run_pipeline("pdf_full_analysis", {"file_path": "document.pdf"})

# Web scraping and analysis
run_pipeline("web_scrape", {"url": "https://example.com"})
```

**Audio Processing:**
```bash
# Local audio transcription and analysis
run_pipeline("local_audio_analysis", {"file_path": "audio.mp3"})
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

**RSS Feed Analysis:**
```bash
# Process multiple RSS feeds
run_pipeline("rss_feed_analysis", {"feed_urls": ["url1", "url2"]})
```

### Development Assistance

**Git Operations:**
```bash
# Generate commit messages from git diff
run_pipeline("commit_message_generation")

# Update documentation based on changes
run_pipeline("documentation_update_pipeline")
```

**Code Analysis:**
```bash
# Analyze code structure
run_plugin("code_structure", {
    "root_dir": "./src",
    "output_dir": "./docs/generated"
})
```

### Data Extraction & Transformation

**Structured Data Extraction:**
```bash
# Extract specific data using JSON schema
run_plugin("data_extractor", {
    "content": "text to analyze",
    "config": {
        "extraction_schema": {
            "type": "object",
            "properties": {
                "key_field": {"type": "string"}
            }
        }
    }
})
```

## Key Pipelines Reference

| Pipeline | Purpose | Required Params | Use Case |
|----------|---------|-----------------|----------|
| `youtube_full_analysis` | Complete YouTube video processing | `video_url` | Research, content curation |
| `web_scrape` | Web content extraction & analysis | `url` | Information gathering |
| `pdf_full_analysis` | PDF processing & analysis | `file_path` | Document research |
| `text_analysis` | NLP analysis of text content | `transcript` | Content categorization |
| `commit_message_generation` | Git commit message generation | None | Development workflow |
| `url_processor` | Extract & process URLs from text | `text_input` | Link analysis |

## Key Plugins Reference

### Source Plugins (Data Input)
- `web_search` - Search web with AI summaries
- `video_download` - Download YouTube videos
- `audio_open` - Load local audio files
- `pdf_to_markdown` - Convert PDFs to markdown
- `web_scrape` - Scrape web content

### Transform Plugins (Data Processing)
- `content_summarize` - Summarize text content
- `audio_transcribe` - Transcribe audio using Whisper
- `content_qa` - Generate Q&A pairs from content
- `data_extractor` - Extract structured data with schemas
- `chapter_detect` - Detect chapters in transcripts
- `vector_store` - Create vector embeddings

### Analysis Plugins
- `task_history_search` - Search through task history
- `task_history_analytics` - Analyze task patterns
- `content_overview` - Generate content overviews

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
- Large media files may take time to process
- Use appropriate audio/video quality settings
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
task_id = run_pipeline("youtube_full_analysis", {
    "video_url": "https://youtube.com/watch?v=example"
})

# 3. Monitor progress
status = get_pipeline_status(task_id)

# 4. Export results when complete
artifacts = export_task_artifacts(task_id, "./analysis_results")

# 5. Access specific outputs:
# - transcript.txt - Full transcription
# - summary.txt - AI-generated summary
# - chapters.txt - Detected chapters
# - qa_pairs.txt - Generated Q&A
# - overview.txt - Content overview
```

This integration transforms Claude Code into a powerful content analysis and processing tool, capable of handling complex multimedia workflows and research tasks that would otherwise require multiple specialized tools.