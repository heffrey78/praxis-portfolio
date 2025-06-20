# TASK-20250620-01 - Fix Plugin Output Models

Status: COMPLETED
Priority: HIGH
Assignee: Claude
Created: 2025-06-20
Completed: 2025-06-20

## Summary

Fixed plugin execution to properly return output models for the web-scrape and content-summarize plugins. The plugins were not returning output models, causing empty outputs when executed via the CLI.

## Problem

When executing plugins via `praxis plugin run`, the outputs were empty:
```
Plugin outputs:
{}
```

This was because the plugins' `run` methods were returning `None` instead of the expected output model.

## Solution

1. Updated `WebScrapePlugin.run()` to return `WebScrapeOutput` model
2. Updated `ContentSummarizePlugin.run()` to return `ContentSummarizeOutput` model
3. Fixed type issues by importing `Path` and converting string paths to Path objects

## Changes Made

### `/src/plugins/source/web_scrape/plugin.py`
- Changed return type from `None` to `WebScrapeOutput`
- Added return statement creating WebScrapeOutput instance
- Imported `Path` from pathlib
- Convert string paths to Path objects for proper typing

### `/src/plugins/transform/content_summarize/plugin.py`
- Changed return type from `None` to `ContentSummarizeOutput`
- Added return statement creating ContentSummarizeOutput instance

## Testing

Both plugins now properly return outputs:

```bash
# Web scrape plugin
$ pdm run praxis plugin run web-scrape -p url="http://example.com"
Plugin outputs:
{
  "text": "Title: Example Domain\n\n...",
  "metadata": {...},
  "transcript": "...",
  "text_file_path": "text.txt",
  "metadata_file_path": "metadata.json",
  "output_dir": "artifacts/plugin_run"
}

# Content summarize plugin (with mock mode)
$ pdm run praxis plugin run content-summarize -p text="Test text" -c '{"mock_mode": true}'
Plugin outputs:
{
  "summary": "This is a mock overview summary for testing purposes.",
  "key_points": [...],
  "themes": [...],
  "metadata": {...}
}
```

## Type Checking

All type checks pass:
- MyPy: ✅ Passed
- Pyright: ✅ Passed (with some unrelated warnings)
- Ruff: ✅ Passed

## Notes

This fix aligns with the modern plugin architecture where plugins should return Pydantic output models. The framework's PluginExecutor expects plugins to return output models and uses `model_dump(mode="json")` to serialize them for the outputs.json file.

Related to TASK-20250619-01 (Complete Rewrite of PluginBase) which emphasizes that all plugins must use Pydantic v2 models for inputs/outputs.